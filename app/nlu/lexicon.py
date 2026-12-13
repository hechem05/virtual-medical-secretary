"""Typo-tolerant phrase matching used by the safety gate, language detection and entity extraction.

A phrase matches when its words appear in the message **in order**, with at most ``max_gap`` other
words between consecutive phrase words. Words are compared after "squashing" (double letters removed,
Arabic article/conjunction prefixes stripped) and with a small edit distance for longer words, so
"najjemch"/"najemch", "respirer"/"respier", "والصدر"/"الصدر" all match.
"""
from __future__ import annotations

import re
from functools import lru_cache

from app.nlu.normalize import norm

_DOUBLE = re.compile(r"(.)\1+")
_AR_PREFIXES = ("وال", "بال", "فال", "كال", "لل", "ال", "و", "ف")


def squash(tok: str) -> str:
    tok = _DOUBLE.sub(r"\1", tok)
    if tok and "؀" <= tok[0] <= "ۿ":
        for p in _AR_PREFIXES:
            # the conjunction و ("and") is glued to short words too: "وما" -> "ما"
            min_rest = 2 if p == "و" else 3
            if tok.startswith(p) and len(tok) - len(p) >= min_rest:
                tok = tok[len(p):]
                break
    return tok


@lru_cache(maxsize=200_000)
def _close(a: str, b: str) -> bool:
    """One typo allowed in words of 6+ letters (two from 10+), and the first letter must match.
    Short words are never fuzzy: "place"≠"plaie", "move"≠"mole", "veux"≠"peux", "centre"≠"ventre"
    (evaluation #1 showed that loose matching on short words escalated ordinary clinic questions)."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if min(la, lb) < 6 or abs(la - lb) > 2 or a[0] != b[0]:
        return False
    limit = 1 if min(la, lb) < 10 else 2
    # banded Levenshtein
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        best = cur[0]
        for j in range(1, lb + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] != b[j - 1]))
            best = min(best, cur[j])
        if best > limit:
            return False
        prev = cur
    return prev[lb] <= limit


class PhraseSet:
    """A named list of phrases; ``match(tokens)`` returns the first matching phrase or None."""

    def __init__(self, phrases: list[str], max_gap: int = 2, fuzzy: bool = True):
        self.max_gap = max_gap
        self.fuzzy = fuzzy
        self.phrases: list[tuple[str, tuple[str, ...]]] = []
        for p in phrases:
            toks = tuple(squash(t) for t in norm(p).split() if t not in "?!.,;:")
            if toks:
                self.phrases.append((p, toks))

    def _word_eq(self, a: str, b: str) -> bool:
        if a == b:
            return True
        # plural endings are always accepted ("headaches", "medicaments", "genoux"); typos only when fuzzy
        if len(b) >= 3 and a[-1:] in ("s", "x") and a[:-1] == b:
            return True
        return self.fuzzy and _close(a, b)

    def _at(self, msg: list[str], k: int, w: str) -> int:
        """Does phrase word ``w`` match at position k? Returns the last message position used
        (k, or k+1 when the patient split one word in two: "net naffes" = "netnaffes"), or -1."""
        if self._word_eq(msg[k], w):
            return k
        # joined words must match exactly: "suivi de" -> "suivide" must never become "suicide"
        if k + 1 < len(msg) and len(w) >= 6 and msg[k] + msg[k + 1] == w:
            return k + 1
        return -1

    def _match_one(self, msg: list[str], ph: tuple[str, ...]) -> bool:
        n = len(msg)
        for start in range(n):
            pos = self._at(msg, start, ph[0])
            if pos < 0:
                continue
            ok = True
            for w in ph[1:]:
                found = False
                for k in range(pos + 1, min(n, pos + 2 + self.max_gap)):
                    end = self._at(msg, k, w)
                    if end >= 0:
                        pos, found = end, True
                        break
                if not found:
                    ok = False
                    break
            if ok:
                return True
        return False

    def match(self, msg_tokens: list[str]) -> str | None:
        for raw, ph in self.phrases:
            if self._match_one(msg_tokens, ph):
                return raw
        return None

    def matches(self, msg_tokens: list[str]) -> list[str]:
        return [raw for raw, ph in self.phrases if self._match_one(msg_tokens, ph)]


def msg_tokens(text: str) -> list[str]:
    return [squash(t) for t in norm(text).split() if t not in "?!.,;:"]
