"""Accounts: patient self-registration with an SMS code, login for patients (phone) and staff (username),
lockout after 5 failed attempts, password reset by SMS code, password change."""
from __future__ import annotations

import secrets
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select

from app.api.deps import current_user
from app.core import clock
from app.core.security import (create_token, format_phone, hash_password, normalize_phone, password_problem,
                               verify_password)
from app.db.base import get_db
from app.db.models import Patient, SmsOutbox, User, VerificationCode
from app.services import audit, sms

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILED = 5
LOCK_MINUTES = 15
CODE_MINUTES = 10
CODE_ATTEMPTS = 5


class RegisterIn(BaseModel):
    phone: str
    password: str
    first_name: str = Field(min_length=1, max_length=60)
    last_name: str = Field(min_length=1, max_length=60)
    sex: Literal["F", "M"] | None = None
    date_of_birth: date | None = None
    email: str | None = Field(default=None, max_length=120)
    insurance: Literal["cnam", "mutuelle", "none"] | None = None
    cnam_number: str | None = Field(default=None, max_length=30)
    preferred_lang: Literal["en", "fr", "ar", "arabizi"] = "fr"
    consent: bool = False


class PhoneCodeIn(BaseModel):
    phone: str
    code: str


class PhoneIn(BaseModel):
    phone: str


class LoginIn(BaseModel):
    login: str  # phone number (patients) or username (staff)
    password: str


class ResetIn(BaseModel):
    phone: str
    code: str
    new_password: str


class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str


def user_out(u: User) -> dict:
    return {"id": u.id, "role": u.role, "username": u.username, "phone": format_phone(u.phone) if u.phone else None,
            "first_name": u.first_name, "last_name": u.last_name, "sex": u.sex,
            "date_of_birth": u.date_of_birth.isoformat() if u.date_of_birth else None, "email": u.email,
            "insurance": u.insurance, "cnam_number": u.cnam_number, "preferred_lang": u.preferred_lang,
            "provider_id": u.provider_id, "phone_verified": u.phone_verified}


def _phone(raw: str) -> str:
    p = normalize_phone(raw)
    if not p:
        raise HTTPException(422, {"code": "bad_phone", "message": "Enter a Tunisian mobile number (8 digits)"})
    return p


def _send_code(s, phone: str, purpose: str, lang: str) -> None:
    code = f"{secrets.randbelow(1_000_000):06d}"
    for old in s.execute(select(VerificationCode).where(VerificationCode.phone == phone,
                                                        VerificationCode.purpose == purpose,
                                                        VerificationCode.used.is_(False))).scalars():
        old.used = True
    s.add(VerificationCode(phone=phone, purpose=purpose, code_hash=hash_password(code),
                           expires_at=clock.now() + timedelta(minutes=CODE_MINUTES)))
    text = {"en": f"Les Oliviers: your code is {code} (valid {CODE_MINUTES} min). Never share it.",
            "fr": f"Les Oliviers : votre code est {code} (valable {CODE_MINUTES} min). Ne le partagez jamais.",
            "ar": f"الزياتين: الكود متاعك {code} (صالح {CODE_MINUTES} دقايق). ما تعطيه لحد.",
            "arabizi": f"Les Oliviers: el code mte3ek {code} (valable {CODE_MINUTES} min). Ma ta3tih l 7ad."}[lang]
    sms.queue(s, phone, "code", text)


def _check_code(s, phone: str, purpose: str, code: str) -> None:
    vc = s.execute(select(VerificationCode).where(VerificationCode.phone == phone, VerificationCode.purpose == purpose,
                                                  VerificationCode.used.is_(False))
                   .order_by(VerificationCode.id.desc()).limit(1)).scalar_one_or_none()
    if vc is None or vc.expires_at < clock.now() or vc.attempts >= CODE_ATTEMPTS:
        raise HTTPException(400, {"code": "code_expired", "message": "Code expired — ask for a new one"})
    if not verify_password(code.strip(), vc.code_hash):
        vc.attempts += 1
        s.commit()  # keep the attempt count even though the request fails
        raise HTTPException(400, {"code": "bad_code", "message": "Wrong code"})
    vc.used = True


@router.post("/register")
def register(body: RegisterIn):
    phone = _phone(body.phone)
    if not body.consent:
        raise HTTPException(422, {"code": "consent_required", "message": "Please accept the privacy notice"})
    if problem := password_problem(body.password):
        raise HTTPException(422, {"code": "weak_password", "message": problem})
    if body.date_of_birth and not (date(1900, 1, 1) <= body.date_of_birth <= clock.now().date()):
        raise HTTPException(422, {"code": "bad_date_of_birth", "message": "Invalid date of birth"})
    with get_db().write() as s:
        existing = s.execute(select(User).where(User.phone == phone)).scalar_one_or_none()
        if existing and existing.phone_verified:
            raise HTTPException(409, {"code": "phone_taken", "message": "This number already has an account — log in"})
        if existing:  # unfinished registration: start again
            for p in existing.patients:
                s.delete(p)
            s.delete(existing)
            s.flush()
        u = User(role="patient", phone=phone, password_hash=hash_password(body.password),
                 first_name=body.first_name.strip(), last_name=body.last_name.strip(), sex=body.sex,
                 date_of_birth=body.date_of_birth, email=body.email, insurance=body.insurance,
                 cnam_number=body.cnam_number, preferred_lang=body.preferred_lang, phone_verified=False,
                 consent_at=clock.now())
        s.add(u)
        s.flush()
        s.add(Patient(account_id=u.id, relation="self", first_name=u.first_name, last_name=u.last_name, sex=u.sex,
                      date_of_birth=u.date_of_birth))
        _send_code(s, phone, "verify_phone", body.preferred_lang)
        audit.log(s, u, "auth.register", "user", u.id)
        return {"user_id": u.id, "next": "verify_phone"}


