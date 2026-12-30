"""One chat turn, end to end: NLU → dialogue manager → tickets → messages saved → state saved.

The chat text and the dialogue state are stored per conversation. A conversation is considered finished
after 30 minutes without activity; the next message starts a new one (this keeps a half-finished booking
from being confirmed by a "yes" sent the next day)."""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import timedelta

from sqlalchemy import select

from app.core import clock
from app.db.base import Database, get_db
from app.db.models import ChatMessage, Conversation, Patient, User
from app.dialogue import writer
from app.dialogue.manager import Ctx, PersonRef, Reply, new_state, respond
from app.nlu.pipeline import analyze
from app.services import tickets

IDLE = timedelta(minutes=30)


def people_for(db: Database, user: User | None) -> list[PersonRef]:
    if user is None:
        return []
    with db.session() as s:
        rows = s.execute(select(Patient).where(Patient.account_id == user.id).order_by(Patient.id)).scalars()
        return [PersonRef(p.id, f"{p.first_name} {p.last_name}", p.relation, p.sex) for p in rows]


def _active_conversation(s, user_id: int | None, conversation_id: int | None) -> Conversation | None:
    if conversation_id is not None:
        conv = s.get(Conversation, conversation_id)
        if conv is None or conv.user_id != user_id:
            return None
    elif user_id is not None:
        conv = s.execute(select(Conversation).where(Conversation.user_id == user_id)
                         .order_by(Conversation.last_activity_at.desc(), Conversation.id.desc()).limit(1)).scalar_one_or_none()
    else:
        return None
    if conv is not None and clock.now() - conv.last_activity_at > IDLE:
        return None
    return conv


def handle_message(text: str, user: User | None, *, conversation_id: int | None = None,
                   lang_hint: str | None = None, db: Database | None = None,
                   new_conversation: bool = False) -> tuple[int, Reply]:
    """Process one patient message. Returns (conversation_id, reply).

    Without a conversation_id a logged-in patient resumes their latest conversation, unless
    new_conversation is set (the "New conversation" button)."""
    db = db or get_db()
    text = (text or "").strip()[:1000]
    uid = user.id if user else None
    with db.session() as s:
        conv = None if new_conversation else _active_conversation(s, uid, conversation_id)
        state = json.loads(conv.state) if conv else new_state(lang_hint)
        conv_id = conv.id if conv else None
    fallback = state.get("lang") or lang_hint or (user.preferred_lang if user else None) or "fr"
    context = {"stage": state.get("stage"), "flow": state.get("flow"), "last_bot": state.get("last_bot")}
    nlu = analyze(text, fallback_lang=fallback, context=context)
    ctx = Ctx(user=user, people=people_for(db, user), db=db)
    reply = respond(state, nlu, ctx)
    history = state.get("history", [])
    reply.text = writer.write(reply.text, reply.action, reply.lang, text, history)  # natural wording (en/fr)
    state["history"] = (history + [{"role": "patient", "text": text[:300]},
                                   {"role": "bot", "text": reply.text[:300]}])[-8:]
    state["last_bot"] = reply.text[:400]  # lets the language model read the next message in context
    now = clock.now()
    with db.write() as s:
        if conv_id is None:
            conv = Conversation(user_id=uid, lang=reply.lang, state="{}", started_at=now, last_activity_at=now)
            s.add(conv)
            s.flush()
            conv_id = conv.id
        else:
            conv = s.get(Conversation, conv_id)
        conv.state = json.dumps(state, default=str)
        conv.lang = reply.lang
        conv.last_activity_at = now
        s.add(ChatMessage(conversation_id=conv_id, sender="patient", text=text, lang=nlu.lang, intent=nlu.intent,
                          confidence=round(nlu.confidence, 3), safety=nlu.safety, created_at=now))
        s.add(ChatMessage(conversation_id=conv_id, sender="bot", text=reply.text, lang=reply.lang,
                          intent=reply.action, created_at=now))
        me = next((p for p in ctx.people if p.relation == "self"), None)
        for kind, reason in reply.tickets:
            tk = tickets.create(s, kind=kind, user_id=uid, text=text, lang=reply.lang, conversation_id=conv_id,
                                patient_id=me.patient_id if me else None, reason=reason)
            reply.data.setdefault("tickets", []).append(tk.id)
    return conv_id, reply


def reply_dict(conv_id: int, reply: Reply) -> dict:
    d = asdict(reply)
    d["conversation_id"] = conv_id
    return d
