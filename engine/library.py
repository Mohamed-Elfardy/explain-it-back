"""Loading and validating the hand-written misconception library."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "content" / "concepts.json"

REQUIRED_MISCONCEPTION_FIELDS = (
    "id", "label_ar", "wrong_idea_ar", "why_wrong_ar", "probe_ar",
    "probe_if_held_ar", "probe_if_moved_ar", "anchors_ar",
)


@dataclass
class Misconception:
    id: str
    label_ar: str
    wrong_idea_ar: str
    why_wrong_ar: str
    probe_ar: str
    probe_if_held_ar: str
    probe_if_moved_ar: str
    anchors_ar: list[str] = field(default_factory=list)


@dataclass
class Concept:
    id: str
    title_ar: str
    subject_ar: str
    summary_ar: str
    misconceptions: list[Misconception] = field(default_factory=list)
    correct_anchors_ar: list[str] = field(default_factory=list)
    clarify_ar: str = ""
    stretch_ar: str = ""

    def misconception(self, mid: str) -> Optional[Misconception]:
        for m in self.misconceptions:
            if m.id == mid:
                return m
        return None


class Library:
    """The curated misconception library, loaded from content/concepts.json."""

    def __init__(self, concepts: list[Concept], version: str = "", language: str = ""):
        self.concepts = concepts
        self.version = version
        self.language = language
        self._by_id = {c.id: c for c in concepts}

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Library":
        path = Path(path) if path else DEFAULT_PATH
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        concepts = []
        seen: set[str] = set()
        for c in data["concepts"]:
            mcs = []
            for m in c["misconceptions"]:
                missing = [k for k in REQUIRED_MISCONCEPTION_FIELDS if not m.get(k)]
                if missing:
                    raise ValueError(f"misconception {m.get('id')} missing {missing}")
                if m["id"] in seen:
                    raise ValueError(f"duplicate misconception id {m['id']}")
                seen.add(m["id"])
                mcs.append(Misconception(
                    id=m["id"], label_ar=m["label_ar"], wrong_idea_ar=m["wrong_idea_ar"],
                    why_wrong_ar=m["why_wrong_ar"], probe_ar=m["probe_ar"],
                    probe_if_held_ar=m["probe_if_held_ar"],
                    probe_if_moved_ar=m["probe_if_moved_ar"],
                    anchors_ar=list(m["anchors_ar"]),
                ))
            if not c.get("correct_anchors_ar"):
                raise ValueError(f"concept {c['id']} has no correct_anchors_ar")
            concepts.append(Concept(
                id=c["id"], title_ar=c["title_ar"], subject_ar=c["subject_ar"],
                summary_ar=c["summary_ar"], misconceptions=mcs,
                correct_anchors_ar=list(c["correct_anchors_ar"]),
                clarify_ar=c.get("clarify_ar", ""),
                stretch_ar=c.get("stretch_ar", ""),
            ))
        return cls(concepts, data.get("version", ""), data.get("language", ""))

    # -- lookups -------------------------------------------------------
    def get(self, concept_id: str) -> Concept:
        if concept_id not in self._by_id:
            raise KeyError(f"unknown concept {concept_id}")
        return self._by_id[concept_id]

    def all_misconceptions(self) -> list[tuple[Concept, Misconception]]:
        return [(c, m) for c in self.concepts for m in c.misconceptions]

    def find_misconception(self, mid: str) -> tuple[Concept, Misconception] | tuple[None, None]:
        for c in self.concepts:
            m = c.misconception(mid)
            if m:
                return c, m
        return None, None

    def stats(self) -> dict:
        return {
            "concepts": len(self.concepts),
            "misconceptions": sum(len(c.misconceptions) for c in self.concepts),
            "anchors": sum(len(m.anchors_ar) for c in self.concepts for m in c.misconceptions),
            "correct_anchors": sum(len(c.correct_anchors_ar) for c in self.concepts),
            "probes": sum(len(c.misconceptions) for c in self.concepts),
        }
