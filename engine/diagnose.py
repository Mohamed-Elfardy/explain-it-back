"""The diagnostic matcher: student explanation -> named misconception (or an
honest "I can't tell"), plus a comparison between two attempts.

Three signals, all local:

  1. character 3-gram TF-IDF cosine  (spelling- and morphology-robust, no model)
  2. token Jaccard on lightly stemmed content words
  3. optional multilingual sentence embeddings, when a local model is present

The engine never returns "wrong". It returns one of three outcomes:

  * ``misconception`` - a specific library entry matched with enough confidence
  * ``correct``       - the explanation matched the concept's correct anchors
  * ``abstain``       - not confident enough; the app asks a clarifying question
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, asdict
from typing import Optional

from .embedders import Embedder, dot
from .library import Concept, Library, Misconception
from .text import (char_ngrams, cosine, jaccard, normalize, quantities,
                   surface_tokens, tokens)

CORRECT = "CORRECT"

# Weights when an embedding model is present / absent.
W_EMB = 0.70
W_LEX = 0.30
W_CHAR = 0.70   # inside the lexical signal
W_TOK = 0.30

# Decision thresholds. Fitted on the calibration split of data/eval_set.jsonl by
# eval/run_eval.py; see docs/evaluation.md for how these numbers were produced.
#
# Two bars, on purpose:
#   tau_mis     - similarity needed before we name a misconception
#   tau_correct - similarity needed before we tell a student their explanation is
#                 sound. Higher than tau_mis, because a false "you're right"
#                 hides exactly the misunderstanding this tool exists to find.
DEFAULT_TAU = {"embedding": 0.63, "lexical": 0.15}
DEFAULT_TAU_CORRECT = {"embedding": 0.62, "lexical": 0.20}
DEFAULT_MARGIN = {"embedding": 0.0, "lexical": 0.0}
MIN_TOKENS = 3


@dataclass
class ClassScore:
    class_id: str
    label_ar: str
    score: float
    embedding: float
    lexical: float
    evidence_anchor: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Diagnosis:
    concept_id: str
    concept_title_ar: str
    outcome: str                       # misconception | correct | abstain
    class_id: Optional[str]
    label_ar: Optional[str]
    score: float
    second_score: float
    margin: float
    tau: float
    tau_correct: float
    tau_margin: float
    engine: str
    engine_label_ar: str
    reason: str = ""
    reason_ar: str = ""
    wrong_idea_ar: str = ""
    why_wrong_ar: str = ""
    probe_ar: str = ""
    probe_if_held_ar: str = ""
    probe_if_moved_ar: str = ""
    clarify_ar: str = ""
    stretch_ar: str = ""
    evidence_anchor: str = ""
    text: str = ""
    scores: list[ClassScore] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["scores"] = [s.to_dict() if isinstance(s, ClassScore) else s for s in self.scores]
        return d


class ConceptIndex:
    """An in-memory index over one concept's library entries."""

    def __init__(self, concept: Concept, embedder: Optional[Embedder] = None,
                 use_wrong_idea: bool = True, agg: str = "max"):
        self.concept = concept
        self.embedder = embedder
        self.agg = agg
        self.docs: list[tuple[str, str]] = []
        for m in concept.misconceptions:
            for a in m.anchors_ar:
                self.docs.append((m.id, a))
            if use_wrong_idea:
                # The library's plain-Arabic statement of the wrong idea is itself
                # written the way a student would say it, so it is a legitimate
                # third anchor for the same misconception.
                self.docs.append((m.id, m.wrong_idea_ar))
        for a in concept.correct_anchors_ar:
            self.docs.append((CORRECT, a))

        self._ngrams = [char_ngrams(t) for _, t in self.docs]
        self._tokens = [tokens(t) for _, t in self.docs]
        df: Counter[str] = Counter()
        for g in self._ngrams:
            df.update(g.keys())
        n = len(self.docs)
        self._idf = {k: math.log((1 + n) / (1 + c)) + 1.0 for k, c in df.items()}
        self._vecs = [self._weigh(g) for g in self._ngrams]
        self._emb = (embedder.encode([t for _, t in self.docs],
                                     cache_key=f"anchor:{concept.id}:")
                     if embedder else None)
        self._quantities = [quantities(t) for _, t in self.docs]

    def _weigh(self, grams: dict[str, float]) -> dict[str, float]:
        return {k: v * self._idf.get(k, math.log(1 + len(self.docs)) + 1.0)
                for k, v in grams.items()}

    # -- scoring ----------------------------------------------------------
    def score(self, text: str) -> list[ClassScore]:
        q_grams = self._weigh(char_ngrams(text))
        q_tokens = tokens(text)
        q_quant = quantities(text)
        q_emb = self.embedder.encode([text])[0] if self.embedder else None

        self._last_emb = [0.0] * len(self.docs)
        self._last_lex = [0.0] * len(self.docs)
        per_class: dict[str, list[tuple[float, int]]] = {}
        for i, (class_id, anchor) in enumerate(self.docs):
            # Deterministic guard: a library sentence is only evidence when the
            # numbers the student stated are the numbers that sentence talks about.
            # "أربع خلايا" must not be matched to "خليتين": the sentences are 0.79
            # similar to a model, and one word apart in meaning. Skipping beats
            # guessing, so any mismatch (not just a disjoint one) disqualifies.
            if q_quant and self._quantities[i] and q_quant != self._quantities[i]:
                continue
            lex = W_CHAR * cosine(q_grams, self._vecs[i]) + W_TOK * jaccard(q_tokens, self._tokens[i])
            emb = dot(q_emb, self._emb[i]) if (q_emb and self._emb) else 0.0
            combined = (W_EMB * emb + W_LEX * lex) if self.embedder else lex
            self._last_emb[i] = emb
            self._last_lex[i] = lex
            per_class.setdefault(class_id, []).append((combined, i))

        best: dict[str, ClassScore] = {}
        for class_id, hits in per_class.items():
            hits.sort(reverse=True)
            if self.agg == "top2mean" and len(hits) > 1:
                score = (hits[0][0] + hits[1][0]) / 2.0
            else:
                score = hits[0][0]
            i = hits[0][1]
            label = "شرح سليم" if class_id == CORRECT else self._label(class_id)
            best[class_id] = ClassScore(class_id, label, round(score, 4),
                                        round(self._last_emb[i], 4),
                                        round(self._last_lex[i], 4), self.docs[i][1])
        return sorted(best.values(), key=lambda s: s.score, reverse=True)

    def _label(self, mid: str) -> str:
        m = self.concept.misconception(mid)
        return m.label_ar if m else mid


