"""FastAPI application. Start with:  python run.py   (or: uvicorn app.api.main:app)"""
from __future__ import annotations

import os
import threading
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, patient, staff
from app.core import clock
from app.core.clinic import WEEKDAYS, get_clinic
from app.db.base import get_db
from app.db.seed import sync_providers
from app.nlu import llm


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.environ.get("SECRETARY_FROZEN_NOW"):
        clock.freeze(datetime.fromisoformat(os.environ["SECRETARY_FROZEN_NOW"]))
    db = get_db()
    db.create_all()
    sync_providers(db)
    threading.Thread(target=llm.warm_up, daemon=True).start()  # first model load takes ~1 min
    yield


app = FastAPI(title="Les Oliviers — Virtual Medical Secretary (prototype)",
              description="Fictional clinic. Prototype — not for medical use. In an emergency call SAMU 190.",
              version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8501", "http://localhost:8502",
                                                  "http://127.0.0.1:8501", "http://127.0.0.1:8502"],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(patient.router)
app.include_router(staff.router)
app.include_router(staff.admin)



@app.get("/health")
def health():
    return {"ok": True, "now": clock.now().isoformat(), "frozen": clock.is_frozen(), **llm.status()}


@app.get("/clinic")
def clinic_info():
    """Public facts for the apps (no patient data)."""
    c = get_clinic()
    info = c.raw["clinic"]
    return {
        "name": c.name, "name_ar": info.get("name_ar"), "phone": info["phone"], "address": info["address"],
        "emergency_number": c.emergency_number, "notice": info.get("fictional_notice"),
        "specialties": c.specialties,
        "providers": [{"key": p.key, "name": p.display_name, "kind": p.kind, "specialty": p.specialty,
                       "fee": p.fee_tnd, "languages": list(p.languages),
                       "days": [d for d in WEEKDAYS if p.schedule.get(d)]} for p in c.providers.values()],
        "services": [{"code": s.code, "names": s.names, "duration_min": s.duration_min,
                      "specialties": list(s.specialties), "fee": s.fee} for s in c.services.values()],
        "opening_hours": {d: [[a.strftime("%H:%M"), b.strftime("%H:%M")] for a, b in v]
                          for d, v in c.opening_hours.items()},
        "now": clock.now().isoformat(),
    }
