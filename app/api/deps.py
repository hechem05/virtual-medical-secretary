"""Shared API dependencies: database session, current user, role checks, error mapping."""
from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, Header, HTTPException, status

from app.booking.errors import BookingError
from app.core.security import decode_token
from app.db.base import get_db
from app.db.models import STAFF_ROLES, User


def _user_from_header(authorization: str | None) -> User | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    claims = decode_token(authorization.split(" ", 1)[1].strip())
    if not claims:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired, please log in again")
    with get_db().session() as s:
        u = s.get(User, int(claims["sub"]))
        if u is None or not u.is_active:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account disabled")
        s.expunge(u)
        return u


def optional_user(authorization: str | None = Header(default=None)) -> User | None:
    return _user_from_header(authorization)


def current_user(authorization: str | None = Header(default=None)) -> User:
    u = _user_from_header(authorization)
    if u is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    return u


def require(*roles: str) -> Callable[..., User]:
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed for your role")
        return user
    return dep


patient_only = require("patient")
staff_only = require(*STAFF_ROLES)
desk_only = require("receptionist", "admin")
admin_only = require("admin")

HTTP_FOR = {"not_found": 404, "not_allowed": 403, "slot_taken": 409, "patient_busy": 409,
            "too_many_appointments": 409, "too_late_to_change": 409, "not_upcoming": 409}


def booking_http(exc: BookingError) -> HTTPException:
    info = {k: str(v) for k, v in (exc.info or {}).items()}
    return HTTPException(HTTP_FOR.get(exc.code, 422), {"code": exc.code, "message": str(exc), **info})
