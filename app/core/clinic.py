"""Loads the clinic description (data/clinic.yaml) into typed, read-only objects."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from functools import lru_cache
from pathlib import Path

import yaml

from app.core.config import get_settings

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
Interval = tuple[time, time]


def _t(s: str) -> time:
    return datetime.strptime(s, "%H:%M").time()


def _intervals(raw: list | None) -> list[Interval]:
    return [(_t(a), _t(b)) for a, b in (raw or [])]


def _week(raw: dict | None) -> dict[str, list[Interval]]:
    raw = raw or {}
    return {d: _intervals(raw.get(d)) for d in WEEKDAYS}


@dataclass(frozen=True)
class Provider:
    key: str
    kind: str
    title: str
    first_name: str
    last_name: str
    sex: str
    specialty: str
    fee_tnd: int
    languages: tuple[str, ...]
    schedule: dict[str, list[Interval]]

    @property
    def display_name(self) -> str:
        if self.kind == "nurse":
            return "Nurse room"
        return f"{self.title} {self.first_name} {self.last_name}".strip()


@dataclass(frozen=True)
class Service:
    code: str
    duration_min: int
    specialties: tuple[str, ...]
    fee: int | str
    names: dict[str, str]
    instructions: dict[str, str] | None

    def fee_for(self, provider: Provider) -> int:
        return provider.fee_tnd if self.fee == "provider" else int(self.fee)


@dataclass(frozen=True)
class Holiday:
    day: date
    names: dict[str, str]


@dataclass(frozen=True)
class Clinic:
    raw: dict
    name: str
    timezone: str
    emergency_number: str
    opening_hours: dict[str, list[Interval]]
    ramadan_enabled: bool
    ramadan_start: date
    ramadan_end: date
    ramadan_hours: dict[str, list[Interval]]
    holidays: dict[date, Holiday]
    specialties: dict[str, dict[str, str]]
    providers: dict[str, Provider]
    services: dict[str, Service]
    policies: dict

    # --- convenience -------------------------------------------------------
    @property
    def slot_grid_min(self) -> int:
        return int(self.policies["slot_grid_min"])

    def is_ramadan(self, day: date) -> bool:
        return self.ramadan_enabled and self.ramadan_start <= day <= self.ramadan_end

    def holiday(self, day: date) -> Holiday | None:
        return self.holidays.get(day)

    def clinic_hours(self, day: date) -> list[Interval]:
        if self.holiday(day):
            return []
        week = self.ramadan_hours if self.is_ramadan(day) else self.opening_hours
        return week[WEEKDAYS[day.weekday()]]

    def provider_hours(self, provider: Provider, day: date) -> list[Interval]:
        """Working blocks of a provider on a day, clipped to clinic opening hours.
        During Ramadan, a provider who normally works that weekday works the Ramadan hours."""
        if self.holiday(day):
            return []
        wd = WEEKDAYS[day.weekday()]
        own = provider.schedule.get(wd, [])
        if not own:
            return []
        if self.is_ramadan(day):
            if provider.kind == "nurse":
                return [(time(9, 0), time(11, 0))]
            return self.ramadan_hours[wd]
        return _clip(own, self.opening_hours[wd])

    def providers_for(self, service_code: str) -> list[Provider]:
        svc = self.services[service_code]
        return [p for p in self.providers.values() if p.specialty in svc.specialties]


def _clip(blocks: list[Interval], allowed: list[Interval]) -> list[Interval]:
    out: list[Interval] = []
    for a1, b1 in blocks:
        for a2, b2 in allowed:
            a, b = max(a1, a2), min(b1, b2)
            if a < b:
                out.append((a, b))
    return out


def load_clinic(path: Path) -> Clinic:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    info = raw["clinic"]
    ram = raw.get("ramadan", {})
    providers = {}
    for p in raw["providers"]:
        providers[p["key"]] = Provider(
            key=p["key"], kind=p["kind"], title=p.get("title", ""), first_name=p["first_name"],
            last_name=p["last_name"], sex=p.get("sex", ""), specialty=p["specialty"],
            fee_tnd=int(p["fee_tnd"]), languages=tuple(p.get("languages", [])), schedule=_week(p["schedule"]),
        )
    services = {}
    for s in raw["services"]:
        services[s["code"]] = Service(
            code=s["code"], duration_min=int(s["duration_min"]), specialties=tuple(s["specialties"]),
            fee=s["fee"], names={k: s[k] for k in ("en", "fr", "ar")}, instructions=s.get("instructions"),
        )
    holidays = {}
    for h in raw.get("holidays", []):
        d = date.fromisoformat(h["date"])
        holidays[d] = Holiday(day=d, names={k: h[k] for k in ("en", "fr", "ar")})
    clinic = Clinic(
        raw=raw, name=info["name"], timezone=info["timezone"], emergency_number=str(info["emergency_number"]),
        opening_hours=_week(raw["opening_hours"]), ramadan_enabled=bool(ram.get("enabled", False)),
        ramadan_start=date.fromisoformat(ram.get("start", "1900-01-01")),
        ramadan_end=date.fromisoformat(ram.get("end", "1900-01-01")), ramadan_hours=_week(ram.get("hours")),
        holidays=holidays, specialties=raw["specialties"], providers=providers, services=services,
        policies=raw["policies"],
    )
    _validate(clinic)
    return clinic


def _validate(c: Clinic) -> None:
    grid = c.slot_grid_min
    for s in c.services.values():
        if s.duration_min % grid:
            raise ValueError(f"service {s.code}: duration {s.duration_min} not a multiple of the {grid}-min grid")
        for sp in s.specialties:
            if sp not in c.specialties:
                raise ValueError(f"service {s.code}: unknown specialty {sp}")
    for p in c.providers.values():
        if p.specialty not in c.specialties:
            raise ValueError(f"provider {p.key}: unknown specialty {p.specialty}")


@lru_cache(maxsize=1)
def get_clinic() -> Clinic:
    return load_clinic(get_settings().clinic_file)
