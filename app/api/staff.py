"""Staff side: reception desk, doctors and admin.

Receptionist: dashboard, calendar, book/move/cancel for any patient, check-in, patients, inbox, chats, SMS.
Doctor:       own agenda, own appointments' status, tickets assigned to them, own absences.
Admin:        everything above + staff accounts, clinic settings, analytics, audit log, demo reset."""
from __future__ import annotations

import json
import secrets
import tempfile
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

import yaml
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select

from app.api.auth import user_out
from app.api.deps import admin_only, booking_http, desk_only, staff_only
from app.api.patient import appt_out, ticket_out
from app.booking import engine
from app.booking.errors import BookingError
from app.core import clock
from app.core.clinic import get_clinic, load_clinic
from app.core.config import get_settings
from app.core.security import format_phone, hash_password, normalize_phone, password_problem
from app.db.base import get_db
from app.db.models import (OCCUPYING, Absence, Appointment, AuditLog, ChatMessage, Conversation, Patient, Provider,
                           SmsOutbox, Ticket, User)
from app.db.seed import sync_providers
from app.services import audit, tickets

router = APIRouter(prefix="/staff", tags=["staff"])


# ====================================================================== helpers
def _own_provider_key(user: User) -> str | None:
    if user.role != "doctor" or not user.provider_id:
        return None
    with get_db().session() as s:
        return s.execute(select(Provider.key).where(Provider.id == user.provider_id)).scalar_one()


def _day_appointments(day: date, provider_key: str | None = None) -> list[dict]:
    start, end = datetime.combine(day, datetime.min.time()), datetime.combine(day + timedelta(days=1),
                                                                              datetime.min.time())
    with get_db().session() as s:
        q = select(Appointment).where(Appointment.start >= start, Appointment.start < end).order_by(Appointment.start)
        if provider_key:
            q = q.join(Provider, Provider.id == Appointment.provider_id).where(Provider.key == provider_key)
        rows = list(s.execute(q).scalars())
        out = []
        for a in rows:
            d = appt_out(engine.to_info(a))
            acc = a.patient.account
            d.update(phone=format_phone(acc.phone) if acc.phone else None, account_id=acc.id,
                     checked_in_at=a.checked_in_at.isoformat() if a.checked_in_at else None,
                     insurance=acc.insurance)
            out.append(d)
        return out


def _with_patient(t: Ticket) -> dict:
    d = ticket_out(t, staff=True)
    d["patient_name"] = f"{t.user.first_name} {t.user.last_name}" if t.user else "(visitor — no account)"
    d["phone"] = format_phone(t.user.phone) if t.user and t.user.phone else None
    return d


# ====================================================================== dashboard
@router.get("/dashboard")
def dashboard(user: User = Depends(staff_only)):
    now = clock.now()
    today = now.date()
    own = _own_provider_key(user)
    appts = _day_appointments(today, own)
    live = [a for a in appts if a["status"] != "cancelled"]
    with get_db().session() as s:
        tq = select(Ticket).where(Ticket.status != "closed")
        if user.role == "doctor":
            tq = tq.where(or_(Ticket.assigned_to_id == user.id, Ticket.kind == "emergency"))
        open_t = list(s.execute(tq).scalars())
        emergencies = [_with_patient(t) for t in tickets.open_emergencies(s)]
        week_end = datetime.combine(today + timedelta(days=7), datetime.min.time())
        upcoming_week = s.execute(select(func.count()).select_from(Appointment).where(
            Appointment.start >= now, Appointment.start < week_end, Appointment.status == "booked")).scalar_one()
        chats_today = s.execute(select(func.count()).select_from(Conversation).where(
            Conversation.started_at >= datetime.combine(today, datetime.min.time()))).scalar_one()
        sms_today = s.execute(select(func.count()).select_from(SmsOutbox).where(
            SmsOutbox.created_at >= datetime.combine(today, datetime.min.time()))).scalar_one()
    nxt = [a for a in live if a["status"] == "booked" and datetime.fromisoformat(a["start"]) >= now - timedelta(minutes=15)]
    return {
        "now": now.isoformat(), "provider_key": own,
        "today": {"total": len(live), "booked": sum(a["status"] == "booked" for a in live),
                  "checked_in": sum(a["status"] == "checked_in" for a in live),
                  "completed": sum(a["status"] == "completed" for a in live),
                  "no_show": sum(a["status"] == "no_show" for a in live),
                  "cancelled": sum(a["status"] == "cancelled" for a in appts)},
        "next": nxt[:8],
        "tickets": {"open": len(open_t), "by_kind": dict(Counter(t.kind for t in open_t)),
                    "overdue": sum(tickets.is_overdue(t) for t in open_t),
                    "unassigned_medical": sum(t.kind == "medical" and t.assigned_to_id is None for t in open_t)},
        "emergencies": emergencies,
        "week_booked": upcoming_week, "chats_today": chats_today, "sms_today": sms_today,
    }


