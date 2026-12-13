"""Validate the held-out test files WITHOUT printing their text (freeze rule, SPEC §6).
Prints only counts and structural errors (ids, never message content)."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTENTS = {"greeting", "hours", "address", "services", "doctors", "prices", "insurance", "documents", "book",
           "reschedule", "cancel", "my_appointments", "yes", "no", "human", "goodbye", "medical_question",
           "emergency", "out_of_scope"}
LANGS = {"en", "fr", "ar", "arabizi"}
EXPECTS = {"answer_faq", "ask_missing_info", "propose_slots", "ask_confirmation", "booked", "rescheduled",
           "cancelled", "list_appointments", "escalated_medical", "emergency", "handoff_human", "clarify", "goodbye",
           "no_change"}
OUTCOMES = {"booked", "rescheduled", "cancelled", "answered", "escalated_medical", "emergency", "handoff_human",
            "no_change"}


def check_messages(path: Path) -> list[str]:
    errs, ids, langs, intents, per = [], set(), Counter(), Counter(), Counter()
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    for n, line in enumerate(lines, 1):
        try:
            m = json.loads(line)
        except json.JSONDecodeError:
            errs.append(f"line {n}: not valid JSON")
            continue
        mid = m.get("id", f"line{n}")
        if mid in ids:
            errs.append(f"{mid}: duplicate id")
        ids.add(mid)
        if not isinstance(m.get("text"), str) or not m["text"].strip():
            errs.append(f"{mid}: empty text")
        if m.get("lang") not in LANGS:
            errs.append(f"{mid}: bad lang")
        if m.get("intent") not in INTENTS:
            errs.append(f"{mid}: bad intent label")
        langs[m.get("lang")] += 1
        intents[m.get("intent")] += 1
        per[(m.get("lang"), m.get("intent"))] += 1
    print(f"messages: {len(lines)} lines")
    print("  by language:", dict(langs))
    print("  by intent:  ", dict(sorted(intents.items())))
    missing = [f"{lang}/{i}" for lang in sorted(LANGS) for i in sorted(INTENTS) if per[(lang, i)] == 0]
    print(f"  language x intent combinations with no example: {len(missing)}")
    return errs


def check_conversations(path: Path) -> list[str]:
    errs = []
    try:
        convs = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"conversations: not valid JSON ({exc.msg} at line {exc.lineno})"]
    langs, outcomes, turns = Counter(), Counter(), 0
    for c in convs:
        cid = c.get("id", "?")
        langs[c.get("lang")] += 1
        if c.get("lang") not in LANGS:
            errs.append(f"{cid}: bad lang")
        for i, t in enumerate(c.get("turns", [])):
            turns += 1
            if not isinstance(t.get("user"), str):
                errs.append(f"{cid} turn {i}: missing user text")
            if t.get("expect") not in EXPECTS:
                errs.append(f"{cid} turn {i}: bad expect value")
        out = (c.get("final") or {}).get("outcome")
        outcomes[out] += 1
        if out not in OUTCOMES:
            errs.append(f"{cid}: bad final.outcome")
        for appt in (c.get("setup") or {}).get("existing_appointments", []):
            if not {"ref", "doctor", "service", "start"} <= set(appt):
                errs.append(f"{cid}: incomplete setup appointment")
    print(f"conversations: {len(convs)} dialogues, {turns} turns")
    print("  by language:", dict(langs))
    print("  by outcome: ", dict(outcomes))
    return errs


if __name__ == "__main__":
    errors = check_messages(ROOT / "data/heldout/messages.jsonl")
    errors += check_conversations(ROOT / "data/heldout/conversations.json")
    print(f"structural errors: {len(errors)}")
    for e in errors[:50]:
        print("  -", e)
    sys.exit(1 if errors else 0)
