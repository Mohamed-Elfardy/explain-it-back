# Design

## The shape of the problem

A quiz asks "is this statement true?" and gets a bit. An explanation gives you a
paragraph, and the interesting information is *which* wrong idea produced it. So the
task is not classification into right/wrong; it is **matching a paragraph of dialect
Arabic against a small curated library of known wrong ideas**, and being honest when
the paragraph does not match any of them.

That framing decides the architecture:

1. **The library is the model of the domain.** Not a general-purpose model's opinion.
   Every possible answer the tool can give is a sentence a teacher wrote and can defend.
2. **Matching must be cheap, local and inspectable.** Embeddings plus a lexical signal,
   no black-box API, every score visible in the UI.
3. **Abstention is a designed outcome.** The tool has a fourth answer besides the three
   it might give: "I can't tell, tell me more."

## The three signals

| signal | why it is there | what it is bad at |
| --- | --- | --- |
| char 3-gram TF-IDF cosine | survives Arabic spelling variation (أ/ا، ى/ي، ة/ه), diacritics, and morphological variation, with no model at all | shared vocabulary with opposite meaning ("أربع خلايا" vs "خليتين") |
| token Jaccard on light stems | rewards the content words a teacher would circle | same weakness, less tolerant of spelling |
| multilingual sentence embedding | captures meaning when the wording differs a lot ("الجذور بتمتص الغذاء" ≈ "النبات بياخد أكل جاهز من الأرض") | still weak on one-word contradictions |

They are combined per class:

```
score(class) = 0.70 · cos(embedding) + 0.30 · (0.70 · char_cosine + 0.30 · token_jaccard)
```

With no model present the lexical part becomes the whole score. The weights are fixed,
not fitted; only the thresholds are fitted. That keeps the fitting surface small enough
to defend on 74 labelled items.

## The decision rule

```
if the explanation has fewer than 3 content words:      abstain (too short)
if no library sentence survives the quantity guard:      abstain (numbers contradict)
if top.score < tau            (or tau_correct if top is the CORRECT class): abstain
if top.score - second.score < margin:                    abstain (ambiguous)
else: name the top class
```

Three properties matter here:

- **Two bars, not one.** `tau_correct` is the bar for telling a student their
  explanation is sound. A false "you're right" hides exactly the misunderstanding the
  tool exists to find, so that bar is not lower than the misconception bar.
- **The margin** stops the tool from picking a winner between two near-identical scores.
- **The quantity guard** is deterministic and pre-scoring: if the student's numbers
  ("أربع خلايا") and a library sentence's numbers ("خليتين", "2n") are both present and
  disjoint, that sentence is not evidence for anything and is skipped. This is the one
  place where a cheap rule beats a model, because a model happily calls those two
  sentences 0.79 similar.

Thresholds are fitted on a calibration half of the labelled set under a precision
constraint (≥ 90% of confident diagnoses must be right) and reported on the held-out
half. `docs/evaluation.md` shows the numbers and the failures.

## Two attempts, and what "what moved" means

The second attempt is scored by the same engine. `compare_attempts()` returns a verdict
(`resolved`, `same`, `different`, `unclear`, `still_correct`, `regressed`, `found`), the
score delta, and the surface words that appeared or disappeared. It does **not** grade
the student's answer to the follow-up question: judging a free-text answer to an open
question reliably is beyond what this prototype can do honestly, so the app shows the
probe question, both explanation verdicts, and the word-level change, and leaves the
judgement of the probe answer to the teacher or the student. `docs/limitations.md`
records this.

## Request flow

```
browser (RTL, no framework)
   │  POST /api/diagnose {concept_id, text}
   ▼
app.py  (http.server, ThreadingHTTPServer, stdlib only)
   │  engine.diagnose()
   ▼
ConceptIndex (per concept, built once, kept in memory)
   ├─ anchors + wrong_idea_ar + correct anchors
   ├─ idf over char n-grams
   └─ anchor embeddings (cached per process)
   ▼
Diagnosis {outcome, label, probe, scores[], thresholds, evidence anchor}
   │
   └─ /api/compare runs it twice and diffs
```

The API is stateless; the browser holds the two attempts. That is why the whole thing
is one Python file plus three static files, and why it runs on a phone-hotspot laptop
with no internet.

## UI decisions

- **RTL by default, Egyptian Arabic copy.** The tool speaks the dialect the student
  thinks in, not MSA it would have to translate.
- **The "why" panel is not hidden.** Engine name, the two thresholds, the margin, the
  top four classes with bars, and the closest library sentence. If a teacher disagrees
  with the tool, they can see what it matched.
- **No red crosses, no scores out of 10.** A misconception is presented as "the idea
  behind your words", followed by the question that tests it.
- **The before/after screen is the product's memory.** It shows the first verdict, the
  second verdict, the score delta and the words that changed.