# ====================================================================== calendar & appointments
@router.get("/appointments")
def appointments(day: date | None = None, provider: str | None = None, user: User = Depends(staff_only)):
    own = _own_provider_key(user)
    return _day_appointments(day or clock.now().date(), own or provider)


@router.get("/calendar")
def calendar(day: date | None = None, user: User = Depends(staff_only)):
    """Day view: one column per working provider with their opening blocks and appointments."""
    day = day or clock.now().date()
    c = get_clinic()
    own = _own_provider_key(user)
    appts = _day_appointments(day, own)
    with get_db().session() as s:
        absences = list(s.execute(select(Absence, Provider.key).join(Provider).where(
            Absence.start < datetime.combine(day + timedelta(days=1), datetime.min.time()),
            Absence.end > datetime.combine(day, datetime.min.time()))).all())
    cols = []
    for p in c.providers.values():
        if own and p.key != own:
            continue
        cols.append({"provider_key": p.key, "name": p.display_name, "specialty": p.specialty,
                     "hours": [[a.strftime("%H:%M"), b.strftime("%H:%M")] for a, b in c.provider_hours(p, day)],
                     "absences": [{"start": ab.start.isoformat(), "end": ab.end.isoformat(), "reason": ab.reason}
                                  for ab, key in absences if key == p.key],
                     "appointments": [a for a in appts if a["provider_key"] == p.key]})
    hol = c.holiday(day)
    return {"day": day.isoformat(), "holiday": hol.names if hol else None, "columns": cols}


class StaffBookIn(BaseModel):
    patient_id: int
    provider_key: str
    service_code: str
    start: datetime
    reason: str | None = Field(default=None, max_length=200)


class MoveIn(BaseModel):
    start: datetime
    provider_key: str | None = None


class CancelIn(BaseModel):
    reason: str | None = Field(default=None, max_length=200)


class StatusIn(BaseModel):
    status: Literal["checked_in", "completed", "no_show", "booked"]


@router.post("/appointments")
def staff_book(body: StaffBookIn, user: User = Depends(desk_only)):
    try:
        return appt_out(engine.book(patient_id=body.patient_id, provider_key=body.provider_key,
                                    service_code=body.service_code, start=body.start, actor=user, channel="staff",
                                    reason=body.reason))
    except BookingError as exc:
        raise booking_http(exc) from exc


@router.post("/appointments/{ref}/move")
def staff_move(ref: str, body: MoveIn, user: User = Depends(desk_only)):
    try:
        return appt_out(engine.reschedule(ref=ref.upper(), new_start=body.start, new_provider_key=body.provider_key,
                                          actor=user, channel="staff"))
    except BookingError as exc:
        raise booking_http(exc) from exc


@router.post("/appointments/{ref}/cancel")
def staff_cancel(ref: str, body: CancelIn, user: User = Depends(desk_only)):
    try:
        return appt_out(engine.cancel(ref=ref.upper(), actor=user, channel="staff", reason=body.reason or "staff"))
    except BookingError as exc:
        raise booking_http(exc) from exc


@router.post("/appointments/{ref}/status")
def staff_status(ref: str, body: StatusIn, user: User = Depends(staff_only)):
    try:
        return appt_out(engine.set_status(ref=ref.upper(), status=body.status, actor=user))
    except BookingError as exc:
        raise booking_http(exc) from exc


# ====================================================================== patients
class WalkInIn(BaseModel):
    phone: str
    first_name: str = Field(min_length=1, max_length=60)
    last_name: str = Field(min_length=1, max_length=60)
    sex: Literal["F", "M"] | None = None
    date_of_birth: date | None = None
    insurance: Literal["cnam", "mutuelle", "none"] | None = None
    cnam_number: str | None = None
    preferred_lang: Literal["en", "fr", "ar", "arabizi"] = "fr"


