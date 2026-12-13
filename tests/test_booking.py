"""Booking rules. Clock frozen at Monday 11 Jan 2027 08:00; minimum lead time 60 min."""
from __future__ import annotations

from datetime import date, datetime, time

import pytest
from sqlalchemy import select

from app.booking import engine
from app.booking import errors as E
from app.booking.slots import free_slots_for_day, search
from app.core import clock
from app.core.clinic import get_clinic
from app.core.security import format_phone, normalize_phone
from app.db.models import Absence, AuditLog, SmsOutbox
from app.db.seed import add_dependant, provider_id

MON = date(2027, 1, 11)
TUE = date(2027, 1, 12)
SUN = date(2027, 1, 17)


def at(d: date, hhmm: str) -> datetime:
    return datetime.combine(d, time.fromisoformat(hhmm))


# --------------------------------------------------------------------------- slots
def test_slots_respect_lead_time_grid_and_lunch(db):
    c = get_clinic()
    with db.session() as s:
        slots = free_slots_for_day(s, c, c.providers["ben_salah"], c.services["consultation"], MON)
    starts = [x.start for x in slots]
    assert starts[0] == at(MON, "09:00")  # now 08:00 + 60 min lead
    assert at(MON, "12:40") in starts and at(MON, "12:50") not in starts  # 12:50+20 would cross lunch
    assert at(MON, "13:00") not in starts and at(MON, "14:00") in starts
    assert starts[-1] == at(MON, "17:40")
    assert all(x.start.minute % 10 == 0 for x in slots)


def test_no_slots_sunday_holiday_or_day_off(db):
    c = get_clinic()
    with db.session() as s:
        assert free_slots_for_day(s, c, c.providers["ben_salah"], c.services["consultation"], SUN) == []
        assert free_slots_for_day(s, c, c.providers["jaziri"], c.services["consultation"], MON) == []  # Tue/Thu only
        with clock.frozen(datetime(2027, 3, 1, 8, 0)):
            # Sat 20 March 2027, Independence Day — Trabelsi normally works Saturdays
            assert free_slots_for_day(s, c, c.providers["trabelsi"], c.services["consultation"],
                                      date(2027, 3, 20)) == []
            assert free_slots_for_day(s, c, c.providers["trabelsi"], c.services["consultation"],
                                      date(2027, 3, 13)) != []


def test_nurse_blood_samples_only_08_to_10(db):
    c = get_clinic()
    with db.session() as s:
        slots = free_slots_for_day(s, c, c.providers["nurse"], c.services["blood_sample"], TUE)
    assert slots[0].start == at(TUE, "08:00") and slots[-1].start == at(TUE, "09:50")


def test_search_spreads_proposals_and_filters_part_of_day(db):
    c = get_clinic()
    with db.session() as s:
        res = search(s, c, "consultation", provider_keys=["ben_salah"], from_day=TUE, part_of_day="afternoon")
    assert len(res) == 3
    assert all(r.start.time() >= time(13, 0) for r in res)
    gaps = [(b.start - a.start).total_seconds() / 60 for a, b in zip(res, res[1:])]
    assert all(g >= 30 for g in gaps)


def test_search_skips_patients_own_busy_time(db, make_patient):
    user, pid = make_patient()
    engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation", start=at(TUE, "09:00"),
                actor=user)
    c = get_clinic()
    with db.session() as s:
        res = search(s, c, "consultation", provider_keys=["trabelsi"], from_day=TUE, patient_id=pid, limit=1)
    assert res[0].start != at(TUE, "09:00")


# --------------------------------------------------------------------------- booking
def test_book_success_writes_ref_audit_and_sms(db, make_patient):
    user, pid = make_patient()
    a = engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation",
                    start=at(TUE, "10:20"), actor=user, reason="back pain")
    assert a.ref.startswith("OLV-") and len(a.ref) == 10
    assert a.end == at(TUE, "10:40") and a.status == "booked"
    with db.session() as s:
        assert s.execute(select(AuditLog).where(AuditLog.action == "appointment.book")).scalar_one()
        sms = s.execute(select(SmsOutbox)).scalar_one()
        assert a.ref in sms.text and sms.phone == user.phone


