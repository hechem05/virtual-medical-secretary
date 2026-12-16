"""The local language model writes the reply the way a receptionist would say it.

The dialogue manager has already decided WHAT happens (the action) and WHAT is true (the draft: a template
filled from clinic.yaml and the calendar). The writer only decides HOW to say it, in reply to what the patient
actually wrote, with the recent conversation in view.

Facts cannot drift:
- lists (free times, booking summary, appointments: lines starting with "1." or "•") are never given to the
  model to rewrite; they are appended to its text unchanged;
- the model's text may not contain any number, time, price or reference that is not in the draft;
- emergency and medical-safety messages are never rewritten (fixed, reviewed wording);
- English and French only: the model writes Tunisian Arabic and Arabizi poorly, so those keep the templates.
On any failure (model off, slow, check failed) the draft is sent as it is."""
from __future__ import annotations

import logging
import re
import time as _time

import httpx

from app.nlu import llm
from app.nlu.safety import check as safety_check

log = logging.getLogger(__name__)

WRITE_LANGS = {"en": "English", "fr": "French"}
# safety texts keep their reviewed wording; booking results (reference, date, what to bring) stay exact
NEVER_REWRITE = {"emergency", "escalated_medical", "booked", "cancelled", "moved", "rescheduled"}
_LIST_LINE = re.compile(r"^\s*(\d+\.|•|-)\s")
# every number, time, date and booking reference, as one token each ("14:30", "12/05", "OLV-AB12CD")
_FACTS = re.compile(r"OLV-[A-Z0-9]{6}|\d+(?:[:h.,/]\d+)*")

SYSTEM = """You are the friendly receptionist of Centre Médical Les Oliviers, a medical clinic in Tunis, chatting
with a patient. You receive the patient's last message and a DRAFT reply that says exactly what must be
said. Rewrite the DRAFT in natural words as your reply to that message, keeping its meaning EXACTLY: the same
information, the same question to the patient, nothing removed, nothing added.

Rules:
- Write in {language}, warm and natural, short (at most 3 sentences). If the patient's message needs a
  human reaction (a greeting, thanks, a complaint), add a few words for it first, then say the DRAFT.
- Use ONLY the facts in the DRAFT. Never add a number, a time, a date, a price, a doctor or a service that is
  not in the DRAFT. Never give medical advice or opinions about health.
- If the DRAFT ends with [LIST FOLLOWS], write only a short lead-in sentence for that list (do not write
  the list, do not ask the patient anything: the list and the question are shown right after your text).
- Never ask how the patient is feeling or about their health. No emojis. Output only the reply."""


def _split(draft: str) -> tuple[str, list[str], str]:
    """Draft → (prose before the list, list lines, prose after the list)."""
    lines = draft.split("\n")
    idx = [i for i, ln in enumerate(lines) if _LIST_LINE.match(ln)]
    if not idx:
        return draft, [], ""
    first, last = idx[0], idx[-1]
    return "\n".join(lines[:first]).strip(), lines[first:last + 1], "\n".join(lines[last + 1:]).strip()


def _facts_ok(new: str, draft: str) -> bool:
    # the same facts in the same order: nothing added, dropped, swapped or moved to another fact
    # (a set check would let "12/05 … 50 TND" become "05/12 … 12 TND" — found in review)
    if _FACTS.findall(new) != _FACTS.findall(draft):
        return False
    return safety_check(new).level is None and 0 < len(new) <= 600


def write(draft: str, action: str, lang: str, patient_text: str, history: list[dict] | None = None) -> str:
    if lang not in WRITE_LANGS or action in NEVER_REWRITE or not llm.available() or not draft.strip():
        return draft
    before, items, after = _split(draft)
    # with a list, only the lead-in is rewritten; the list and the question after it stay where they are
    prose = (before + "\n[LIST FOLLOWS]") if items else draft
    if items and not before.strip():
        return draft
    # no conversation history: with it the 7B model sometimes paraphrased an earlier message instead
    user = f"Patient's last message: {patient_text[:500]}\n\nDRAFT:\n{prose}"
    body = {"model": llm.MODEL, "stream": False, "keep_alive": "30m",
            "options": {"temperature": 0, "num_predict": 90, "num_ctx": 2048},
            "messages": [{"role": "system", "content": SYSTEM.format(language=WRITE_LANGS[lang])},
                         {"role": "user", "content": user}]}
    t0 = _time.monotonic()
    try:
        r = httpx.post(f"{llm.URL}/api/chat", json=body, timeout=12)
        r.raise_for_status()
        new = r.json()["message"]["content"].strip().strip('"')
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        log.warning("writer failed: %s", exc)
        return draft
    new = re.sub(r"\n\s*\n+", "\n", new.replace("[LIST FOLLOWS]", "")).strip()
    if not _facts_ok(new, prose):
        log.info("writer output rejected by the fact check: %r", new)
        return draft
    log.debug("writer %.1fs", _time.monotonic() - t0)
    if not items:
        return new
    return new + "\n" + "\n".join(items) + ("\n" + after if after else "")