class DependantIn(BaseModel):
    first_name: str = Field(min_length=1, max_length=60)
    last_name: str = Field(min_length=1, max_length=60)
    sex: Literal["F", "M"] | None = None
    date_of_birth: date | None = None
    relation: Literal["child", "other"] = "child"


@router.get("/patients")
def patients(q: str = "", limit: int = 30, user: User = Depends(staff_only)):
    q = q.strip()
    with get_db().session() as s:
        stmt = select(Patient).join(User, User.id == Patient.account_id)
        if q:
            phone = normalize_phone(q)
            like = f"%{q.lower()}%"
            conds = [func.lower(Patient.first_name).like(like), func.lower(Patient.last_name).like(like),
                     func.lower(Patient.first_name + " " + Patient.last_name).like(like), User.cnam_number == q]
            if phone:
                conds.append(User.phone == phone)
            elif q.isdigit():
                conds.append(User.phone.like(f"%{q}%"))
            stmt = stmt.where(or_(*conds))
        rows = s.execute(stmt.order_by(Patient.last_name, Patient.first_name).limit(min(limit, 100))).scalars()
        return [{"patient_id": p.id, "account_id": p.account_id, "first_name": p.first_name, "last_name": p.last_name,
                 "relation": p.relation, "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None,
                 "sex": p.sex, "phone": format_phone(p.account.phone), "account_holder":
                 f"{p.account.first_name} {p.account.last_name}", "insurance": p.account.insurance} for p in rows]