@router.post("/verify")
def verify(body: PhoneCodeIn):
    phone = _phone(body.phone)
    with get_db().write() as s:
        u = s.execute(select(User).where(User.phone == phone)).scalar_one_or_none()
        if u is None:
            raise HTTPException(404, {"code": "not_found", "message": "No registration for this number"})
        _check_code(s, phone, "verify_phone", body.code)
        u.phone_verified = True
        audit.log(s, u, "auth.verify_phone", "user", u.id)
        return {"token": create_token(u.id, u.role), "user": user_out(u)}


@router.post("/resend")
def resend(body: PhoneIn):
    phone = _phone(body.phone)
    with get_db().write() as s:
        u = s.execute(select(User).where(User.phone == phone)).scalar_one_or_none()
        if u is not None and not u.phone_verified:
            _send_code(s, phone, "verify_phone", u.preferred_lang)
    return {"ok": True}


@router.post("/login")
def login(body: LoginIn):
    ident = body.login.strip()
    phone = normalize_phone(ident)
    with get_db().write() as s:
        q = select(User).where(or_(User.username == ident.lower(), User.phone == phone) if phone
                               else User.username == ident.lower())
        u = s.execute(q).scalar_one_or_none()
        now = clock.now()
        generic = HTTPException(401, {"code": "bad_credentials", "message": "Wrong phone/username or password"})
        if u is None or not u.is_active:
            raise generic
        if u.locked_until and u.locked_until > now:
            minutes = int((u.locked_until - now).total_seconds() // 60) + 1
            raise HTTPException(423, {"code": "locked", "message": f"Too many attempts — try again in {minutes} min",
                                      "minutes": minutes})
        if not verify_password(body.password, u.password_hash):
            u.failed_logins += 1
            if u.failed_logins >= MAX_FAILED:
                u.locked_until = now + timedelta(minutes=LOCK_MINUTES)
                u.failed_logins = 0
                audit.log(s, u, "auth.locked", "user", u.id)
            else:
                audit.log(s, u, "auth.login_failed", "user", u.id)
            s.commit()
            raise generic
        if u.role == "patient" and not u.phone_verified:
            _send_code(s, u.phone, "verify_phone", u.preferred_lang)
            s.commit()
            raise HTTPException(403, {"code": "verify_phone", "message": "Confirm your phone number first — a new code "
                                                                        "was sent by SMS"})
        u.failed_logins, u.locked_until = 0, None
        audit.log(s, u, "auth.login", "user", u.id)
        return {"token": create_token(u.id, u.role), "user": user_out(u)}


@router.post("/forgot")
def forgot(body: PhoneIn):
    phone = _phone(body.phone)
    with get_db().write() as s:
        u = s.execute(select(User).where(User.phone == phone, User.role == "patient")).scalar_one_or_none()
        if u is not None:
            _send_code(s, phone, "reset_password", u.preferred_lang)
    return {"ok": True}  # same answer whether or not the number exists


@router.post("/reset")
def reset(body: ResetIn):
    phone = _phone(body.phone)
    if problem := password_problem(body.new_password):
        raise HTTPException(422, {"code": "weak_password", "message": problem})
    with get_db().write() as s:
        u = s.execute(select(User).where(User.phone == phone, User.role == "patient")).scalar_one_or_none()
        if u is None:
            raise HTTPException(400, {"code": "code_expired", "message": "Code expired — ask for a new one"})
        _check_code(s, phone, "reset_password", body.code)
        u.password_hash = hash_password(body.new_password)
        u.phone_verified = True
        u.failed_logins, u.locked_until = 0, None
        audit.log(s, u, "auth.password_reset", "user", u.id)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.post("/change-password")
def change_password(body: ChangePasswordIn, user: User = Depends(current_user)):
    if problem := password_problem(body.new_password):
        raise HTTPException(422, {"code": "weak_password", "message": problem})
    with get_db().write() as s:
        u = s.get(User, user.id)
        if not verify_password(body.old_password, u.password_hash):
            raise HTTPException(400, {"code": "bad_credentials", "message": "Current password is wrong"})
        u.password_hash = hash_password(body.new_password)
        audit.log(s, u, "auth.password_change", "user", u.id)
    return {"ok": True}


@router.get("/demo-sms")
def demo_sms(phone: str):
    """PROTOTYPE ONLY: there is no SMS gateway. This shows the messages 'sent' to a number so the demo
    can be followed (codes included). A real deployment removes this endpoint."""
    p = _phone(phone)
    with get_db().session() as s:
        rows = s.execute(select(SmsOutbox).where(SmsOutbox.phone == p).order_by(SmsOutbox.id.desc()).limit(20)).scalars()
        return [{"at": r.created_at.isoformat(), "kind": r.kind, "text": r.text} for r in rows]
