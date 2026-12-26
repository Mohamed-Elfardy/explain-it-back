"""Core engine for قولها بكلامك (Explain it back, Arabic first)."""

from .library import Library, Concept, Misconception
from .text import normalize, tokens, char_ngrams
from .diagnose import ConceptIndex, Diagnosis, Engine, compare_attempts
from .embedders import load_embedder, describe_engine, Embedder

__all__ = [
    "Library", "Concept", "Misconception",
    "normalize", "tokens", "char_ngrams",
    "ConceptIndex", "Diagnosis", "Engine", "compare_attempts",
    "load_embedder", "describe_engine", "Embedder",
]