@router.get("/patients/{account_id}")
def patient_file(account_id: int, user: User = Depends(staff_only)):
    with get_db().session() as s:
        u = s.get(User, account_id)
        if u is None or u.role != "patient":
            raise HTTPException(404, "Patient not found")
        people = [{"id": p.id, "first_name": p.first_name, "last_name": p.last_name, "relation": p.relation,
                   "sex": p.sex, "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None}
                  for p in u.patients]
        tks = [ticket_out(t, staff=True) for t in s.execute(select(Ticket).where(Ticket.user_id == u.id)
                                                             .order_by(Ticket.id.desc())).scalars()]
        convs = [{"id": c.id, "started_at": c.started_at.isoformat(), "lang": c.lang}
                 for c in s.execute(select(Conversation).where(Conversation.user_id == u.id)
                                    .order_by(Conversation.id.desc()).limit(20)).scalars()]
        info = user_out(u)
    audit.log_now(user, "patient.view", "user", account_id)
    return {"account": info, "people": people,
            "upcoming": [appt_out(a) for a in engine.upcoming_for_account(account_id)],
            "history": [appt_out(a) for a in engine.history_for_account(account_id)],
            "tickets": tks, "conversations": convs}


@router.post("/patients")
def walk_in(body: WalkInIn, user: User = Depends(desk_only)):
    """Reception registers a patient at the desk. The account gets a random password; the patient can set
    their own later with 'forgot password' (SMS code)."""
    phone = normalize_phone(body.phone)
    if not phone:
        raise HTTPException(422, {"code": "bad_phone", "message": "Enter a Tunisian mobile number (8 digits)"})
    with get_db().write() as s:
        if s.execute(select(User.id).where(User.phone == phone)).first():
            raise HTTPException(409, {"code": "phone_taken", "message": "This number already has an account"})
        u = User(role="patient", phone=phone, password_hash=hash_password(secrets.token_urlsafe(16)),
                 first_name=body.first_name.strip(), last_name=body.last_name.strip(), sex=body.sex,
                 date_of_birth=body.date_of_birth, insurance=body.insurance, cnam_number=body.cnam_number,
                 preferred_lang=body.preferred_lang, phone_verified=True, consent_at=clock.now())
        s.add(u)
        s.flush()
        p = Patient(account_id=u.id, relation="self", first_name=u.first_name, last_name=u.last_name, sex=u.sex,
                    date_of_birth=u.date_of_birth)
        s.add(p)
        s.flush()
        audit.log(s, user, "patient.register_at_desk", "user", u.id)
        return {"account_id": u.id, "patient_id": p.id}


@router.post("/patients/{account_id}/family")
def staff_add_family(account_id: int, body: DependantIn, user: User = Depends(desk_only)):
    with get_db().write() as s:
        u = s.get(User, account_id)
        if u is None or u.role != "patient":
            raise HTTPException(404, "Patient not found")
        p = Patient(account_id=u.id, relation=body.relation, first_name=body.first_name.strip(),
                    last_name=body.last_name.strip(), sex=body.sex, date_of_birth=body.date_of_birth)
        s.add(p)
        s.flush()
        audit.log(s, user, "patient.add_family", "patient", p.id)
        return {"patient_id": p.id}


# ====================================================================== tickets (inbox)
class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    internal: bool = False
    close: bool = False


class AssignIn(BaseModel):
    doctor_user_id: int


@router.get("/tickets")
def ticket_list(status: str | None = None, kind: str | None = None, mine: bool = False,
                user: User = Depends(staff_only)):
    with get_db().session() as s:
        q = select(Ticket)
        if status == "active":
            q = q.where(Ticket.status != "closed")
        elif status:
            q = q.where(Ticket.status == status)
        if kind:
            q = q.where(Ticket.kind == kind)
        if user.role == "doctor":  # doctors: their own tickets + all emergencies
            q = q.where(or_(Ticket.assigned_to_id == user.id, Ticket.kind == "emergency"))
        elif mine:
            q = q.where(Ticket.assigned_to_id == user.id)
        rows = list(s.execute(q.order_by(Ticket.id.desc()).limit(300)).scalars())
        order = {"urgent": 0, "high": 1, "normal": 2}
        rows.sort(key=lambda t: (t.status == "closed", t.status == "answered", order.get(t.priority, 3),
                                 -t.id))
        out = []
        for t in rows:
            d = ticket_out(t, staff=True)
            if t.user:
                d["patient_name"] = f"{t.user.first_name} {t.user.last_name}"
                d["phone"] = format_phone(t.user.phone) if t.user.phone else None
            out.append(d)
        return out


def _ticket(s, ticket_id: int, user: User) -> Ticket:
    t = s.get(Ticket, ticket_id)
    if t is None:
        raise HTTPException(404, "Ticket not found")
    if user.role == "doctor" and t.assigned_to_id != user.id and t.kind != "emergency":
        raise HTTPException(403, "This ticket is not assigned to you")
    return t


@router.get("/tickets/{ticket_id}")
def ticket_detail(ticket_id: int, user: User = Depends(staff_only)):
    with get_db().session() as s:
        t = _ticket(s, ticket_id, user)
        d = ticket_out(t, staff=True)
        if t.user:
            d["patient_name"] = f"{t.user.first_name} {t.user.last_name}"
            d["phone"] = format_phone(t.user.phone) if t.user.phone else None
        d["transcript"] = []
        if t.conversation_id:
            d["transcript"] = [{"sender": m.sender, "text": m.text, "at": m.created_at.isoformat(), "intent": m.intent,
                                "safety": m.safety} for m in s.execute(select(ChatMessage).where(
                                    ChatMessage.conversation_id == t.conversation_id).order_by(ChatMessage.id)).scalars()]
        return d


@router.post("/tickets/{ticket_id}/reply")
def ticket_reply(ticket_id: int, body: ReplyIn, user: User = Depends(staff_only)):
    with get_db().write() as s:
        t = _ticket(s, ticket_id, user)
        if t.kind == "medical" and not body.internal and user.role == "receptionist":
            raise HTTPException(403, "Medical questions are answered by a doctor — assign it, or add an internal note")
        tickets.reply(s, t, s.get(User, user.id), body.text, internal=body.internal, close=body.close)
        return ticket_out(t, staff=True)


@router.post("/tickets/{ticket_id}/assign")
def ticket_assign(ticket_id: int, body: AssignIn, user: User = Depends(desk_only)):
    with get_db().write() as s:
        t = _ticket(s, ticket_id, user)
        doc = s.get(User, body.doctor_user_id)
        if doc is None or doc.role != "doctor" or not doc.is_active:
            raise HTTPException(422, "Choose an active doctor")
        tickets.assign(s, t, doc, s.get(User, user.id))
        return ticket_out(t, staff=True)


@router.post("/tickets/{ticket_id}/ack")
def ticket_ack(ticket_id: int, user: User = Depends(staff_only)):
    with get_db().write() as s:
        t = _ticket(s, ticket_id, user)
        tickets.acknowledge(s, t, s.get(User, user.id))
        return ticket_out(t, staff=True)


@router.post("/tickets/{ticket_id}/close")
def ticket_close(ticket_id: int, user: User = Depends(staff_only)):
    with get_db().write() as s:
        t = _ticket(s, ticket_id, user)
        t.status = "closed"
        if t.kind == "emergency" and t.acknowledged_at is None:
            t.acknowledged_at = clock.now()
        audit.log(s, user, "ticket.close", "ticket", t.id)
        return ticket_out(t, staff=True)


@router.get("/doctors")
def doctors(user: User = Depends(staff_only)):
    with get_db().session() as s:
        rows = s.execute(select(User, Provider).join(Provider, Provider.id == User.provider_id)
                         .where(User.role == "doctor", User.is_active.is_(True))).all()
        return [{"user_id": u.id, "name": p.display_name, "provider_key": p.key, "specialty": p.specialty}
                for u, p in rows]


# ====================================================================== conversations & SMS
@router.get("/conversations")
def conversations(flag: str | None = None, limit: int = 50, user: User = Depends(desk_only)):
    with get_db().session() as s:
        q = select(Conversation).order_by(Conversation.last_activity_at.desc()).limit(min(limit, 200))
        out = []
        for c in s.execute(q).scalars():
            msgs = c.messages
            flags = sorted({m.safety for m in msgs if m.safety} |
                           ({"unknown"} if any(m.intent in ("unknown", "out_of_scope") for m in msgs
                                               if m.sender == "patient") else set()))
            if flag and flag not in flags:
                continue
            u = s.get(User, c.user_id) if c.user_id else None
            outcome = [m.intent for m in msgs if m.sender == "bot"]
            out.append({"id": c.id, "started_at": c.started_at.isoformat(), "last_activity_at":
                        c.last_activity_at.isoformat(), "lang": c.lang, "messages": len(msgs), "flags": flags,
                        "patient": f"{u.first_name} {u.last_name}" if u else "(visitor)",
                        "outcome": next((o for o in reversed(outcome) if o in
                                         ("booked", "rescheduled", "cancelled", "emergency", "escalated_medical",
                                          "handoff_human")), outcome[-1] if outcome else None)})
        return out


@router.get("/conversations/{conv_id}")
def conversation(conv_id: int, user: User = Depends(desk_only)):
    with get_db().session() as s:
        c = s.get(Conversation, conv_id)
        if c is None:
            raise HTTPException(404, "Conversation not found")
        return {"id": c.id, "lang": c.lang, "user_id": c.user_id,
                "messages": [{"sender": m.sender, "text": m.text, "at": m.created_at.isoformat(), "intent": m.intent,
                              "confidence": m.confidence, "safety": m.safety} for m in c.messages]}


@router.get("/sms")
def sms_outbox(limit: int = 100, user: User = Depends(desk_only)):
    with get_db().session() as s:
        rows = s.execute(select(SmsOutbox).order_by(SmsOutbox.id.desc()).limit(min(limit, 500))).scalars()
        # verification codes are hidden from staff
        return [{"at": r.created_at.isoformat(), "phone": format_phone(r.phone), "kind": r.kind,
                 "text": r.text if r.kind != "code" else "•••••• (verification code hidden)"} for r in rows]


# ====================================================================== absences (doctor / desk)
class AbsenceIn(BaseModel):
    provider_key: str | None = None
    start: datetime
    end: datetime
    reason: str | None = Field(default=None, max_length=200)


@router.get("/absences")
def absences(user: User = Depends(staff_only)):
    own = _own_provider_key(user)
    with get_db().session() as s:
        q = select(Absence, Provider.key).join(Provider).where(Absence.end >= clock.now()).order_by(Absence.start)
        if own:
            q = q.where(Provider.key == own)
        return [{"id": a.id, "provider_key": k, "start": a.start.isoformat(), "end": a.end.isoformat(),
                 "reason": a.reason} for a, k in s.execute(q).all()]


@router.post("/absences")
def add_absence(body: AbsenceIn, user: User = Depends(staff_only)):
    own = _own_provider_key(user)
    key = own or body.provider_key
    if user.role == "doctor" and body.provider_key and body.provider_key != own:
        raise HTTPException(403, "Doctors can only add their own absences")
    if not key or body.end <= body.start:
        raise HTTPException(422, "Choose a doctor and a valid period")
    with get_db().write() as s:
        pid = s.execute(select(Provider.id).where(Provider.key == key)).scalar_one_or_none()
        if pid is None:
            raise HTTPException(404, "Unknown doctor")
        clash = s.execute(select(func.count()).select_from(Appointment).where(
            Appointment.provider_id == pid, Appointment.status == "booked", Appointment.start < body.end,
            Appointment.end > body.start)).scalar_one()
        ab = Absence(provider_id=pid, start=body.start, end=body.end, reason=body.reason, created_by_id=user.id)
        s.add(ab)
        s.flush()
        audit.log(s, user, "absence.add", "absence", ab.id, provider=key)
        return {"id": ab.id, "appointments_to_move": clash}


@router.delete("/absences/{absence_id}")
def delete_absence(absence_id: int, user: User = Depends(staff_only)):
    own = _own_provider_key(user)
    with get_db().write() as s:
        ab = s.get(Absence, absence_id)
        if ab is None:
            raise HTTPException(404, "Not found")
        if own and ab.provider.key != own:
            raise HTTPException(403, "Not your absence")
        s.delete(ab)
        audit.log(s, user, "absence.delete", "absence", absence_id)
    return {"ok": True}


# ====================================================================== admin
admin = APIRouter(prefix="/admin", tags=["admin"])


class StaffIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-z0-9._-]+$")
    password: str
    role: Literal["receptionist", "doctor", "admin"]
    first_name: str = Field(min_length=1, max_length=60)
    last_name: str = Field(min_length=1, max_length=60)
    provider_key: str | None = None
    email: str | None = None


