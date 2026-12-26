"""Arabic text normalisation and the lexical (no-model) feature extractor.

Everything here is pure standard-library Python: no model, no download, no key.
The normalisation is deliberately conservative: it removes what Egyptian
students vary freely (diacritics, alef/ya/ta-marbuta spelling, tatweel) and
keeps what carries meaning.
"""
from __future__ import annotations

import math
import re
import unicodedata
from typing import Iterable

_TASHKEEL = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_TATWEEL = re.compile(r"\u0640")
_NON_WORD = re.compile(r"[^\w\s\u0621-\u064A]|_", re.UNICODE)

# Function words that carry no content signal in a student explanation.
STOPWORDS = {
    "من", "في", "على", "عن", "الى", "إلى", "ان", "أن", "إن", "اللي", "التي", "الذي",
    "هو", "هي", "هم", "هما", "انا", "أنا", "احنا", "إحنا", "كان", "كانت", "يكون",
    "بيكون", "ده", "دي", "دا", "كده", "زي", "مع", "لكن", "بس", "او", "أو", "و",
    "ثم", "كل", "بعض", "مش", "ما", "لا", "لم", "لن", "قد", "حتى", "عند", "عندي",
    "ليه", "ازاي", "إزاي", "امتى", "فيه", "فيها", "بتاع", "بتاعة", "يعني", "هو",
    "كمان", "برضه", "بقي", "بس", "طبعا", "أكيد", "اكيد", "حاجة", "حاجه", "أنا",
    "بين", "عشان", "علشان", "لو", "لما", "بعد", "قبل", "الان", "الآن", "دلوقتي",
}

_PREFIXES = ("ال", "وال", "بال", "كال", "فال", "لل")
_SUFFIXES = ("ها", "هم", "هما", "كم", "نا", "ية", "ات", "ون", "ين")


def normalize(text: str) -> str:
    """Normalise Arabic text for matching. Keeps word order and spacing."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = _TASHKEEL.sub("", text)
    text = _TATWEEL.sub("", text)
    # unify letter variants that students write interchangeably
    for src, dst in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"),
                     ("ى", "ي"), ("ئ", "ي"), ("ؤ", "و"), ("ة", "ه")):
        text = text.replace(src, dst)
    text = _NON_WORD.sub(" ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


def light_stem(word: str) -> str:
    """Very light, transparent stemming: strip common affixes, nothing else."""
    for p in _PREFIXES:
        if word.startswith(p) and len(word) - len(p) >= 3:
            word = word[len(p):]
            break
    for s in _SUFFIXES:
        if word.endswith(s) and len(word) - len(s) >= 3:
            word = word[: -len(s)]
            break
    return word


def tokens(text: str, drop_stopwords: bool = True) -> list[str]:
    out = []
    for w in normalize(text).split():
        if len(w) < 2:
            continue
        if drop_stopwords and w in STOPWORDS:
            continue
        s = light_stem(w)
        if len(s) >= 2 and not (drop_stopwords and s in STOPWORDS):
            out.append(s)
    return out


def surface_tokens(text: str, drop_stopwords: bool = True) -> list[str]:
    """Words as written (normalised, not stemmed). Used for human-facing diffs."""
    out = []
    for w in normalize(text).split():
        if len(w) < 2 or (drop_stopwords and w in STOPWORDS):
            continue
        out.append(w)
    return out


def char_ngrams(text: str, n: int = 3) -> dict[str, float]:
    """Character n-gram counts over space-padded words.

    Character n-grams survive Arabic spelling variation and morphology far
    better than whole words, which is why they carry the lexical signal.
    """
    counts: dict[str, float] = {}
    for w in normalize(text).split():
        padded = f" {w} "
        for i in range(len(padded) - n + 1):
            g = padded[i : i + n]
            counts[g] = counts.get(g, 0.0) + 1.0
    return counts


# Quantity words are load-bearing in science explanations ("four cells" vs
# "two cells"), so the matcher checks them explicitly.
NUMBER_WORDS = {
    "صفر": "0", "اتنين": "2", "اثنين": "2", "تنين": "2",
    "تلاته": "3", "ثلاثه": "3", "تلات": "3", "اربعه": "4", "اربع": "4",
    "خمسه": "5", "خمس": "5", "سته": "6", "سبعه": "7", "تمانيه": "8",
    "تمنيه": "8", "تمن": "8", "تسعه": "9", "عشره": "10",
    "نص": "0.5", "نصف": "0.5", "ضعف": "2x", "ضعفين": "2x", "اضعاف": "3x",
}
_ATTACHED = ("ب", "و", "ل", "ف", "ك", "ال")


def quantities(text: str) -> set[str]:
    """Numbers and number words in a text, as canonical strings."""
    norm = normalize(text)
    out = set(re.findall(r"\d+(?:\.\d+)?", norm))
    for w in norm.split():
        if w in NUMBER_WORDS:
            out.add(NUMBER_WORDS[w])
            continue
        # "وبنص" / "بالنص": strip up to two attached particles before looking up
        stripped = w
        for _ in range(2):
            for pre in _ATTACHED:
                if stripped.startswith(pre) and len(stripped) > len(pre) + 1:
                    stripped = stripped[len(pre):]
                    break
            if stripped in NUMBER_WORDS:
                out.add(NUMBER_WORDS[stripped])
                break
    return out


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    if dot == 0.0:
        return 0.0
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)