def decide(scores: list[ClassScore], tau: float, tau_correct: float, margin: float,
           n_tokens: int) -> tuple[str, Optional[str], str]:
    """The single decision rule, shared by the app and the evaluation script."""
    if n_tokens < MIN_TOKENS:
        return "abstain", None, "too_short"
    if not scores:
        return "abstain", None, "no_compatible_anchor"
    top = scores[0]
    if top.score < (tau_correct if top.class_id == CORRECT else tau):
        return "abstain", None, "below_threshold"
    second = scores[1].score if len(scores) > 1 else 0.0
    if top.score - second < margin:
        return "abstain", None, "ambiguous"
    if top.class_id == CORRECT:
        return "correct", CORRECT, "matched_correct_anchor"
    return "misconception", top.class_id, "matched_misconception"


class Engine:
    """Holds the library, an optional embedder, and the decision thresholds."""

    def __init__(self, library: Library | None = None,
                 embedder: Optional[Embedder] = None,
                 tau: float | None = None, margin: float | None = None,
                 tau_correct: float | None = None,
                 use_wrong_idea: bool = True, agg: str = "max"):
        self.library = library or Library.load()
        self.use_wrong_idea = use_wrong_idea
        self.agg = agg
        self.embedder = embedder
        key = "embedding" if embedder else "lexical"
        self.backend_key = key
        self.tau = DEFAULT_TAU[key] if tau is None else tau
        self.tau_correct = DEFAULT_TAU_CORRECT[key] if tau_correct is None else tau_correct
        self.margin = DEFAULT_MARGIN[key] if margin is None else margin
        self._indexes: dict[str, ConceptIndex] = {}

    @property
    def engine_name(self) -> str:
        return self.embedder.model_id if self.embedder else "lexical-fallback"

    def index(self, concept_id: str) -> ConceptIndex:
        if concept_id not in self._indexes:
            self._indexes[concept_id] = ConceptIndex(self.library.get(concept_id), self.embedder,
                                                     use_wrong_idea=self.use_wrong_idea,
                                                     agg=self.agg)
        return self._indexes[concept_id]

    def diagnose(self, concept_id: str, text: str) -> Diagnosis:
        concept = self.library.get(concept_id)
        idx = self.index(concept_id)
        scores = idx.score(text)
        best = scores[0] if scores else None
        second = scores[1].score if len(scores) > 1 else 0.0
        margin = round(best.score - second, 4) if best else 0.0
        outcome, class_id, reason = decide(scores, self.tau, self.tau_correct,
                                           self.margin, len(tokens(text)))

        base = dict(
            concept_id=concept.id, concept_title_ar=concept.title_ar,
            score=best.score if best else 0.0, second_score=second, margin=margin,
            tau=self.tau, tau_correct=self.tau_correct, tau_margin=self.margin,
            engine=self.engine_name,
            engine_label_ar=("إمبيدينج محلي" if self.embedder else "مطابقة بدون موديل"),
            clarify_ar=concept.clarify_ar, stretch_ar=concept.stretch_ar,
            text=text, scores=scores[:6],
            evidence_anchor=best.evidence_anchor if best else "",
        )

        if outcome == "abstain":
            reasons_ar = {
                "too_short": "كلامك قصير جداً عليّا أحدد منه فكرة غلط. زوّد جملة أو اتنين.",
                "below_threshold": "مش لاقي في كلامك فكرة من اللي في مكتبتنا بدرجة ثقة كفاية.",
                "ambiguous": "كلامك قريب من أكتر من فكرة، ومش عايز أخمّن. وضّح النقطة اللي أنا سألت عنها.",
                "no_compatible_anchor": "الأرقام اللي في كلامك بتخالف كل الجمل اللي عندنا عن الفكرة دي، فمش هخمّن. راجع الأرقام أو وضّح أكتر.",
            }
            return Diagnosis(outcome="abstain", class_id=None, label_ar=None,
                             reason=reason, reason_ar=reasons_ar[reason], **base)

        if outcome == "correct":
            return Diagnosis(outcome="correct", class_id=CORRECT,
                             label_ar="شرحك ماشي صح في النقط الأساسية",
                             reason=reason,
                             reason_ar="الشرح قريب من نماذج الشرح السليمة في المكتبة.",
                             **base)

        m = concept.misconception(class_id)  # type: ignore[arg-type]
        assert m is not None
        return Diagnosis(outcome="misconception", class_id=m.id, label_ar=m.label_ar,
                         reason=reason, reason_ar="",
                         wrong_idea_ar=m.wrong_idea_ar, why_wrong_ar=m.why_wrong_ar,
                         probe_ar=m.probe_ar, probe_if_held_ar=m.probe_if_held_ar,
                         probe_if_moved_ar=m.probe_if_moved_ar, **base)