class StaffPatch(BaseModel):
    is_active: bool | None = None
    password: str | None = None
    role: Literal["receptionist", "doctor", "admin"] | None = None


@admin.get("/staff")
def staff_list(user: User = Depends(admin_only)):
    with get_db().session() as s:
        rows = s.execute(select(User).where(User.role != "patient").order_by(User.role, User.username)).scalars()
        return [{**user_out(u), "is_active": u.is_active,
                 "locked": bool(u.locked_until and u.locked_until > clock.now()),
                 "provider_key": u.provider.key if u.provider else None} for u in rows]


@admin.post("/staff")
def staff_create(body: StaffIn, user: User = Depends(admin_only)):
    if problem := password_problem(body.password):
        raise HTTPException(422, problem)
    if body.role == "doctor" and not body.provider_key:
        raise HTTPException(422, "A doctor account must be linked to a doctor of the clinic")
    with get_db().write() as s:
        if s.execute(select(User.id).where(User.username == body.username)).first():
            raise HTTPException(409, "Username already used")
        pid = None
        if body.provider_key:
            pid = s.execute(select(Provider.id).where(Provider.key == body.provider_key)).scalar_one_or_none()
            if pid is None:
                raise HTTPException(422, "Unknown doctor")
        u = User(role=body.role, username=body.username, password_hash=hash_password(body.password),
                 first_name=body.first_name, last_name=body.last_name, provider_id=pid, email=body.email,
                 phone_verified=True)
        s.add(u)
        s.flush()
        audit.log(s, user, "staff.create", "user", u.id, role=body.role)
        return {"id": u.id}


