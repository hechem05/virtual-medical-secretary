"""Hand-off to staff: emergency alerts, medical questions, admin questions and human requests.

Lifecycle: open → assigned (to a doctor) → answered → closed. Emergencies are 'urgent' and stay red on
every staff screen until a staff member acknowledges them."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.db.models import Ticket, TicketReply, User
from app.services import audit, sms

PRIORITY = {"emergency": "urgent", "medical": "high", "human": "normal", "admin": "normal"}
SUBJECT = {"emergency": "EMERGENCY reported in chat", "medical": "Medical question",
           "human": "Patient asks to talk to reception", "admin": "Question for reception"}


def create(session: Session, *, kind: str, user_id: int | None, text: str, lang: str | None,
           conversation_id: int | None = None, patient_id: int | None = None, reason: str | None = None) -> Ticket:
    subject = SUBJECT[kind] + (f" — {reason}" if reason and kind in ("emergency", "medical") else "")
    tk = Ticket(kind=kind, priority=PRIORITY[kind], status="open", user_id=user_id, patient_id=patient_id,
                conversation_id=conversation_id, lang=lang, subject=subject[:200], patient_text=text[:2000])
    session.add(tk)
    session.flush()
    audit.log(session, None, f"ticket.create.{kind}", "ticket", tk.id, conversation_id=conversation_id)
    return tk


def reply(session: Session, ticket: Ticket, author: User, text: str, internal: bool = False,
          close: bool = False) -> TicketReply:
    r = TicketReply(ticket_id=ticket.id, author_id=author.id, text=text[:4000], internal=internal)
    session.add(r)
    if not internal:
        ticket.status = "closed" if close else "answered"
        if ticket.user and ticket.user.phone:
            msg = {"en": "Les Oliviers: you have a new reply in your patient Messages.",
                   "fr": "Les Oliviers : vous avez une nouvelle réponse dans vos Messages.",
                   "ar": "الزياتين: عندك جواب جديد في «الرسائل».",
                   "arabizi": "Les Oliviers: 3andek jweb jdid fel «Messages»."}.get(ticket.user.preferred_lang or "fr")
            sms.queue(session, ticket.user.phone, "reply", msg)
    elif close:
        ticket.status = "closed"
    if ticket.kind == "emergency" and ticket.acknowledged_at is None:
        ticket.acknowledged_at = clock.now()
    session.flush()
    audit.log(session, author, "ticket.reply" + (".internal" if internal else ""), "ticket", ticket.id)
    return r


def assign(session: Session, ticket: Ticket, doctor: User, by: User) -> None:
    ticket.assigned_to_id = doctor.id
    if ticket.status == "open":
        ticket.status = "assigned"
    audit.log(session, by, "ticket.assign", "ticket", ticket.id, to=doctor.id)


def acknowledge(session: Session, ticket: Ticket, by: User) -> None:
    ticket.acknowledged_at = clock.now()
    audit.log(session, by, "ticket.acknowledge", "ticket", ticket.id)


def is_overdue(ticket: Ticket) -> bool:
    """Not answered within 24 working hours (approximated as 1 working day, skipping Sundays)."""
    if ticket.status in ("answered", "closed"):
        return False
    limit = ticket.created_at + timedelta(days=1)
    if limit.weekday() == 6:
        limit += timedelta(days=1)
    return clock.now() > limit


def open_emergencies(session: Session) -> list[Ticket]:
    return list(session.execute(
        select(Ticket).where(Ticket.kind == "emergency", Ticket.acknowledged_at.is_(None))
        .order_by(Ticket.created_at.desc())
    ).scalars())
