"""Zero double bookings under concurrency — the brief's hard requirement.

Threads share one SQLite file in WAL mode, exactly like the API under load. After each test the whole
calendar is scanned for overlaps (by doctor and by patient); the scan must be empty."""
from __future__ import annotations

import random
import threading
from collections import Counter
from datetime import date, datetime, time, timedelta

from app.booking import engine
from app.booking import errors as E

TUE = date(2027, 1, 12)


def run_parallel(funcs):
    """Start all callables at the same instant; return each one's result or exception."""
    barrier = threading.Barrier(len(funcs))
    results: list = [None] * len(funcs)

    def worker(i, fn):
        barrier.wait()
        try:
            results[i] = fn()
        except Exception as exc:  # noqa: BLE001
            results[i] = exc

    threads = [threading.Thread(target=worker, args=(i, fn)) for i, fn in enumerate(funcs)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)
    stuck = [i for i, t in enumerate(threads) if t.is_alive()]
    assert not stuck, f"workers still running after 120 s: {stuck}"
    return results


def test_write_sessions_take_the_lock_first(db):
    """The whole guarantee rests on this: Database.write() must open with BEGIN IMMEDIATE (lock taken
    before the overlap check); ordinary sessions use BEGIN DEFERRED."""
    from sqlalchemy import event, text

    seen: list[str] = []
    listener = lambda conn, cursor, stmt, *a: seen.append(stmt)  # noqa: E731
    event.listen(db.engine, "before_cursor_execute", listener)
    try:
        with db.write() as s:
            s.execute(text("select 1"))
        with db.session() as s:
            s.execute(text("select 1"))
    finally:
        event.remove(db.engine, "before_cursor_execute", listener)
    begins = [x for x in seen if x.startswith("BEGIN")]
    assert begins == ["BEGIN IMMEDIATE", "BEGIN DEFERRED"], seen


def test_second_writer_waits_for_the_first(db):
    """While one write transaction is open, another cannot take the write lock (it would wait)."""
    import sqlite3

    from sqlalchemy import text

    path = db.url.replace("sqlite:///", "")
    with db.write() as s:
        s.execute(text("select 1"))
        other = sqlite3.connect(path, timeout=0.2, isolation_level=None)
        try:
            other.execute("BEGIN IMMEDIATE")
            raise AssertionError("second writer got the lock while the first held it")
        except sqlite3.OperationalError as exc:
            assert "locked" in str(exc)
        finally:
            other.close()


def test_fifty_patients_same_slot_exactly_one_wins(db, make_patient):
    patients = [make_patient() for _ in range(50)]
    start = datetime.combine(TUE, time(10, 0))
    results = run_parallel([
        (lambda u=u, p=p: engine.book(patient_id=p, provider_key="ben_salah", service_code="consultation",
                                      start=start, actor=u))
        for u, p in patients
    ])
    kinds = Counter(type(r).__name__ for r in results)
    assert kinds == {"AppointmentInfo": 1, "SlotTaken": 49}, kinds
    assert engine.find_overlaps() == []


def test_parallel_overlapping_different_starts_and_durations(db, make_patient):
    """10:00 first consultation (30 min) vs consultations at 10:10 / 10:20 vs follow-ups at 10:20 / 10:30 …"""
    requests = [("first_consultation", "10:00"), ("consultation", "10:10"), ("consultation", "10:20"),
                ("follow_up", "10:20"), ("follow_up", "10:30"), ("consultation", "09:50"),
                ("first_consultation", "09:40"), ("consultation", "10:00"), ("follow_up", "10:00"),
                ("consultation", "10:30")] * 3
    patients = [make_patient() for _ in requests]
    results = run_parallel([
        (lambda u=u, p=p, svc=svc, hhmm=hhmm: engine.book(
            patient_id=p, provider_key="ben_salah", service_code=svc,
            start=datetime.combine(TUE, time.fromisoformat(hhmm)), actor=u))
        for (u, p), (svc, hhmm) in zip(patients, requests)
    ])
    ok = [r for r in results if isinstance(r, engine.AppointmentInfo)]
    assert ok, "at least one booking must succeed"
    assert all(isinstance(r, (engine.AppointmentInfo, E.SlotTaken)) for r in results), results
    assert engine.find_overlaps() == []


def test_two_moves_into_the_same_slot(db, make_patient):
    u1, p1 = make_patient()
    u2, p2 = make_patient()
    a1 = engine.book(patient_id=p1, provider_key="ben_salah", service_code="consultation",
                     start=datetime.combine(TUE, time(9, 0)), actor=u1)
    a2 = engine.book(patient_id=p2, provider_key="ben_salah", service_code="consultation",
                     start=datetime.combine(TUE, time(11, 0)), actor=u2)
    target = datetime.combine(TUE, time(15, 0))
    results = run_parallel([
        lambda: engine.reschedule(ref=a1.ref, new_start=target, actor=u1),
        lambda: engine.reschedule(ref=a2.ref, new_start=target, actor=u2),
    ])
    assert sorted(type(r).__name__ for r in results) == ["AppointmentInfo", "SlotTaken"]
    loser = a2 if isinstance(results[0], engine.AppointmentInfo) else a1
    loser_user = u2 if loser is a2 else u1
    kept = engine.upcoming_for_account(loser_user.id)[0]
    assert kept.start == loser.start  # the loser keeps the original appointment
    assert engine.find_overlaps() == []


def test_random_stress_book_move_cancel(db, make_patient):
    """8 threads × 40 random operations on two busy days for two doctors."""
    rng = random.Random(42)
    patients = [make_patient() for _ in range(40)]
    days = [TUE, TUE + timedelta(days=1)]  # Tue, Wed — both GPs work both days
    services = ["consultation", "follow_up", "first_consultation"]

    def random_start():
        d = rng.choice(days)
        minutes = rng.choice(list(range(8 * 60, 12 * 60 + 30, 10)) + list(range(14 * 60, 17 * 60 + 30, 10)))
        return datetime.combine(d, time(minutes // 60, minutes % 60))

    lock = threading.Lock()
    booked: list[tuple] = []

    def job(seed):
        r = random.Random(seed)
        for _ in range(40):
            u, p = r.choice(patients)
            op = r.random()
            try:
                if op < 0.6 or not booked:
                    with lock:
                        start, svc, doc = random_start(), r.choice(services), r.choice(["ben_salah", "trabelsi"])
                    info = engine.book(patient_id=p, provider_key=doc, service_code=svc, start=start, actor=u,
                                       notify=False)
                    with lock:
                        booked.append((info.ref, u))
                elif op < 0.85:
                    with lock:
                        ref, owner = r.choice(booked)
                        start = random_start()
                    engine.reschedule(ref=ref, new_start=start, actor=owner, notify=False)
                else:
                    with lock:
                        ref, owner = r.choice(booked)
                    engine.cancel(ref=ref, actor=owner, notify=False)
            except E.BookingError:
                pass

    run_parallel([lambda s=s: job(s) for s in range(8)])
    assert len(booked) > 20, "stress test should make many bookings"
    assert engine.find_overlaps() == []
