"""Patient space: profile, family members, appointments (view / book / cancel without chat), messages
from the clinic, and the chat itself. Patients only ever see their own account's data."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.auth import user_out
from app.api.deps import booking_http, optional_user, patient_only
from app.booking import engine
from app.booking.errors import BookingError
from app.booking.slots import search
from app.core import clock
from app.core.clinic import get_clinic
from app.db.base import get_db
from app.db.models import ChatMessage, Conversation, Patient, Ticket, TicketReply, User
from app.services import audit, tickets
from app.services.chat import IDLE, handle_message, reply_dict

router = APIRouter(tags=["patient"])


class ProfileIn(BaseModel):
    email: str | None = Field(default=None, max_length=120)
    insurance: Literal["cnam", "mutuelle", "none"] | None = None
    cnam_number: str | None = Field(default=None, max_length=30)
    preferred_lang: Literal["en", "fr", "ar", "arabizi"] | None = None


class DependantIn(BaseModel):
    first_name: str = Field(min_length=1, max_length=60)
    last_name: str = Field(min_length=1, max_length=60)
    sex: Literal["F", "M"] | None = None
    date_of_birth: date
    relation: Literal["child", "other"] = "child"


class BookIn(BaseModel):
    patient_id: int
    provider_key: str
    service_code: str
    start: datetime
    reason: str | None = Field(default=None, max_length=200)


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    conversation_id: int | None = None
    new_conversation: bool = False
    lang: Literal["en", "fr", "ar", "arabizi"] | None = None


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


def appt_out(a: engine.AppointmentInfo) -> dict:
    c = get_clinic()
    return {"ref": a.ref, "provider_key": a.provider_key, "provider_name": a.provider_name, "specialty": a.specialty,
            "service_code": a.service_code, "service_names": c.services[a.service_code].names,
            "start": a.start.isoformat(), "end": a.end.isoformat(), "status": a.status, "patient_id": a.patient_id,
            "patient_name": a.patient_name, "channel": a.channel, "reason": a.reason,
            "fee": c.services[a.service_code].fee_for(c.providers[a.provider_key])}


# ------------------------------------------------------------------ profile & family
@router.get("/me")
def me(user: User = Depends(patient_only)):
    with get_db().session() as s:
        people = s.execute(select(Patient).where(Patient.account_id == user.id).order_by(Patient.id)).scalars()
        family = [{"id": p.id, "first_name": p.first_name, "last_name": p.last_name, "relation": p.relation,
                   "sex": p.sex, "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None}
                  for p in people]
    return {"user": user_out(user), "people": family}


@router.patch("/me")
def update_me(body: ProfileIn, user: User = Depends(patient_only)):
    with get_db().write() as s:
        u = s.get(User, user.id)
        for k, v in body.model_dump(exclude_unset=True).items():
            setattr(u, k, v)
        audit.log(s, u, "patient.profile_update", "user", u.id, fields=sorted(body.model_dump(exclude_unset=True)))
        return user_out(u)


@router.post("/me/family")
def add_family(body: DependantIn, user: User = Depends(patient_only)):
    if body.date_of_birth > clock.now().date():
        raise HTTPException(422, {"code": "bad_date_of_birth", "message": "Invalid date of birth"})
    with get_db().write() as s:
        n = len(s.execute(select(Patient.id).where(Patient.account_id == user.id)).all())
        if n >= 8:
            raise HTTPException(409, {"code": "too_many_people", "message": "Maximum 7 family members per account"})
        p = Patient(account_id=user.id, relation=body.relation, first_name=body.first_name.strip(),
                    last_name=body.last_name.strip(), sex=body.sex, date_of_birth=body.date_of_birth)
        s.add(p)
        s.flush()
        audit.log(s, user, "patient.add_family", "patient", p.id)
        return {"id": p.id}


# ------------------------------------------------------------------ appointments
@router.get("/me/appointments")
def my_appointments(user: User = Depends(patient_only)):
    return {"upcoming": [appt_out(a) for a in engine.upcoming_for_account(user.id)],
            "history": [appt_out(a) for a in engine.history_for_account(user.id)]}


@router.post("/me/appointments")
def book(body: BookIn, user: User = Depends(patient_only)):
    try:
        a = engine.book(patient_id=body.patient_id, provider_key=body.provider_key, service_code=body.service_code,
                        start=body.start, actor=user, channel="portal", reason=body.reason)
    except BookingError as exc:
        raise booking_http(exc) from exc
    return appt_out(a)


@router.post("/me/appointments/{ref}/cancel")
def cancel(ref: str, user: User = Depends(patient_only)):
    try:
        a = engine.cancel(ref=ref.upper(), actor=user, channel="portal", reason="patient (portal)")
    except BookingError as exc:
        raise booking_http(exc) from exc
    return appt_out(a)


@router.get("/slots")
def slots(specialty: str | None = None, provider: str | None = None, service: str | None = None,
          day_from: date | None = None, day_to: date | None = None, part_of_day: str | None = None,
          patient_id: int | None = None, limit: int = 12, user: User | None = Depends(optional_user)):
    c = get_clinic()
    providers = [provider] if provider else ([p.key for p in c.providers.values() if p.specialty == specialty]
                                             if specialty else None)
    if service is None:
        sp = specialty or (c.providers[provider].specialty if provider in c.providers else None)
        service = "blood_sample" if sp == "nursing" else "consultation"
    if service not in c.services or (provider and provider not in c.providers):
        raise HTTPException(422, {"code": "bad_request", "message": "Unknown doctor or service"})
    staff = engine.is_staff(user)
    with get_db().session() as s:
        found = search(s, c, service, provider_keys=providers, from_day=day_from, to_day=day_to,
                       part_of_day=part_of_day, patient_id=patient_id, limit=min(limit, 50), min_gap_minutes=0,
                       staff=staff)
    return [{"provider_key": x.provider_key, "provider_name": c.providers[x.provider_key].display_name,
             "start": x.start.isoformat(), "end": x.end.isoformat(), "service_code": service} for x in found]


# ------------------------------------------------------------------ messages (tickets)
def ticket_out(t: Ticket, staff: bool = False) -> dict:
    replies = [r for r in t.replies if staff or not r.internal]
    return {"id": t.id, "kind": t.kind, "priority": t.priority, "status": t.status, "subject": t.subject,
            "patient_text": t.patient_text, "created_at": t.created_at.isoformat(), "lang": t.lang,
            "conversation_id": t.conversation_id, "user_id": t.user_id, "patient_id": t.patient_id,
            "assigned_to_id": t.assigned_to_id,
            "assigned_to": f"{t.assigned_to.first_name} {t.assigned_to.last_name}" if t.assigned_to else None,
            "acknowledged_at": t.acknowledged_at.isoformat() if t.acknowledged_at else None,
            "overdue": tickets.is_overdue(t),
            "replies": [{"id": r.id, "text": r.text, "internal": r.internal, "at": r.created_at.isoformat(),
                         "author": f"{r.author.first_name} {r.author.last_name}", "author_role": r.author.role,
                         "read": r.read_by_patient_at is not None} for r in replies]}


@router.get("/me/messages")
def my_messages(user: User = Depends(patient_only)):
    with get_db().write() as s:
        rows = list(s.execute(select(Ticket).where(Ticket.user_id == user.id).order_by(Ticket.id.desc())).scalars())
        out = [ticket_out(t) for t in rows]
        unread = 0
        for t in rows:
            for r in t.replies:
                if not r.internal and r.read_by_patient_at is None:
                    unread += 1
        return {"unread": unread, "threads": out}


@router.post("/me/messages/read")
def mark_read(user: User = Depends(patient_only)):
    with get_db().write() as s:
        q = select(TicketReply).join(Ticket).where(Ticket.user_id == user.id, TicketReply.internal.is_(False),
                                                    TicketReply.read_by_patient_at.is_(None))
        for r in s.execute(q).scalars():
            r.read_by_patient_at = clock.now()
    return {"ok": True}


@router.post("/me/messages")
def new_message(body: MessageIn, user: User = Depends(patient_only)):
    """A written question to reception (not the chat assistant). Safety still applies: an emergency
    written here gets the SAMU message and an urgent ticket."""
    from app.nlu.safety import check
    level = check(body.text).level
    kind = {"emergency": "emergency", "medical": "medical"}.get(level or "", "admin")
    with get_db().write() as s:
        me_pid = s.execute(select(Patient.id).where(Patient.account_id == user.id, Patient.relation == "self")
                           ).scalar_one_or_none()
        t = tickets.create(s, kind=kind, user_id=user.id, text=body.text, lang=user.preferred_lang,
                           patient_id=me_pid)
        return {"id": t.id, "kind": kind, "emergency": kind == "emergency"}


# ------------------------------------------------------------------ chat
@router.post("/chat")
def chat(body: ChatIn, user: User | None = Depends(optional_user)):
    if user is not None and user.role != "patient":
        user = None  # staff test the assistant as an anonymous visitor
    conv_id, reply = handle_message(body.text, user, conversation_id=body.conversation_id, lang_hint=body.lang,
                                    new_conversation=body.new_conversation)
    return reply_dict(conv_id, reply)


@router.get("/chat/history")
def chat_history(user: User = Depends(patient_only)):
    with get_db().session() as s:
        conv = s.execute(select(Conversation).where(Conversation.user_id == user.id)
                         .order_by(Conversation.last_activity_at.desc(), Conversation.id.desc()).limit(1)).scalar_one_or_none()
        if conv is None:
            return {"conversation_id": None, "messages": []}
        msgs = s.execute(select(ChatMessage).where(ChatMessage.conversation_id == conv.id).order_by(ChatMessage.id)
                         ).scalars()
        fresh = clock.now() - conv.last_activity_at <= IDLE
        return {"conversation_id": conv.id if fresh else None,
                "messages": [{"sender": m.sender, "text": m.text, "at": m.created_at.isoformat()} for m in msgs]
                if fresh else []}