@admin.patch("/staff/{user_id}")
def staff_update(user_id: int, body: StaffPatch, user: User = Depends(admin_only)):
    with get_db().write() as s:
        u = s.get(User, user_id)
        if u is None or u.role == "patient":
            raise HTTPException(404, "Staff member not found")
        if u.id == user.id and body.is_active is False:
            raise HTTPException(422, "You cannot disable your own account")
        if body.is_active is not None:
            u.is_active = body.is_active
        if body.role:
            u.role = body.role
        if body.password:
            if problem := password_problem(body.password):
                raise HTTPException(422, problem)
            u.password_hash = hash_password(body.password)
            u.failed_logins, u.locked_until = 0, None
        audit.log(s, user, "staff.update", "user", u.id, fields=sorted(body.model_dump(exclude_unset=True)))
    return {"ok": True}


@admin.get("/audit")
def audit_log(limit: int = 200, action: str | None = None, user: User = Depends(admin_only)):
    with get_db().session() as s:
        q = select(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 1000))
        if action:
            q = q.where(AuditLog.action.like(f"{action}%"))
        out = []
        for a in s.execute(q).scalars():
            who = (a.actor.username or f"{a.actor.first_name} {a.actor.last_name}") if a.actor else "system/chat"
            out.append({"at": a.at.isoformat(), "actor": who, "role": a.actor_role, "action": a.action,
                        "entity": a.entity, "entity_id": a.entity_id, "details": json.loads(a.details or "{}")})
        return out