def test_same_slot_twice_is_rejected(db, make_patient):
    u1, p1 = make_patient()
    u2, p2 = make_patient()
    engine.book(patient_id=p1, provider_key="ben_salah", service_code="consultation", start=at(TUE, "10:00"), actor=u1)
    with pytest.raises(E.SlotTaken):
        engine.book(patient_id=p2, provider_key="ben_salah", service_code="consultation", start=at(TUE, "10:00"),
                    actor=u2)


@pytest.mark.parametrize("start,ok", [("09:50", False), ("10:00", False), ("10:10", False), ("10:20", False),
                                      ("09:40", True),   # 09:40–10:00 ends exactly when the other starts
                                      ("10:30", True)])  # starts exactly when the other ends
def test_overlap_with_different_start_and_duration(db, make_patient, start, ok):
    """A 30-min first consultation 10:00–10:30 blocks any 20-min consultation starting 09:50..10:20."""
    u1, p1 = make_patient()
    u2, p2 = make_patient()
    engine.book(patient_id=p1, provider_key="ben_salah", service_code="first_consultation",
                start=at(TUE, "10:00"), actor=u1)
    call = lambda: engine.book(patient_id=p2, provider_key="ben_salah", service_code="consultation",  # noqa: E731
                               start=at(TUE, start), actor=u2)
    if ok:
        call()
    else:
        with pytest.raises(E.SlotTaken):
            call()
    assert engine.find_overlaps() == []


def test_patient_cannot_be_in_two_places(db, make_patient):
    user, pid = make_patient()
    engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation", start=at(TUE, "10:00"),
                actor=user)
    with pytest.raises(E.PatientBusy):
        engine.book(patient_id=pid, provider_key="trabelsi", service_code="consultation", start=at(TUE, "10:10"),
                    actor=user)


@pytest.mark.parametrize("provider,service,when,err", [
    ("ben_salah", "consultation", "2027-01-12 10:05", E.OffGrid),
    ("ben_salah", "consultation", "2027-01-12 10:00:30", E.OffGrid),   # seconds are not silently dropped
    ("ben_salah", "consultation", "2027-01-11 08:30", E.InPast),        # before now + 60 min
    ("ben_salah", "consultation", "2027-01-10 10:00", E.InPast),
    ("ben_salah", "consultation", "2027-03-15 10:00", E.BeyondWindow),  # > 60 days
    ("ben_salah", "consultation", "2027-01-12 13:00", E.ClinicClosed),  # lunch
    ("ben_salah", "consultation", "2027-01-12 12:50", E.ClinicClosed),  # would end 13:10
    ("ben_salah", "consultation", "2027-01-17 10:00", E.ClinicClosed),  # Sunday
    ("ben_salah", "consultation", "2027-01-12 18:00", E.ClinicClosed),
    ("jaziri", "consultation", "2027-01-11 10:00", E.ClinicClosed),     # does not work Mondays
    ("ben_salah", "ecg", "2027-01-12 10:00", E.ServiceNotOffered),
    ("haddad", "skin_check", "2027-01-12 10:00", E.ServiceNotOffered),
    ("nobody", "consultation", "2027-01-12 10:00", E.UnknownProvider),
    ("ben_salah", "massage", "2027-01-12 10:00", E.UnknownService),
    ("nurse", "blood_sample", "2027-01-12 10:00", E.ClinicClosed),      # nurse room 08:00–10:00
])
def test_invalid_requests(db, make_patient, provider, service, when, err):
    user, pid = make_patient()
    with pytest.raises(err):
        engine.book(patient_id=pid, provider_key=provider, service_code=service,
                    start=datetime.fromisoformat(when), actor=user)


