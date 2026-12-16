from __future__ import annotations

import itertools
import os

# Tests are about the deterministic parts; the local language model is evaluated by evaluation/run.py.
os.environ["SECRETARY_LLM"] = "off"
from datetime import datetime

import pytest

from app.core import clock
from app.core.security import hash_password
from app.db.base import Database, set_db
from app.db.seed import create_patient_account, create_staff, get_user, sync_providers

# Evaluation clock: Monday 11 January 2027, 08:00 (Africa/Tunis)
NOW = datetime(2027, 1, 11, 8, 0)
_PW_HASH = hash_password("Patient123")  # hash once: bcrypt is deliberately slow
_phones = itertools.count(20000001)


@pytest.fixture()
def db(tmp_path):
    """A fresh file-based SQLite database (WAL needs a file) with providers loaded, clock frozen."""
    database = Database(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    database.create_all()
    sync_providers(database)
    set_db(database)
    clock.freeze(NOW)
    yield database
    clock.freeze(None)
    set_db(None)
    database.engine.dispose()


@pytest.fixture()
def make_patient(db):
    """Factory: make_patient() -> (user, patient_id)."""

    def _make(first_name: str = "Test", last_name: str = "Patient"):
        phone = str(next(_phones))
        uid, pid = create_patient_account(db, phone=phone, password="", password_hash=_PW_HASH,
                                          first_name=first_name, last_name=last_name)
        return get_user(db, uid), pid

    return _make


@pytest.fixture()
def receptionist(db):
    uid = create_staff(db, username="reception_test", password="", password_hash=_PW_HASH, role="receptionist",
                       first_name="Rim", last_name="Reception")
    return get_user(db, uid)
