"""Passwords, tokens and phone numbers."""
from __future__ import annotations

import re
import time

import bcrypt
import jwt

from app.core.config import get_settings

PHONE_RE = re.compile(r"^[2-9]\d{7}$")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        return False


def normalize_phone(raw: str | None) -> str | None:
    """Accepts '+216 22 345 678', '0021622345678', '22-345-678', '22345678' → '22345678'.
    Returns None when it is not a valid 8-digit Tunisian number."""
    if not raw:
        return None
    digits = re.sub(r"[\s\-./()]", "", raw.strip())
    if digits.startswith("+216"):
        digits = digits[4:]
    elif digits.startswith("00216"):
        digits = digits[5:]
    elif len(digits) == 11 and digits.startswith("216"):
        digits = digits[3:]
    return digits if PHONE_RE.match(digits) else None


def format_phone(phone: str | None) -> str:
    if not phone or len(phone) != 8:
        return phone or ""
    return f"+216 {phone[:2]} {phone[2:5]} {phone[5:]}"


def password_problem(password: str) -> str | None:
    """Simple, explainable rule: at least 8 characters with a letter and a digit."""
    if len(password) < 8:
        return "too_short"
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "letters_and_digits"
    return None


def create_token(user_id: int, role: str) -> str:
    """Token expiry uses real wall-clock time (not the frozen clinic clock), so demos with a frozen
    date still get valid tokens."""
    st = get_settings()
    payload = {"sub": str(user_id), "role": role, "exp": int(time.time()) + st.token_minutes * 60}
    return jwt.encode(payload, st.secret_key, algorithm="HS256")


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