def test_holiday_is_closed(db, make_patient, receptionist):
    """Sat 20 March 2027 (Independence Day): Trabelsi normally works Saturdays."""
    user, pid = make_patient()
    with clock.frozen(datetime(2027, 3, 1, 8, 0)):
        with pytest.raises(E.ClinicClosed) as exc:
            engine.book(patient_id=pid, provider_key="trabelsi", service_code="consultation",
                        start=datetime(2027, 3, 20, 9, 0), actor=receptionist)
        assert exc.value.info["holiday"]["fr"] == "Fête de l'Indépendance"
        # the Saturday before is a normal working day
        engine.book(patient_id=pid, provider_key="trabelsi", service_code="consultation",
                    start=datetime(2027, 3, 13, 9, 0), actor=receptionist)


def test_staff_can_book_inside_lead_time(db, make_patient, receptionist):
    _, pid = make_patient()
    a = engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation",
                    start=at(MON, "08:20"), actor=receptionist, channel="staff")
    assert a.channel == "staff"


def test_absence_blocks_slots(db, make_patient):
    user, pid = make_patient()
    with db.session() as s:
        s.add(Absence(provider_id=provider_id(db, "ben_salah"), start=at(TUE, "08:00"), end=at(TUE, "18:00"),
                      reason="training"))
    with pytest.raises(E.ProviderAbsent):
        engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation",
                    start=at(TUE, "10:00"), actor=user)
    c = get_clinic()
    with db.session() as s:
        assert free_slots_for_day(s, c, c.providers["ben_salah"], c.services["consultation"], TUE) == []


def test_max_three_future_appointments_per_patient(db, make_patient):
    user, pid = make_patient()
    for hhmm in ("09:00", "10:00", "11:00"):
        engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation", start=at(TUE, hhmm),
                    actor=user)
    with pytest.raises(E.TooManyAppointments):
        engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation", start=at(TUE, "12:00"),
                    actor=user)


def test_staff_override_of_the_limit_is_audited(db, make_patient, receptionist):
    user, pid = make_patient()
    for hhmm in ("09:00", "10:00", "11:00"):
        engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation", start=at(TUE, hhmm),
                    actor=user)
    a = engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation", start=at(TUE, "12:00"),
                    actor=receptionist, channel="staff")
    with db.session() as s:
        row = s.execute(select(AuditLog).where(AuditLog.entity_id == a.ref)).scalar_one()
    assert '"limit_override": true' in row.details and row.actor_role == "receptionist"


def test_parent_books_for_child_but_not_for_strangers(db, make_patient):
    parent, _ = make_patient()
    child = add_dependant(db, parent.id, first_name="Yassine", last_name="Patient", sex="M",
                          date_of_birth=date(2020, 5, 1))
    a = engine.book(patient_id=child, provider_key="haddad", service_code="child_checkup",
                    start=at(TUE, "10:00"), actor=parent)
    assert a.patient_name == "Yassine Patient"
    assert [x.ref for x in engine.upcoming_for_account(parent.id)] == [a.ref]
    stranger, _ = make_patient()
    with pytest.raises(E.NotAllowed):
        engine.book(patient_id=child, provider_key="haddad", service_code="child_checkup",
                    start=at(TUE, "11:00"), actor=stranger)


# --------------------------------------------------------------------------- move / cancel
def test_reschedule_success_and_overlap_with_itself_allowed(db, make_patient):
    user, pid = make_patient()
    a = engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation", start=at(TUE, "10:00"),
                    actor=user)
    moved = engine.reschedule(ref=a.ref, new_start=at(TUE, "10:10"), actor=user)  # overlaps only itself
    assert moved.start == at(TUE, "10:10") and moved.ref == a.ref
    moved = engine.reschedule(ref=a.ref.lower(), new_start=at(TUE, "15:00"), new_provider_key="trabelsi",
                              actor=user)
    assert moved.provider_key == "trabelsi"


