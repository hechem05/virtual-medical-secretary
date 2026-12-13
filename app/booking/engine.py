"""Book, move and cancel appointments — the only code that writes appointments.

Every operation runs in one ``BEGIN IMMEDIATE`` transaction (``Database.write``): the SQLite write lock
is taken first, then every rule is re-checked, then the change is written. Two patients confirming the
same slot at the same moment are therefore serialised: the second one sees the first booking and gets
``SlotTaken``. A partial unique index on (provider, start) is a second guard.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.booking import errors as E
from app.booking.slots import earliest_start, last_day, provider_row
from app.core import clock
from app.core.clinic import Clinic, get_clinic
from app.db.base import Database, get_db
from app.db.models import (
    BOOKED, CANCELLED, CHECKED_IN, COMPLETED, NO_SHOW, OCCUPYING, STAFF_ROLES, UPCOMING,
    Absence, Appointment, Patient, User,
)
from app.services import audit, sms

_REF_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I


@dataclass(frozen=True)
class AppointmentInfo:
    id: int
    ref: str
    provider_key: str
    provider_name: str
    specialty: str
    service_code: str
    start: datetime
    end: datetime
    status: str
    patient_id: int
    patient_name: str
    account_id: int
    channel: str
    reason: str | None


def to_info(a: Appointment) -> AppointmentInfo:
    return AppointmentInfo(
        id=a.id, ref=a.ref, provider_key=a.provider.key, provider_name=a.provider.display_name,
        specialty=a.provider.specialty, service_code=a.service_code, start=a.start, end=a.end, status=a.status,
        patient_id=a.patient_id, patient_name=a.patient.full_name, account_id=a.patient.account_id,
        channel=a.channel, reason=a.reason,
    )


def is_staff(actor: User | None) -> bool:
    return actor is not None and actor.role in STAFF_ROLES


# --------------------------------------------------------------------------- checks
def _check_slot(session: Session, clinic: Clinic, provider_key: str, service_code: str, start: datetime,
                now: datetime, staff: bool) -> tuple[int, datetime]:
    """Validate everything about (provider, service, start) except conflicts. Returns (provider_id, end)."""
    service = clinic.services.get(service_code)
    if service is None:
        raise E.UnknownService(service=service_code)
    provider = clinic.providers.get(provider_key)
    row = provider_row(session, provider_key)
    if provider is None or row is None or not row.is_active:
        raise E.UnknownProvider(provider=provider_key)
    if provider.specialty not in service.specialties:
        raise E.ServiceNotOffered(provider=provider_key, service=service_code)
    if start.second or start.microsecond or (start.hour * 60 + start.minute) % clinic.slot_grid_min:
        raise E.OffGrid(start=start)
    if start < earliest_start(clinic, now, staff):
        raise E.InPast(start=start)
    if start.date() > last_day(clinic, now):
        raise E.BeyondWindow(start=start)
    end = start + timedelta(minutes=service.duration_min)
    blocks = clinic.provider_hours(provider, start.date())
    if not any(datetime.combine(start.date(), a) <= start and end <= datetime.combine(start.date(), b)
               for a, b in blocks):
        holiday = clinic.holiday(start.date())
        raise E.ClinicClosed(start=start, holiday=holiday.names if holiday else None)
    absent = session.execute(
        select(Absence.id).where(Absence.provider_id == row.id, Absence.start < end, Absence.end > start).limit(1)
    ).first()
    if absent:
        raise E.ProviderAbsent(start=start)
    return row.id, end


def _check_conflicts(session: Session, provider_id: int, patient_id: int, start: datetime, end: datetime,
                     exclude_id: int | None = None) -> None:
    q = select(Appointment.id).where(
        Appointment.provider_id == provider_id, Appointment.status != CANCELLED,
        Appointment.start < end, Appointment.end > start,
    )
    if exclude_id:
        q = q.where(Appointment.id != exclude_id)
    if session.execute(q.limit(1)).first():
        raise E.SlotTaken(start=start)
    q = select(Appointment.id).where(
        Appointment.patient_id == patient_id, Appointment.status != CANCELLED,
        Appointment.start < end, Appointment.end > start,
    )
    if exclude_id:
        q = q.where(Appointment.id != exclude_id)
    if session.execute(q.limit(1)).first():
        raise E.PatientBusy(start=start)


def _check_patient_access(session: Session, actor: User | None, patient_id: int) -> Patient:
    patient = session.get(Patient, patient_id)
    if patient is None:
        raise E.NotFound(patient=patient_id)
    if actor is not None and actor.role == "patient" and patient.account_id != actor.id:
        raise E.NotAllowed()
    return patient


def _upcoming_count(session: Session, patient_id: int, now: datetime, exclude_id: int | None = None) -> int:
    q = select(func.count(Appointment.id)).where(
        Appointment.patient_id == patient_id, Appointment.status.in_(UPCOMING), Appointment.start >= now,
    )
    if exclude_id:
        q = q.where(Appointment.id != exclude_id)
    return session.execute(q).scalar_one()


def _new_ref(session: Session) -> str:
    while True:
        ref = "OLV-" + "".join(secrets.choice(_REF_ALPHABET) for _ in range(6))
        if not session.execute(select(Appointment.id).where(Appointment.ref == ref)).first():
            return ref


def _load(session: Session, ref: str) -> Appointment:
    a = session.execute(select(Appointment).where(Appointment.ref == ref.strip().upper())).scalar_one_or_none()
    if a is None:
        raise E.NotFound(ref=ref)
    return a


def _check_can_change(a: Appointment, actor: User | None, clinic: Clinic, now: datetime) -> None:
    if actor is not None and actor.role == "patient" and a.patient.account_id != actor.id:
        raise E.NotFound(ref=a.ref)  # do not reveal that someone else's reference exists
    if a.status not in UPCOMING or a.start < now:
        raise E.NotUpcoming(ref=a.ref, status=a.status)
    if not is_staff(actor):
        if a.status != BOOKED:
            raise E.NotUpcoming(ref=a.ref, status=a.status)
        if a.start - now < timedelta(hours=int(clinic.policies["cancel_deadline_hours"])):
            raise E.TooLateToChange(ref=a.ref)


def _account(session: Session, patient: Patient) -> User:
    return session.get(User, patient.account_id)


# --------------------------------------------------------------------------- operations
def book(*, patient_id: int, provider_key: str, service_code: str, start: datetime, actor: User | None,
         channel: str = "chat", reason: str | None = None, db: Database | None = None,
         notify: bool = True) -> AppointmentInfo:
    db = db or get_db()
    clinic = get_clinic()
    now = clock.now()
    staff = is_staff(actor)
    try:
        with db.write() as s:
            patient = _check_patient_access(s, actor, patient_id)
            provider_id, end = _check_slot(s, clinic, provider_key, service_code, start, now, staff)
            _check_conflicts(s, provider_id, patient_id, start, end)
            # Self-service limit. Staff may override it (e.g. a patient with a series of visits);
            # every override is recorded in the audit log.
            limit = int(clinic.policies["max_future_appointments"])
            over_limit = _upcoming_count(s, patient_id, now) >= limit
            if over_limit and not staff:
                raise E.TooManyAppointments(limit=limit)
            a = Appointment(
                ref=_new_ref(s), provider_id=provider_id, patient_id=patient_id,
                booked_by_id=actor.id if actor else None, service_code=service_code, start=start, end=end,
                status=BOOKED, channel=channel, reason=(reason or None) and reason[:200],
            )
            s.add(a)
            s.flush()
            s.refresh(a)
            audit.log(s, actor, "appointment.book", "appointment", a.ref, provider=provider_key,
                      service=service_code, start=start, patient_id=patient_id, channel=channel,
                      **({"limit_override": True} if over_limit else {}))
            if notify:
                acct = _account(s, patient)
                sms.appointment_sms(s, acct.phone, "confirmation", acct.preferred_lang, ref=a.ref,
                                    doctor=a.provider.display_name, start=start)
            return to_info(a)
    except IntegrityError as exc:  # unique-index guard fired
        raise E.SlotTaken(start=start) from exc


def reschedule(*, ref: str, new_start: datetime, actor: User | None, new_provider_key: str | None = None,
               channel: str = "chat", db: Database | None = None, notify: bool = True) -> AppointmentInfo:
    """Move an appointment. Nothing is reserved beforehand; if the new slot is no longer free, the
    original appointment is left exactly as it was."""
    db = db or get_db()
    clinic = get_clinic()
    now = clock.now()
    staff = is_staff(actor)
    try:
        with db.write() as s:
            a = _load(s, ref)
            _check_can_change(a, actor, clinic, now)
            provider_key = new_provider_key or a.provider.key
            provider_id, end = _check_slot(s, clinic, provider_key, a.service_code, new_start, now, staff)
            _check_conflicts(s, provider_id, a.patient_id, new_start, end, exclude_id=a.id)
            old = (a.provider.key, a.start)
            a.provider_id, a.start, a.end = provider_id, new_start, end
            s.flush()
            s.refresh(a)
            audit.log(s, actor, "appointment.move", "appointment", a.ref, from_provider=old[0], from_start=old[1],
                      to_provider=provider_key, to_start=new_start, channel=channel)
            if notify:
                acct = _account(s, a.patient)
                sms.appointment_sms(s, acct.phone, "moved", acct.preferred_lang, ref=a.ref,
                                    doctor=a.provider.display_name, start=new_start)
            return to_info(a)
    except IntegrityError as exc:
        raise E.SlotTaken(start=new_start) from exc


def cancel(*, ref: str, actor: User | None, reason: str | None = None, channel: str = "chat",
           db: Database | None = None, notify: bool = True) -> AppointmentInfo:
    db = db or get_db()
    clinic = get_clinic()
    now = clock.now()
    with db.write() as s:
        a = _load(s, ref)
        _check_can_change(a, actor, clinic, now)
        a.status = CANCELLED
        a.cancelled_at = now
        a.cancelled_by_id = actor.id if actor else None
        a.cancel_reason = (reason or None) and reason[:200]
        s.flush()
        audit.log(s, actor, "appointment.cancel", "appointment", a.ref, by_clinic=is_staff(actor), channel=channel)
        if notify:
            acct = _account(s, a.patient)
            sms.appointment_sms(s, acct.phone, "cancellation", acct.preferred_lang, ref=a.ref,
                                doctor=a.provider.display_name, start=a.start)
        return to_info(a)


def set_status(*, ref: str, status: str, actor: User, db: Database | None = None) -> AppointmentInfo:
    """Staff only: check-in, completed, no-show."""
    if not is_staff(actor):
        raise E.NotAllowed()
    if status not in (CHECKED_IN, COMPLETED, NO_SHOW, BOOKED):
        raise E.BookingError(f"bad status {status}")
    db = db or get_db()
    with db.write() as s:
        a = _load(s, ref)
        if a.status == CANCELLED:
            raise E.NotUpcoming(ref=ref, status=a.status)
        if actor.role == "doctor" and actor.provider_id != a.provider_id:
            raise E.NotAllowed()
        a.status = status
        if status == CHECKED_IN:
            a.checked_in_at = clock.now()
        s.flush()
        audit.log(s, actor, f"appointment.{status}", "appointment", a.ref)
        return to_info(a)


# --------------------------------------------------------------------------- queries
def upcoming_for_account(account_id: int, db: Database | None = None) -> list[AppointmentInfo]:
    """Upcoming appointments of an account and its family members, soonest first."""
    db = db or get_db()
    now = clock.now()
    with db.session() as s:
        rows = s.execute(
            select(Appointment).join(Patient).where(
                Patient.account_id == account_id, Appointment.status.in_(UPCOMING), Appointment.end > now,
            ).order_by(Appointment.start)
        ).scalars().all()
        return [to_info(a) for a in rows]


def history_for_account(account_id: int, db: Database | None = None) -> list[AppointmentInfo]:
    db = db or get_db()
    with db.session() as s:
        rows = s.execute(
            select(Appointment).join(Patient).where(Patient.account_id == account_id)
            .order_by(Appointment.start.desc())
        ).scalars().all()
        return [to_info(a) for a in rows]


def find_overlaps(db: Database | None = None) -> list[tuple[str, str]]:
    """Full scan for overlapping occupying appointments (used by tests and the evaluation).
    Returns pairs of conflicting references — must always be empty."""
    db = db or get_db()
    with db.session() as s:
        rows = s.execute(
            select(Appointment.ref, Appointment.provider_id, Appointment.patient_id, Appointment.start, Appointment.end)
            .where(Appointment.status.in_(OCCUPYING)).order_by(Appointment.start)
        ).all()
    bad: list[tuple[str, str]] = []
    for key_index in (1, 2):  # by provider, then by patient
        groups: dict[int, list] = {}
        for r in rows:
            groups.setdefault(r[key_index], []).append(r)
        for items in groups.values():
            items.sort(key=lambda r: r[3])
            latest = None  # the appointment with the latest end so far
            for cur in items:
                if latest is not None and cur[3] < latest[4]:
                    bad.append((latest[0], cur[0]))
                if latest is None or cur[4] > latest[4]:
                    latest = cur
    return bad