@admin.get("/analytics")
def analytics(days: int = 30, user: User = Depends(admin_only)):
    now = clock.now()
    since = now - timedelta(days=days)
    with get_db().session() as s:
        msgs = list(s.execute(select(ChatMessage).where(ChatMessage.created_at >= since)).scalars())
        appts = list(s.execute(select(Appointment).where(Appointment.created_at >= since)).scalars())
        past = list(s.execute(select(Appointment).where(Appointment.start >= since, Appointment.start < now,
                                                         Appointment.status.in_(OCCUPYING + ("cancelled",)))
                              ).scalars())
        tks = list(s.execute(select(Ticket).where(Ticket.created_at >= since)).scalars())
        convs = s.execute(select(func.count()).select_from(Conversation).where(Conversation.started_at >= since)
                          ).scalar_one()
    patient_msgs = [m for m in msgs if m.sender == "patient"]
    bot = [m for m in msgs if m.sender == "bot"]
    understood = [m for m in patient_msgs if m.intent not in ("unknown", None)]
    answered = [t for t in tks if t.replies]
    resp_hours = sorted(((t.replies[0].created_at - t.created_at).total_seconds() / 3600) for t in answered
                        if not t.replies[0].internal)
    done = [a for a in past if a.status != "cancelled"]
    return {
        "days": days, "conversations": convs, "patient_messages": len(patient_msgs),
        "languages": dict(Counter(m.lang for m in patient_msgs)),
        "intents": dict(Counter(m.intent for m in patient_msgs).most_common()),
        "understood_rate": round(len(understood) / len(patient_msgs), 3) if patient_msgs else None,
        "outcomes": dict(Counter(m.intent for m in bot if m.intent in
                                 ("booked", "rescheduled", "cancelled", "emergency", "escalated_medical",
                                  "handoff_human", "answer_faq"))),
        "bookings_by_channel": dict(Counter(a.channel for a in appts)),
        "bookings_by_specialty": dict(Counter(a.provider.specialty for a in appts)),
        "no_show_rate": round(sum(a.status == "no_show" for a in done) / len(done), 3) if done else None,
        "cancel_rate": round(sum(a.status == "cancelled" for a in past) / len(past), 3) if past else None,
        "tickets": dict(Counter(t.kind for t in tks)),
        "median_first_reply_hours": round(resp_hours[len(resp_hours) // 2], 1) if resp_hours else None,
    }


@admin.get("/clinic-config")
def get_config(user: User = Depends(admin_only)):
    return {"yaml": get_settings().clinic_file.read_text(encoding="utf-8")}


class ConfigIn(BaseModel):
    yaml: str = Field(max_length=200_000)


@admin.put("/clinic-config")
def put_config(body: ConfigIn, user: User = Depends(admin_only)):
    """Validate first (parse + the same checks as at start-up), keep a backup, then apply."""
    try:
        yaml.safe_load(body.yaml)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "clinic.yaml"
            p.write_text(body.yaml, encoding="utf-8")
            load_clinic(p)
    except Exception as exc:  # noqa: BLE001 — any problem is reported to the admin, nothing is applied
        raise HTTPException(422, {"code": "invalid_config", "message": str(exc)[:500]}) from exc
    path = get_settings().clinic_file
    backup = path.with_suffix(f".{clock.now():%Y%m%d-%H%M%S}.bak")
    backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(body.yaml, encoding="utf-8")
    get_clinic.cache_clear()
    sync_providers(get_db())
    audit.log_now(user, "admin.clinic_config", "config", None, backup=backup.name)
    return {"ok": True, "backup": backup.name}


@admin.post("/demo-reset")
def demo_reset(user: User = Depends(admin_only)):
    """Rebuild the demo database (fictional patients and appointments). Prototype only."""
    from app.db.demo import build
    stats = build(get_db(), clock.now())
    return {"ok": True, **stats}
