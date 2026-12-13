"""Text normalisation for matching. The original message is always kept; these functions produce a
*matching copy*.

Arabizi (Tunisian Arabic in Latin letters) uses digits for Arabic sounds: 3=ع, 7=ح, 9=ق, 5=خ, 2=ء, 8=غ.
People also write the same sound with letters (7/h, 9/q/k, 5/kh, 3/a). To match both spellings we
map the digits to letters — **only inside words that mix letters and digits**, never in numbers,
times ("10h30"), dates ("15/01"), ordinals ("2eme") or references ("OLV-7K3PQ2"), which are
protected first.
"""
from __future__ import annotations

import re
import unicodedata

ARABIC_RE = re.compile(r"[؀-ۿ]")
_TASHKEEL = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ]")
_TATWEEL = "ـ"
_AR_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
                         "ڨ": "ق", "ڤ": "ف", "پ": "ب", "گ": "ق", "،": ",", "؟": "?", "؛": ";"})
_REF_RE = re.compile(r"\bolv[\s\-]?[a-z0-9]{6}\b", re.I)
# tokens that look like arabizi but are numbers / times / ordinals / units
_PROTECTED = re.compile(
    r"^(\d{1,2}h\d{0,2}|\d{1,2}:\d{2}|\d{1,2}(am|pm)|\d+(er|ere|eme|ème|e|st|nd|rd|th)|\d+(tnd|dt|dinars?|min|mn)"
    r"|\d{1,2}[/\-.]\d{1,2}([/\-.]\d{2,4})?)$"
)
_ARABIZI_DIGITS = {"3": "a", "7": "h", "9": "q", "5": "kh", "2": "a", "8": "gh"}
_WORD_RE = re.compile(r"[a-z0-9]+|[؀-ۿ]+|[?!.,;:]")
_REPEAT_RE = re.compile(r"(.)\1{2,}")


def has_arabic(text: str) -> bool:
    return bool(ARABIC_RE.search(text))


def arabic_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if ARABIC_RE.match(c)) / len(letters)


def strip_accents(text: str) -> str:
    out = []
    for ch in unicodedata.normalize("NFD", text):
        if unicodedata.category(ch) == "Mn" and not ARABIC_RE.match(ch):
            continue
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


def is_arabizi_token(tok: str) -> bool:
    return (any(c.isdigit() for c in tok) and any(c.isalpha() for c in tok)
            and not _PROTECTED.match(tok) and tok.isascii())


def canon_arabizi(tok: str) -> str:
    """'n7eb' -> 'nheb', '9adech' -> 'qadech', '5ater' -> 'khater', 'a3tini' -> 'aatini'."""
    if not is_arabizi_token(tok):
        return tok
    return "".join(_ARABIZI_DIGITS.get(c, c) for c in tok)


_CONTRACTION = re.compile(r"n't\b")


def norm(text: str) -> str:
    """Matching copy: lower-case, no accents, Arabic letter variants unified, repeated letters
    collapsed, arabizi digits mapped to letters, references removed, punctuation separated."""
    t = unicodedata.normalize("NFKC", text)
    t = t.replace("’", "'").replace("`", "'").replace("œ", "oe").replace("Œ", "oe")
    t = _REF_RE.sub(" ", t)
    t = t.lower()
    t = _CONTRACTION.sub("nt", t)          # can't -> cant, don't -> dont
    t = t.replace("'", " ")                # j'ai -> j ai, l'heure -> l heure
    t = _TASHKEEL.sub("", t).replace(_TATWEEL, "").translate(_AR_MAP)
    t = strip_accents(t)
    t = _REPEAT_RE.sub(r"\1", t)
    tokens = _WORD_RE.findall(t)
    return " ".join(canon_arabizi(tok) for tok in tokens)


def light(text: str) -> str:
    """Lower-case, no Latin accents, Arabic variants unified — but punctuation, digits and Arabizi
    kept as typed (for date / time regexes)."""
    t = unicodedata.normalize("NFKC", text).replace("’", "'").lower()
    t = _TASHKEEL.sub("", t).replace(_TATWEEL, "").translate(_AR_MAP)
    t = strip_accents(t)
    return re.sub(r"\s+", " ", t)


def tokens(text: str) -> list[str]:
    return norm(text).split()


def find_refs(text: str) -> list[str]:
    """Appointment references in canonical form 'OLV-XXXXXX'."""
    out = []
    for m in _REF_RE.finditer(text):
        raw = re.sub(r"[\s\-]", "", m.group(0)).upper()
        out.append("OLV-" + raw[3:])
    return out