def test_failed_reschedule_keeps_original(db, make_patient):
    u1, p1 = make_patient()
    u2, p2 = make_patient()
    mine = engine.book(patient_id=p1, provider_key="ben_salah", service_code="consultation",
                       start=at(TUE, "10:00"), actor=u1)
    engine.book(patient_id=p2, provider_key="ben_salah", service_code="consultation", start=at(TUE, "11:00"),
                actor=u2)
    with pytest.raises(E.SlotTaken):
        engine.reschedule(ref=mine.ref, new_start=at(TUE, "11:10"), actor=u1)
    still = engine.upcoming_for_account(u1.id)[0]
    assert (still.start, still.provider_key, still.status) == (at(TUE, "10:00"), "ben_salah", "booked")


def test_cancel_frees_the_slot(db, make_patient):
    u1, p1 = make_patient()
    u2, p2 = make_patient()
    a = engine.book(patient_id=p1, provider_key="ben_salah", service_code="consultation", start=at(TUE, "10:00"),
                    actor=u1)
    assert engine.cancel(ref=a.ref, actor=u1).status == "cancelled"
    with pytest.raises(E.NotUpcoming):
        engine.cancel(ref=a.ref, actor=u1)
    engine.book(patient_id=p2, provider_key="ben_salah", service_code="consultation", start=at(TUE, "10:00"),
                actor=u2)


def test_patient_cannot_change_within_two_hours_but_staff_can(db, make_patient, receptionist):
    user, pid = make_patient()
    a = engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation", start=at(MON, "09:30"),
                    actor=user)
    with pytest.raises(E.TooLateToChange):
        engine.cancel(ref=a.ref, actor=user)
    with pytest.raises(E.TooLateToChange):
        engine.reschedule(ref=a.ref, new_start=at(TUE, "10:00"), actor=user)
    assert engine.cancel(ref=a.ref, actor=receptionist, reason="patient called").status == "cancelled"


def test_other_patients_reference_looks_not_found(db, make_patient):
    u1, p1 = make_patient()
    u2, _ = make_patient()
    a = engine.book(patient_id=p1, provider_key="ben_salah", service_code="consultation", start=at(TUE, "10:00"),
                    actor=u1)
    with pytest.raises(E.NotFound):
        engine.cancel(ref=a.ref, actor=u2)
    with pytest.raises(E.NotFound):
        engine.reschedule(ref=a.ref, new_start=at(TUE, "11:00"), actor=u2)
    with pytest.raises(E.NotFound):
        engine.cancel(ref="OLV-ZZZZZZ", actor=u1)


def test_staff_status_changes(db, make_patient, receptionist):
    user, pid = make_patient()
    a = engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation", start=at(TUE, "10:00"),
                    actor=user)
    assert engine.set_status(ref=a.ref, status="checked_in", actor=receptionist).status == "checked_in"
    with pytest.raises(E.NotAllowed):
        engine.set_status(ref=a.ref, status="completed", actor=user)


# --------------------------------------------------------------------------- overlap scanner
def test_overlap_scanner_catches_a_forced_overlap(db, make_patient):
    """Proves the checker used by the stress tests really detects overlaps: insert one directly,
    bypassing the engine."""
    from app.db.models import Appointment

    u1, p1 = make_patient()
    u2, p2 = make_patient()
    a = engine.book(patient_id=p1, provider_key="ben_salah", service_code="first_consultation",
                    start=at(TUE, "10:00"), actor=u1)
    with db.session() as s:
        s.add(Appointment(ref="OLV-FORCED", provider_id=provider_id(db, "ben_salah"), patient_id=p2,
                          service_code="consultation", start=at(TUE, "10:20"), end=at(TUE, "10:40")))
    assert engine.find_overlaps() == [(a.ref, "OLV-FORCED")]


# --------------------------------------------------------------------------- phones
@pytest.mark.parametrize("raw,expected", [
    ("+216 22 345 678", "22345678"), ("0021622345678", "22345678"), ("22-345-678", "22345678"),
    ("22345678", "22345678"), ("216 98 765 432", "98765432"), ("12345678", None), ("2234567", None), ("", None),
    ("abc", None),
])
def test_phone_normalisation(raw, expected):
    assert normalize_phone(raw) == expected


def test_phone_format():
    assert format_phone("22345678") == "+216 22 345 678"