def compare_attempts(before: Diagnosis, after: Diagnosis) -> dict:
    """What moved between two attempts. Descriptive, never a grade."""
    tb = set(surface_tokens(before.text))
    ta = set(surface_tokens(after.text))
    added = [t for t in surface_tokens(after.text) if t not in tb]
    removed = [t for t in surface_tokens(before.text) if t not in ta]

    b, a = before.outcome, after.outcome
    if b == "misconception" and a == "correct":
        verdict, verdict_ar = "resolved", "الفكرة الغلط اختفت من الشرح التاني."
    elif b == "misconception" and a == "misconception" and before.class_id == after.class_id:
        verdict, verdict_ar = "same", "نفس الفكرة الغلط لسه موجودة في الشرح التاني."
    elif b == "misconception" and a == "misconception":
        verdict, verdict_ar = "different", "الفكرة اللي كانت موجودة اتغيّرت، بس ظهرت فكرة تانية."
    elif b == "misconception" and a == "abstain":
        verdict, verdict_ar = "unclear", "الشرح التاني مش واضح كفاية عشان نقول الفكرة راحت ولا لأ."
    elif b == "correct" and a == "correct":
        verdict, verdict_ar = "still_correct", "الشرح التاني كمان ماشي صح."
    elif b == "correct" and a == "misconception":
        verdict, verdict_ar = "regressed", "الشرح التاني فيه فكرة غلط مكانتش في الأول."
    elif b == "abstain" and a == "misconception":
        verdict, verdict_ar = "found", "دلوقتي بقى فيه فكرة غلط واضحة في الشرح."
    else:
        verdict, verdict_ar = "changed", "النتيجة اتغيّرت، بص على التفاصيل."

    return {
        "verdict": verdict,
        "verdict_ar": verdict_ar,
        "before": {"outcome": b, "class_id": before.class_id, "label_ar": before.label_ar,
                   "score": before.score},
        "after": {"outcome": a, "class_id": after.class_id, "label_ar": after.label_ar,
                  "score": after.score},
        "score_delta": round(after.score - before.score, 4),
        "words_added": added[:12],
        "words_removed": removed[:12],
        "question_ar": before.probe_ar,
        "if_held_ar": before.probe_if_held_ar,
        "if_moved_ar": before.probe_if_moved_ar,
    }
