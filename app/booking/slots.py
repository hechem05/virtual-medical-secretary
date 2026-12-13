"""Free-slot computation. A slot is offered only if the whole appointment fits inside one working
block of the provider, on the slot grid, after the minimum lead time, inside the booking window, and
overlaps no occupying appointment, no absence, and no appointment of the same patient."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.clinic import Clinic, Provider, Service
from app.db.models import CANCELLED, Absence, Appointment
from app.db.models import Provider as ProviderRow

MORNING_END = time(13, 0)


@dataclass(frozen=True)
class Slot:
    provider_key: str
    start: datetime
    end: datetime


def earliest_start(clinic: Clinic, now: datetime, staff: bool = False) -> datetime:
    lead = 0 if staff else int(clinic.policies["min_lead_minutes"])
    return now + timedelta(minutes=lead)


def last_day(clinic: Clinic, now: datetime) -> date:
    return now.date() + timedelta(days=int(clinic.policies["booking_window_days"]))


def _busy_intervals(session: Session, provider_id: int, day: date) -> list[tuple[datetime, datetime]]:
    day_start = datetime.combine(day, time.min)
    day_end = day_start + timedelta(days=1)
    appts = session.execute(
        select(Appointment.start, Appointment.end).where(
            Appointment.provider_id == provider_id,
            Appointment.status != CANCELLED,
            Appointment.start < day_end,
            Appointment.end > day_start,
        )
    ).all()
    absences = session.execute(
        select(Absence.start, Absence.end).where(
            Absence.provider_id == provider_id, Absence.start < day_end, Absence.end > day_start
        )
    ).all()
    return [(a, b) for a, b in appts] + [(a, b) for a, b in absences]


def _patient_busy(session: Session, patient_id: int | None, day: date) -> list[tuple[datetime, datetime]]:
    if patient_id is None:
        return []
    day_start = datetime.combine(day, time.min)
    day_end = day_start + timedelta(days=1)
    return [
        (a, b)
        for a, b in session.execute(
            select(Appointment.start, Appointment.end).where(
                Appointment.patient_id == patient_id,
                Appointment.status != CANCELLED,
                Appointment.start < day_end,
                Appointment.end > day_start,
            )
        ).all()
    ]


def _overlaps(start: datetime, end: datetime, busy: list[tuple[datetime, datetime]]) -> bool:
    return any(a < end and start < b for a, b in busy)


def provider_row(session: Session, key: str) -> ProviderRow | None:
    return session.execute(select(ProviderRow).where(ProviderRow.key == key)).scalar_one_or_none()


def free_slots_for_day(session: Session, clinic: Clinic, provider: Provider, service: Service, day: date,
                       *, patient_id: int | None = None, now: datetime | None = None,
                       staff: bool = False) -> list[Slot]:
    now = now or clock.now()
    if day > last_day(clinic, now) or day < now.date():
        return []
    row = provider_row(session, provider.key)
    if row is None or not row.is_active:
        return []
    grid = clinic.slot_grid_min
    dur = timedelta(minutes=service.duration_min)
    earliest = earliest_start(clinic, now, staff)
    busy = _busy_intervals(session, row.id, day)
    mine = _patient_busy(session, patient_id, day)
    out: list[Slot] = []
    for a, b in clinic.provider_hours(provider, day):
        t = datetime.combine(day, a)
        block_end = datetime.combine(day, b)
        if t.minute % grid:  # align block start to the grid
            t += timedelta(minutes=grid - t.minute % grid)
        while t + dur <= block_end:
            end = t + dur
            if t >= earliest and not _overlaps(t, end, busy) and not _overlaps(t, end, mine):
                out.append(Slot(provider.key, t, end))
            t += timedelta(minutes=grid)
    return out


def search(session: Session, clinic: Clinic, service_code: str, *, provider_keys: list[str] | None = None,
           from_day: date | None = None, to_day: date | None = None, part_of_day: str | None = None,
           not_before: time | None = None, not_after: time | None = None, patient_id: int | None = None,
           limit: int = 3, min_gap_minutes: int = 30, now: datetime | None = None,
           staff: bool = False) -> list[Slot]:
    """Earliest matching slots, spread out (at least ``min_gap_minutes`` apart for the same provider)
    so the patient gets real choices rather than 10:00 / 10:10 / 10:20."""
    now = now or clock.now()
    service = clinic.services[service_code]
    candidates = [p for p in clinic.providers_for(service_code) if not provider_keys or p.key in provider_keys]
    day = max(from_day or now.date(), now.date())
    end_day = min(to_day or last_day(clinic, now), last_day(clinic, now))
    picked: list[Slot] = []
    while day <= end_day and len(picked) < limit:
        day_slots: list[Slot] = []
        for p in candidates:
            day_slots += free_slots_for_day(session, clinic, p, service, day, patient_id=patient_id, now=now,
                                            staff=staff)
        day_slots.sort(key=lambda s: (s.start, s.provider_key))
        for s in day_slots:
            t = s.start.time()
            if part_of_day == "morning" and t >= MORNING_END:
                continue
            if part_of_day == "afternoon" and t < MORNING_END:
                continue
            if not_before and t < not_before:
                continue
            if not_after and t > not_after:
                continue
            if any(abs((s.start - q.start).total_seconds()) < min_gap_minutes * 60 for q in picked):
                continue
            picked.append(s)
            if len(picked) >= limit:
                break
        day += timedelta(days=1)
    return picked
