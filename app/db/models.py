"""Database tables. Datetimes are naive clinic-local time (see app.core.clock)."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import clock
from app.db.base import Base

# Appointment statuses. Every status except "cancelled" occupies its time slot.
BOOKED, CHECKED_IN, COMPLETED, NO_SHOW, CANCELLED = "booked", "checked_in", "completed", "no_show", "cancelled"
OCCUPYING = (BOOKED, CHECKED_IN, COMPLETED, NO_SHOW)
UPCOMING = (BOOKED, CHECKED_IN)

ROLES = ("patient", "receptionist", "doctor", "admin")
STAFF_ROLES = ("receptionist", "doctor", "admin")


def _now() -> datetime:
    return clock.now()


class User(Base):
    """A login account: a patient (logs in with phone) or a staff member (logs in with username)."""

    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(20), index=True)
    username: Mapped[str | None] = mapped_column(String(50), unique=True)
    phone: Mapped[str | None] = mapped_column(String(8), unique=True)  # 8 digits, Tunisian format
    email: Mapped[str | None] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(100))
    first_name: Mapped[str] = mapped_column(String(60))
    last_name: Mapped[str] = mapped_column(String(60))
    sex: Mapped[str | None] = mapped_column(String(1))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    insurance: Mapped[str | None] = mapped_column(String(20))  # cnam | mutuelle | none
    cnam_number: Mapped[str | None] = mapped_column(String(30))
    preferred_lang: Mapped[str] = mapped_column(String(10), default="fr")  # en | fr | ar | arabizi
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    provider_id: Mapped[int | None] = mapped_column(ForeignKey("providers.id"))  # doctor accounts
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    patients: Mapped[list[Patient]] = relationship(back_populates="account", foreign_keys="Patient.account_id")
    provider: Mapped[Provider | None] = relationship()

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class Patient(Base):
    """A person who receives care. Each patient account has a 'self' patient; parents can add
    children / dependants, who have no login of their own."""

    __tablename__ = "patients"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    relation: Mapped[str] = mapped_column(String(10), default="self")  # self | child | other
    first_name: Mapped[str] = mapped_column(String(60))
    last_name: Mapped[str] = mapped_column(String(60))
    sex: Mapped[str | None] = mapped_column(String(1))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    account: Mapped[User] = relationship(back_populates="patients", foreign_keys=[account_id])

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class Provider(Base):
    """A doctor or the nurse room. Static details live in clinic.yaml (looked up by key)."""

    __tablename__ = "providers"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(30), unique=True)
    kind: Mapped[str] = mapped_column(String(10))
    display_name: Mapped[str] = mapped_column(String(80))
    specialty: Mapped[str] = mapped_column(String(30))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Absence(Base):
    """A provider is unavailable (leave, training, ...). Blocks slots."""

    __tablename__ = "absences"
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"), index=True)
    start: Mapped[datetime] = mapped_column(DateTime)
    end: Mapped[datetime] = mapped_column(DateTime)
    reason: Mapped[str | None] = mapped_column(String(200))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    provider: Mapped[Provider] = relationship()


class Appointment(Base):
    __tablename__ = "appointments"
    id: Mapped[int] = mapped_column(primary_key=True)
    ref: Mapped[str] = mapped_column(String(12), unique=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"))
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    booked_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    service_code: Mapped[str] = mapped_column(String(30))
    start: Mapped[datetime] = mapped_column(DateTime)
    end: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(15), default=BOOKED, index=True)
    channel: Mapped[str] = mapped_column(String(10), default="chat")  # chat | portal | staff
    reason: Mapped[str | None] = mapped_column(String(200))  # reason for visit, as stated by patient
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime)
    cancelled_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    cancel_reason: Mapped[str | None] = mapped_column(String(200))
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime)

    provider: Mapped[Provider] = relationship()
    patient: Mapped[Patient] = relationship()

    __table_args__ = (
        Index("ix_appt_provider_start", "provider_id", "start"),
        # Second guard: two active appointments can never share a provider and start time.
        Index(
            "uq_appt_provider_start_active", "provider_id", "start", unique=True,
            sqlite_where=text("status != 'cancelled'"),
        ),
    )


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    lang: Mapped[str | None] = mapped_column(String(10))
    state: Mapped[str] = mapped_column(Text, default="{}")  # dialogue state, JSON
    started_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    messages: Mapped[list[ChatMessage]] = relationship(back_populates="conversation", order_by="ChatMessage.id")


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), index=True)
    sender: Mapped[str] = mapped_column(String(10))  # patient | bot
    text: Mapped[str] = mapped_column(Text)
    lang: Mapped[str | None] = mapped_column(String(10))
    intent: Mapped[str | None] = mapped_column(String(30))
    confidence: Mapped[float | None]
    safety: Mapped[str | None] = mapped_column(String(20))  # emergency | medical | None
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class Ticket(Base):
    """A request handed to staff: emergency alert, medical question, admin question, human request."""

    __tablename__ = "tickets"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(15), index=True)  # emergency | medical | admin | human
    priority: Mapped[str] = mapped_column(String(10), default="normal")  # urgent | high | normal
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)  # open|assigned|answered|closed
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id"))
    conversation_id: Mapped[int | None] = mapped_column(ForeignKey("conversations.id"))
    lang: Mapped[str | None] = mapped_column(String(10))
    subject: Mapped[str] = mapped_column(String(200))
    patient_text: Mapped[str] = mapped_column(Text)
    assigned_to_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    replies: Mapped[list[TicketReply]] = relationship(back_populates="ticket", order_by="TicketReply.id")
    user: Mapped[User | None] = relationship(foreign_keys=[user_id])
    assigned_to: Mapped[User | None] = relationship(foreign_keys=[assigned_to_id])


class TicketReply(Base):
    __tablename__ = "ticket_replies"
    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    internal: Mapped[bool] = mapped_column(Boolean, default=False)  # staff-only note
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    read_by_patient_at: Mapped[datetime | None] = mapped_column(DateTime)

    ticket: Mapped[Ticket] = relationship(back_populates="replies")
    author: Mapped[User] = relationship()


class SmsOutbox(Base):
    """Simulated SMS: nothing is sent; messages are shown in the demo SMS outbox."""

    __tablename__ = "sms_outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(8), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # code | confirmation | reminder | cancellation | reply
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class VerificationCode(Base):
    __tablename__ = "verification_codes"
    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(8), index=True)
    purpose: Mapped[str] = mapped_column(String(20))  # verify_phone | reset_password
    code_hash: Mapped[str] = mapped_column(String(100))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=_now, index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    actor_role: Mapped[str | None] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(40), index=True)
    entity: Mapped[str | None] = mapped_column(String(30))
    entity_id: Mapped[str | None] = mapped_column(String(30))
    details: Mapped[str | None] = mapped_column(Text)  # JSON, never free patient text

    actor: Mapped[User | None] = relationship()
