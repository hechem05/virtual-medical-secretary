"""Clinic clock. All times in the app are naive datetimes in clinic local time (Africa/Tunis,
UTC+1, no daylight saving). Tests and the evaluation freeze the clock to a fixed moment."""
from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Africa/Tunis")
_frozen: datetime | None = None

if os.environ.get("SECRETARY_FROZEN_NOW"):  # e.g. "2027-01-11T08:00" for demos / evaluation
    _frozen = datetime.fromisoformat(os.environ["SECRETARY_FROZEN_NOW"])


def now() -> datetime:
    """Current clinic-local time, minute precision, naive."""
    if _frozen is not None:
        return _frozen
    return datetime.now(TZ).replace(tzinfo=None, second=0, microsecond=0)


def freeze(moment: datetime | None) -> None:
    global _frozen
    _frozen = moment


@contextmanager
def frozen(moment: datetime):
    previous = _frozen
    freeze(moment)
    try:
        yield
    finally:
        freeze(previous)


def is_frozen() -> bool:
    return _frozen is not None
