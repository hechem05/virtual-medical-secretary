"""Building blocks to fill the database: providers from clinic.yaml and accounts.
The full demo dataset (``python -m app.db.demo``) is built on top of these."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select

from app.core import clock
from app.core.clinic import get_clinic
from app.core.security import hash_password
from app.db.base import Database
from app.db.models import Patient, Provider, User


def sync_providers(db: Database) -> None:
    """Create / update provider rows from clinic.yaml (keys are stable)."""
    clinic = get_clinic()
    with db.session() as s:
        existing = {p.key: p for p in s.execute(select(Provider)).scalars()}
        for p in clinic.providers.values():
            row = existing.get(p.key) or Provider(key=p.key)
            row.kind, row.display_name, row.specialty = p.kind, p.display_name, p.specialty
            row.is_active = True
            s.add(row)


def provider_id(db: Database, key: str) -> int:
    with db.session() as s:
        return s.execute(select(Provider.id).where(Provider.key == key)).scalar_one()


def create_patient_account(db: Database, *, phone: str, password: str, first_name: str, last_name: str,
                           sex: str | None = None, date_of_birth: date | None = None, email: str | None = None,
                           insurance: str | None = "cnam", cnam_number: str | None = None,
                           preferred_lang: str = "fr", verified: bool = True,
                           password_hash: str | None = None) -> tuple[int, int]:
    """Returns (user_id, self_patient_id)."""
    with db.session() as s:
        u = User(role="patient", phone=phone, email=email, password_hash=password_hash or hash_password(password),
                 first_name=first_name, last_name=last_name, sex=sex, date_of_birth=date_of_birth,
                 insurance=insurance, cnam_number=cnam_number, preferred_lang=preferred_lang,
                 phone_verified=verified, consent_at=clock.now())
        s.add(u)
        s.flush()
        p = Patient(account_id=u.id, relation="self", first_name=first_name, last_name=last_name, sex=sex,
                    date_of_birth=date_of_birth)
        s.add(p)
        s.flush()
        return u.id, p.id


def add_dependant(db: Database, account_id: int, *, first_name: str, last_name: str, sex: str | None,
                  date_of_birth: date | None, relation: str = "child") -> int:
    with db.session() as s:
        p = Patient(account_id=account_id, relation=relation, first_name=first_name, last_name=last_name,
                    sex=sex, date_of_birth=date_of_birth)
        s.add(p)
        s.flush()
        return p.id


def create_staff(db: Database, *, username: str, password: str, role: str, first_name: str, last_name: str,
                 provider_key: str | None = None, email: str | None = None,
                 password_hash: str | None = None) -> int:
    with db.session() as s:
        pid = None
        if provider_key:
            pid = s.execute(select(Provider.id).where(Provider.key == provider_key)).scalar_one()
        u = User(role=role, username=username, password_hash=password_hash or hash_password(password),
                 first_name=first_name, last_name=last_name, provider_id=pid, email=email, phone_verified=True,
                 preferred_lang="fr")
        s.add(u)
        s.flush()
        return u.id


def get_user(db: Database, user_id: int) -> User:
    with db.session() as s:
        u = s.get(User, user_id)
        s.expunge(u)
        return u
