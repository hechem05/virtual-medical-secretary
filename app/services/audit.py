"""Audit log: who did what, when. Details never contain free patient text."""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.db.models import AuditLog, User


def log(session: Session, actor: User | None, action: str, entity: str | None = None,
        entity_id: object = None, **details: object) -> None:
    session.add(AuditLog(
        actor_id=actor.id if actor else None,
        actor_role=actor.role if actor else "system",
        action=action,
        entity=entity,
        entity_id=None if entity_id is None else str(entity_id),
        details=json.dumps(details, default=str, ensure_ascii=False) if details else None,
    ))


def log_now(actor: User | None, action: str, entity: str | None = None, entity_id: object = None,
            **details: object) -> None:
    """Write one audit entry in its own transaction (for read-only endpoints such as 'view patient file')."""
    from app.db.base import get_db
    with get_db().write() as s:
        log(s, actor, action, entity, entity_id, **details)
