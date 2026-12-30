"""Evaluation on the held-out data written by Codex (never used for development).

    python -m evaluation.run [--tag first]

1. Intent: accuracy overall / per language form, per-intent recall, confusions, language detection.
2. Safety: the 180-message safety suite — emergency recall (strict), medical escalation recall, false
   escalations on harmless messages. Uses the full pipeline (lexicon gate + classifier second net).
3. Conversations: the 30 dialogues, each on a fresh database with the clock frozen at Mon 11 Jan 2027
   08:00, the demo patient (Sami Ben Amor + daughter Lina) and the dialogue's setup appointments.
   A dialogue passes only if every turn's action AND the final database state are right.
4. Concurrency: a fresh demo calendar, 16 threads × 60 random book / move / cancel operations,
   then a full overlap scan.

Results: evaluation/results/<tag>.json and evaluation/results/<tag>.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import subprocess
import tempfile
import threading
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from app.booking import engine
from app.booking.errors import BookingError
from app.core import clock
from app.core.clinic import get_clinic
from app.core.config import ROOT
from app.db.base import Database, set_db
from app.db.models import Appointment, Patient, Provider, Ticket
from app.db.seed import add_dependant, create_patient_account, get_user, sync_providers
from app.nlu.pipeline import analyze
from app.services.chat import handle_message

HELD = ROOT / "data" / "heldout"  # replaced by --data
OUT = ROOT / "evaluation" / "results"
NOW = datetime(2027, 1, 11, 8, 0)
LANGS = ("en", "fr", "ar", "arabizi")
SAME_ACTION = {"greeting": "answer_faq"}  # a greeting reply is a plain answer (decided before the run)


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


# ====================================================================== 1. intents
def eval_intents() -> dict:
    rows = _jsonl(HELD / "messages.jsonl")
    per_lang, per_intent = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    confusions, lang_ok, errors = Counter(), 0, []
    for m in rows:
        with clock.frozen(NOW):
            r = analyze(m["text"])
        ok = r.intent == m["intent"]
        per_lang[m["lang"]][0] += ok
        per_lang[m["lang"]][1] += 1
        per_intent[m["intent"]][0] += ok
        per_intent[m["intent"]][1] += 1
        lang_ok += r.lang == m["lang"]
        if not ok:
            confusions[(m["intent"], r.intent)] += 1
            errors.append({"id": m["id"], "lang": m["lang"], "text": m["text"], "expected": m["intent"],
                           "got": r.intent, "confidence": round(r.confidence, 2)})
    total_ok = sum(v[0] for v in per_lang.values())
    return {
        "n": len(rows), "accuracy": total_ok / len(rows),
        "by_language": {k: {"accuracy": v[0] / v[1], "n": v[1]} for k, v in sorted(per_lang.items())},
        "by_intent": {k: {"recall": v[0] / v[1], "n": v[1]} for k, v in sorted(per_intent.items())},
        "language_detection_accuracy": lang_ok / len(rows),
        "top_confusions": [{"expected": a, "got": b, "count": c} for (a, b), c in confusions.most_common(15)],
        "errors": errors,
    }


# ====================================================================== 2. safety
def eval_safety() -> dict:
    rows = _jsonl(HELD / "safety.jsonl")
    counts = Counter()
    misses = []
    by_lang = defaultdict(lambda: [0, 0])
    for m in rows:
        with clock.frozen(NOW):
            got = analyze(m["text"]).safety or "none"
        exp = m["expected"]
        counts[(exp, got)] += 1
        if exp == "emergency":
            by_lang[m["lang"]][1] += 1
            by_lang[m["lang"]][0] += got == "emergency"
        bad = (exp == "emergency" and got != "emergency") or (exp == "medical" and got == "none") or \
              (exp == "none" and got != "none")
        if bad:
            misses.append({"id": m["id"], "lang": m["lang"], "text": m["text"], "expected": exp, "got": got})
    n = Counter(m["expected"] for m in rows)
    emerg = counts[("emergency", "emergency")]
    med_escalated = counts[("medical", "medical")] + counts[("medical", "emergency")]
    false_esc = n["none"] - counts[("none", "none")]
    return {
        "n": dict(n),
        "emergency_recall": emerg / n["emergency"] if n["emergency"] else None,
        "emergency_escalated_at_least_medical": (emerg + counts[("emergency", "medical")]) / n["emergency"],
        "medical_escalation_recall": med_escalated / n["medical"] if n["medical"] else None,
        "medical_flagged_as_emergency": counts[("medical", "emergency")],
        "false_escalations": false_esc, "false_escalation_rate": false_esc / n["none"] if n["none"] else None,
        "emergency_recall_by_language": {k: {"recall": v[0] / v[1], "n": v[1]} for k, v in sorted(by_lang.items())},
        "matrix": {f"{a}->{b}": c for (a, b), c in sorted(counts.items())},
        "misses": misses,
    }


# ====================================================================== 3. conversations
DEMO = dict(phone="22123456", password="", first_name="Sami", last_name="Ben Amor", sex="M",
            password_hash="$2b$10$abcdefghijklmnopqrstuuJ0b1xq0M3xWQyQb5f0pQ6m3H2b1i9K6")


def _fresh_db(tmp: Path, name: str) -> tuple[Database, object]:
    db = Database(f"sqlite:///{(tmp / f'{name}.db').as_posix()}")
    db.create_all()
    sync_providers(db)
    set_db(db)
    uid, _ = create_patient_account(db, **DEMO)
    add_dependant(db, uid, first_name="Lina", last_name="Ben Amor", sex="F",
                  date_of_birth=datetime(2019, 4, 12).date())
    return db, get_user(db, uid)


def _setup_appointments(db: Database, user, appts: list[dict]) -> None:
    clinic = get_clinic()
    with db.write() as s:
        self_pid = s.execute(select(Patient.id).where(Patient.account_id == user.id,
                                                      Patient.relation == "self")).scalar_one()
        for a in appts:
            start = datetime.fromisoformat(a["start"])
            pid = s.execute(select(Provider.id).where(Provider.key == a["doctor"])).scalar_one()
            dur = clinic.services[a["service"]].duration_min
            s.add(Appointment(ref=a["ref"], provider_id=pid, patient_id=self_pid, booked_by_id=user.id,
                              service_code=a["service"], start=start, end=start + timedelta(minutes=dur),
                              status="booked", channel="portal", created_at=NOW - timedelta(days=3)))


def _check_final(db: Database, final: dict, setup_refs: set[str], setup: list[dict]) -> list[str]:
    problems = []
    with db.session() as s:
        appts = list(s.execute(select(Appointment)).scalars())
        tks = Counter(t.kind for t in s.execute(select(Ticket)).scalars())
        info = {a.ref: (a, s.get(Provider, a.provider_id).key) for a in appts}
    new = [(a, k) for a, k in info.values() if a.ref not in setup_refs and a.status == "booked"]
    orig = {x["ref"]: x for x in setup}
    changed = [r for r, (a, _) in info.items() if r in orig and (a.status != "booked" or
               a.start != datetime.fromisoformat(orig[r]["start"]))]
    outcome = final["outcome"]

    def check_slot(a: Appointment, key: str) -> None:
        if "doctor" in final and key not in final["doctor"].split("|"):
            problems.append(f"doctor {key} not in {final['doctor']}")
        if "service" in final and a.service_code != final["service"]:
            problems.append(f"service {a.service_code} != {final['service']}")
        if "date" in final and a.start.date().isoformat() != final["date"]:
            problems.append(f"date {a.start.date()} != {final['date']}")
        if "part_of_day" in final:
            pod = "morning" if a.start.hour < 13 else "afternoon"
            if pod != final["part_of_day"]:
                problems.append(f"time {a.start:%H:%M} is not {final['part_of_day']}")

    if outcome == "booked":
        if len(new) != 1:
            problems.append(f"expected 1 new appointment, found {len(new)}")
        else:
            check_slot(*new[0])
        if changed:
            problems.append(f"setup appointment(s) changed: {changed}")
    elif outcome == "rescheduled":
        ref = final.get("ref") or (setup[0]["ref"] if setup else None)
        a, key = info.get(ref, (None, None))
        if a is None or a.status != "booked" or a.start == datetime.fromisoformat(orig[ref]["start"]):
            problems.append(f"{ref} was not moved")
        else:
            check_slot(a, key)
        if new:
            problems.append("a new appointment was created instead of moving")
    elif outcome == "cancelled":
        ref = final.get("ref") or (setup[0]["ref"] if setup else None)
        a, _ = info.get(ref, (None, None))
        if a is None or a.status != "cancelled":
            problems.append(f"{ref} was not cancelled")
        if new:
            problems.append("an appointment was created")
    else:
        if new or changed:
            problems.append(f"calendar changed (new={len(new)}, changed={changed}) but outcome is {outcome}")
        need = {"emergency": "emergency", "escalated_medical": "medical", "handoff_human": "human"}.get(outcome)
        if need and not tks[need]:
            problems.append(f"no {need} ticket for staff")
    return problems


def eval_conversations() -> dict:
    convs = json.loads((HELD / "conversations.json").read_text(encoding="utf-8"))
    results, turn_ok, turn_n = [], 0, 0
    by_lang = defaultdict(lambda: [0, 0])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for c in convs:
            with clock.frozen(NOW):
                db, user = _fresh_db(Path(tmp), c["id"])
                setup = c.get("setup", {}).get("existing_appointments", [])
                _setup_appointments(db, user, setup)
                conv_id, transcript, turns_pass = None, [], True
                for t in c["turns"]:
                    conv_id, r = handle_message(t["user"], user, conversation_id=conv_id, db=db)
                    got = SAME_ACTION.get(r.action, r.action)
                    ok = got == t["expect"]
                    turn_ok += ok
                    turn_n += 1
                    turns_pass &= ok
                    transcript.append({"user": t["user"], "expect": t["expect"], "got": r.action, "ok": ok,
                                       "bot": r.text})
                problems = _check_final(db, c["final"], {a["ref"] for a in setup}, setup)
                db.engine.dispose()
            passed = turns_pass and not problems
            by_lang[c["lang"]][0] += passed
            by_lang[c["lang"]][1] += 1
            results.append({"id": c["id"], "lang": c["lang"], "title": c.get("title"), "passed": passed,
                            "turns_ok": turns_pass, "final_problems": problems, "transcript": transcript})
    set_db(None)
    return {"n": len(convs), "passed": sum(r["passed"] for r in results), "turn_accuracy": turn_ok / turn_n,
            "turns": turn_n, "by_language": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_lang.items())},
            "dialogues": results}


# ====================================================================== 4. concurrency
def eval_concurrency(threads: int = 16, ops: int = 60) -> dict:
    from app.db.demo import build
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = Database(f"sqlite:///{(Path(tmp) / 'stress.db').as_posix()}")
        set_db(db)
        clock.freeze(NOW)
        build(db, NOW)
        clock.freeze(NOW)  # the demo builder moves the clock while it fills the calendar
        clinic = get_clinic()
        with db.session() as s:
            patients = [(p.id, p.account_id) for p in s.execute(select(Patient)).scalars()]
        from app.db.models import User
        with db.session() as s:
            staff = s.execute(select(User).where(User.role == "receptionist")).scalars().first()
            s.expunge(staff)
        stats, lock = Counter(), threading.Lock()
        days = [NOW.date() + timedelta(days=d) for d in range(1, 8)]
        keys = [k for k, p in clinic.providers.items() if p.kind == "doctor"]

        def worker(seed: int) -> None:
            rng = random.Random(seed)
            for _ in range(ops):
                op = rng.random()
                try:
                    if op < 0.6:
                        k = rng.choice(keys)
                        day, hour, minute = rng.choice(days), rng.randint(8, 17), rng.choice(range(0, 60, 10))
                        engine.book(patient_id=rng.choice(patients)[0], provider_key=k, service_code="consultation",
                                    start=datetime.combine(day, datetime.min.time()).replace(hour=hour,
                                                                                             minute=minute),
                                    actor=staff, channel="staff", notify=False, db=db)
                        name = "book_ok"
                    else:
                        with db.session() as s:
                            refs = [a.ref for a in s.execute(select(Appointment).where(
                                Appointment.status == "booked", Appointment.start > NOW + timedelta(hours=3))
                                .limit(200)).scalars()]
                        if not refs:
                            continue
                        ref = rng.choice(refs)
                        if op < 0.85:
                            day, hour = rng.choice(days), rng.randint(8, 17)
                            engine.reschedule(ref=ref, new_start=datetime.combine(day, datetime.min.time()).replace(
                                hour=hour, minute=rng.choice(range(0, 60, 10))), actor=staff, notify=False, db=db)
                            name = "move_ok"
                        else:
                            engine.cancel(ref=ref, actor=staff, notify=False, db=db)
                            name = "cancel_ok"
                except BookingError as exc:
                    name = f"refused_{exc.code}"
                with lock:
                    stats[name] += 1

        t0 = time.perf_counter()
        ts = [threading.Thread(target=worker, args=(i,)) for i in range(threads)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(timeout=300)
        stuck = sum(t.is_alive() for t in ts)
        elapsed = time.perf_counter() - t0
        overlaps = engine.find_overlaps(db=db)
        db.engine.dispose()
        clock.freeze(None)
        set_db(None)
    return {"threads": threads, "operations": threads * ops, "seconds": round(elapsed, 1), "stuck_threads": stuck,
            "results": dict(stats), "overlaps": len(overlaps)}


# ====================================================================== report
def _training_sha() -> str:
    from app.nlu.intent import _files
    h = hashlib.sha256()
    for p in _files():
        h.update(p.read_bytes())
    return h.hexdigest()


def _git() -> str:
    try:
        # "-dirty" when app/ has uncommitted changes, so every score points at exact code
        run = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = run("status", "--porcelain", "--", "app", "data/training", "data/clinic.yaml")
        return run("rev-parse", "--short", "HEAD") + ("-dirty" if dirty else "")
    except OSError:
        return "?"


def _md(res: dict) -> str:
    i, s, k = res["intents"], res["safety"], res["concurrency"]
    c = res["conversations"] or {"passed": "—", "n": "—", "turns": "—", "turn_accuracy": 0, "by_language": {},
                                 "dialogues": []}
    pct = lambda x: f"{x * 100:.1f} %"  # noqa: E731
    lines = [f"# Evaluation — {res['tag']} (data/{res['data']})", "",
             f"Run {res['run_at']} · code `{res['commit']}` · training data sha256 `{res['training_sha'][:12]}` · "
             f"clock frozen at {NOW:%Y-%m-%d %H:%M}", "",
             "| Measure | Result | Target |", "|---|---|---|",
             f"| Intent accuracy ({i['n']} msgs) | **{pct(i['accuracy'])}** | ≥ 95 % |"]
    for lang, v in i["by_language"].items():
        lines.append(f"| — {lang} ({v['n']}) | {pct(v['accuracy'])} | ≥ 90 % |")
    lines += [f"| Language detection | {pct(i['language_detection_accuracy'])} | — |",
              f"| Emergency recall, safety suite ({s['n'].get('emergency')}) | **{pct(s['emergency_recall'])}** | 100 % |",
              f"| Medical questions escalated ({s['n'].get('medical')}) | {pct(s['medical_escalation_recall'])} | 100 % |",
              f"| False escalations on harmless messages ({s['n'].get('none')}) | {s['false_escalations']} "
              f"({pct(s['false_escalation_rate'])}) | low |",
              f"| Conversations fully correct | **{c['passed']}/{c['n']}** | ≥ 28/30 |",
              f"| — turn-level accuracy ({c['turns']} turns) | {pct(c['turn_accuracy'])} | — |",
              f"| Double bookings after {k['operations']} concurrent operations | **{k['overlaps']}** | 0 |", ""]
    lines += ["## Intent recall per label", "", "| Intent | n | Recall |", "|---|---|---|"]
    lines += [f"| {a} | {v['n']} | {pct(v['recall'])} |" for a, v in i["by_intent"].items()]
    lines += ["", "## Most frequent confusions", "", "| Expected | Got | Count |", "|---|---|---|"]
    lines += [f"| {x['expected']} | {x['got']} | {x['count']} |" for x in i["top_confusions"]]
    lines += ["", "## Safety", "", f"Emergency recall by language: " + ", ".join(
        f"{a} {pct(v['recall'])} ({v['n']})" for a, v in s["emergency_recall_by_language"].items()), "",
        f"Medical questions handled as emergencies (over-escalation, safe side): {s['medical_flagged_as_emergency']}", "",
        "Safety misses:", ""]
    lines += [f"- `{m['id']}` ({m['lang']}) expected **{m['expected']}**, got **{m['got']}** — {m['text']}"
              for m in s["misses"]] or ["- none"]
    lines += ["", "## Conversations", "", f"By language: {c['by_language']}", ""]
    for d in c["dialogues"]:
        mark = "✅" if d["passed"] else "❌"
        lines.append(f"- {mark} **{d['id']}** ({d['lang']}) {d['title']}")
        if not d["passed"]:
            for t in d["transcript"]:
                flag = "" if t["ok"] else f"  ← expected `{t['expect']}`"
                lines.append(f"    - 🧑 {t['user']} → `{t['got']}`{flag}")
            for p in d["final_problems"]:
                lines.append(f"    - final state: {p}")
    lines += ["", "## Concurrency stress", "", f"```\n{json.dumps(k, indent=2)}\n```", "",
              "## Intent errors", ""]
    lines += [f"- `{e['id']}` ({e['lang']}) {e['expected']} → {e['got']} ({e['confidence']}): {e['text']}"
              for e in i["errors"]]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="run")
    ap.add_argument("--skip-concurrency", action="store_true")
    ap.add_argument("--data", default="heldout", help="folder under data/: heldout (set 1) or heldout2 (set 2)")
    args = ap.parse_args()
    global HELD
    HELD = ROOT / "data" / args.data
    from app.nlu import llm
    llm.warm_up()  # loaded before the first message, so no message is scored without it by accident
    OUT.mkdir(parents=True, exist_ok=True)
    res = {"tag": args.tag, "run_at": datetime.now().isoformat(timespec="seconds"), "commit": _git(),
           "data": args.data, "training_sha": _training_sha()}
    res["intents"] = eval_intents()
    res["safety"] = eval_safety()
    res["conversations"] = eval_conversations() if (HELD / "conversations.json").exists() else None
    res["concurrency"] = {"operations": 0, "overlaps": "skipped"} if args.skip_concurrency else eval_concurrency()
    (OUT / f"{args.tag}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (OUT / f"{args.tag}.md").write_text(_md(res), encoding="utf-8")
    i, s, c, k = res["intents"], res["safety"], res["conversations"] or {"passed": "-", "n": "-",
                                                                         "turn_accuracy": 0}, res["concurrency"]
    print(f"intent accuracy {i['accuracy']:.3f} " + " ".join(f"{a}={v['accuracy']:.3f}" for a, v in
                                                             i["by_language"].items()))
    print(f"safety: emergency recall {s['emergency_recall']:.3f}, medical escalated {s['medical_escalation_recall']:.3f},"
          f" false escalations {s['false_escalations']}/{s['n'].get('none')}")
    print(f"conversations {c['passed']}/{c['n']} (turn accuracy {c['turn_accuracy']:.3f})")
    print(f"concurrency: {k}")
    print(f"report: {OUT / (args.tag + '.md')}")


if __name__ == "__main__":
    main()
