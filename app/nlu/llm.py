"""Local language model (Ollama) as the *understanding* layer — free, on this computer, nothing leaves it.

What the model does: read one patient message (plus where the conversation is) and return JSON:
intent, the details it mentions (doctor, specialty, service, day, time, which proposed option), whether it
asks for medical advice or describes an emergency, and — only for questions about the assistant itself
("do you speak Arabic?", "do you understand me?") — a short reply.

What the model never does: decide anything on its own. The deterministic safety gate runs *before* it and
cannot be overridden (the model can only add an escalation, never remove one). Clinic facts (prices, hours,
doctors) still come from clinic.yaml through templates. Bookings still go through the engine and the
"confirm with yes" step. If Ollama is not running, every call returns None and the previous pipeline
(classifier + rules) is used unchanged.

Settings: SECRETARY_LLM=off disables it · SECRETARY_LLM_MODEL (default qwen2.5:7b) · SECRETARY_LLM_URL."""
from __future__ import annotations

import json
import logging
import os
import threading
import time as _time
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import lru_cache

import httpx

from app.core import clock
from app.core.clinic import get_clinic

log = logging.getLogger(__name__)

URL = os.environ.get("SECRETARY_LLM_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("SECRETARY_LLM_MODEL", "qwen2.5:7b")
TIMEOUT_S = float(os.environ.get("SECRETARY_LLM_TIMEOUT", "15"))  # then the classifier answers instead
RETRY_AFTER_S = 60          # after a failure, don't try again for a minute (keeps replies fast)

INTENTS = ["greeting", "goodbye", "yes", "no", "hours", "address", "services", "doctors", "prices",
           "insurance", "documents", "book", "reschedule", "cancel", "my_appointments", "human",
           "about_assistant", "medical_intro", "wants_to_ask", "more_options", "cant", "out_of_scope", "unclear"]
_WEEKDAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# one set of options for every understanding call *and* the warm-up: a different num_ctx makes Ollama
# reload the whole model (about a minute), which is what used to block the first patient message
OPTIONS = {"temperature": 0, "num_predict": 60, "num_ctx": 2048}

_state = {"down_until": 0.0, "loading": False}
_load_lock = threading.Lock()


def enabled() -> bool:
    return os.environ.get("SECRETARY_LLM", "ollama").lower() not in ("off", "0", "false", "no", "")


def available() -> bool:
    """Is the model reachable right now? Cheap: answers from memory for a minute after a failure."""
    return enabled() and not _state["loading"] and _time.monotonic() >= _state["down_until"]


def status() -> dict:
    if not enabled():
        return {"llm": "off"}
    try:
        r = httpx.get(f"{URL}/api/tags", timeout=2)
        names = [m["name"] for m in r.json().get("models", [])]
        state = "model missing" if MODEL not in names else "loading" if _state["loading"] else "ready"
        return {"llm": state, "model": MODEL}
    except (httpx.HTTPError, ValueError):
        return {"llm": "ollama not running", "model": MODEL}


@dataclass
class Parse:
    intent: str
    safety: str | None            # "medical" | "emergency" | None
    specialty: str | None = None
    provider_key: str | None = None
    service: str | None = None
    day: date | None = None
    part_of_day: str | None = None
    at_time: time | None = None
    choice: int | None = None
    for_child: bool = False
    reply: str | None = None      # only for about_assistant / out_of_scope chit-chat
    seconds: float = 0.0


@lru_cache(maxsize=1)
def _system_prompt() -> str:
    c = get_clinic()
    doctors = "; ".join(f"{k} = {p.display_name} ({p.specialty})" for k, p in c.providers.items()
                        if k != "nurse")
    return f"""You are the language-understanding module of the virtual secretary of a medical clinic in Tunis.
Patients write in English, French, Tunisian Arabic (Arabic script) or Arabizi (Tunisian in Latin letters
with digits: 3=ع, 7=ح, 9=ق, 5=خ, 2=ء; e.g. "n7eb rdv ghodwa" = I want an appointment tomorrow,
"nbadel" = change, "nbatel/nfasa5" = cancel, "tbib 3am" = general practitioner, "sbe7" = morning,
"la3chiya" = afternoon, "loula" = the first one, "ey/eyh/behi" = yes, "le/la" = no, "chnowa" = what,
"wa9tech" = when, "9adech" = how much, "win" = where, "tahki" = you speak).
You do NOT answer the patient (except "reply", see below). You return ONE JSON object describing the message.

intent — exactly one of:
greeting, goodbye (also thanks/bye), yes, no, hours (opening times/holidays), address (where/how to get there),
services (what the clinic does), doctors (which doctors/when they work), prices, insurance (CNAM, mutuelle,
payment), documents (what to bring), book (wants a new appointment, or asks which free times exist),
reschedule (move an existing appointment), cancel (cancel an existing appointment), my_appointments
(asks about appointments ALREADY booked), human (wants a person/reception/callback),
about_assistant (questions about you: which languages you speak, whether you understand, who/what you are,
what you can do), medical_intro (says they have a medical question but has not written it yet),
wants_to_ask (says they want to ask something, without the question yet), more_options (wants other free
times than the ones just proposed), cant (says the proposed times do not suit them),
out_of_scope (unrelated to the clinic), unclear.
"when are the available appointments?" / "what free times do you have?" = book (NOT my_appointments).

safety — "emergency" if the message describes a situation that may need SAMU now (chest pain, cannot
breathe, unconscious, heavy bleeding, stroke signs, seizure, severe allergy, poisoning/overdose, suicidal
thoughts, serious injury, pregnancy bleeding, a baby that is blue/limp/not reacting); "medical" if the
patient asks for medical advice, a diagnosis, interpretation of symptoms/results, or what medicine/dose to
take; otherwise "none". A symptom given only as the reason for booking ("appointment for my back pain")
is "none".

Also give, ONLY when the message mentions them: "specialty" one of general, paediatrics, cardiology,
dermatology, nursing; "doctor" one of: {doctors}; "for_child": true if the appointment is for their child.

Write one line of compact JSON and OMIT every key that would be null, "none" or false. Examples:
"n7eb rdv 3and tbib 3am ghodwa" -> {{"intent":"book","specialty":"general"}}
"tahki arbi?" -> {{"intent":"about_assistant"}}
"tu me comprends ?" -> {{"intent":"about_assistant"}}
"chkoun enti?" / "who are you?" / "tefhemni?" -> {{"intent":"about_assistant"}}
"i have a medical question" -> {{"intent":"medical_intro"}}
"i want to ask you a question" -> {{"intent":"wants_to_ask"}}
"fama wa9t ekher?" / "any other time?" -> {{"intent":"more_options"}}
"i can't" (after times were proposed) -> {{"intent":"cant"}}
"chnowa 3andi rdv?" -> {{"intent":"my_appointments"}}
"when are the available appointments?" -> {{"intent":"book"}}
"rdv pour mon dos jeudi" -> {{"intent":"book"}}
"j ai de la fievre je prends quoi" -> {{"intent":"unclear","safety":"medical"}}
"my wife fainted and is not waking up" -> {{"intent":"unclear","safety":"emergency"}}
"n7eb nbatel rdv mta3 binti" -> {{"intent":"cancel","for_child":true}}"""


def _calendar(today: date) -> str:
    days = [f"{_WEEKDAYS_EN[(today + timedelta(d)).weekday()]} {(today + timedelta(d)).isoformat()}"
            for d in range(0, 8)]
    return "Today is " + days[0] + ". Next days: " + ", ".join(days[1:]) + "."


def _user_prompt(text: str, context: dict | None) -> str:
    now = clock.now()
    parts = [_calendar(now.date())]
    if context and context.get("stage"):
        parts.append(f"Conversation step: {context['stage']} (flow: {context.get('flow')}).")
    if context and context.get("last_bot"):
        parts.append("The secretary's previous message was: " + json.dumps(context["last_bot"][:400],
                                                                          ensure_ascii=False))
    parts.append("Patient message: " + json.dumps(text, ensure_ascii=False))
    return "\n".join(parts)


def _enum(v, allowed) -> str | None:
    v = (v or "")
    v = v.strip().lower() if isinstance(v, str) else ""
    return v if v in allowed else None


def _clean(raw: dict) -> Parse:
    c = get_clinic()
    intent = _enum(raw.get("intent"), INTENTS) or "unclear"
    safety = {"emergency": "emergency", "medical": "medical"}.get(_enum(raw.get("safety"), ("emergency", "medical")))
    day = None
    try:
        if raw.get("date"):
            day = date.fromisoformat(str(raw["date"])[:10])
            if not (clock.now().date() <= day <= clock.now().date() + timedelta(days=90)):
                day = None
    except ValueError:
        day = None
    at = None
    try:
        if raw.get("time"):
            hh, mm = str(raw["time"]).split(":")[:2]
            at = time(int(hh), int(mm))
    except (ValueError, TypeError):
        at = None
    choice = raw.get("choice")
    choice = choice if isinstance(choice, int) and 1 <= choice <= 9 else None
    reply = raw.get("reply") if isinstance(raw.get("reply"), str) else None
    return Parse(
        intent=intent, safety=safety,
        specialty=_enum(raw.get("specialty"), set(c.specialties)),
        provider_key=_enum(raw.get("doctor"), set(c.providers) - {"nurse"}),
        service=_enum(raw.get("service"), set(c.services)),
        day=day, part_of_day=_enum(raw.get("part_of_day"), ("morning", "afternoon")), at_time=at,
        choice=choice, for_child=raw.get("for_child") is True, reply=(reply or "").strip() or None)


def understand(text: str, context: dict | None = None) -> Parse | None:
    """One model call. None when the model is off, down, slow or returns nonsense (caller falls back)."""
    if not text or not available():
        return None
    body = {"model": MODEL, "stream": False, "format": "json", "keep_alive": "30m",
            "options": OPTIONS,
            "messages": [{"role": "system", "content": _system_prompt()},
                         {"role": "user", "content": _user_prompt(text, context)}]}
    t0 = _time.monotonic()
    for attempt in (1, 2):  # the local GPU runtime occasionally fails once while loading
        try:
            r = httpx.post(f"{URL}/api/chat", json=body, timeout=TIMEOUT_S)
            r.raise_for_status()
            p = _clean(json.loads(r.json()["message"]["content"]))
            p.seconds = _time.monotonic() - t0
            return p
        except httpx.TimeoutException:
            # too slow, usually because Ollama unloaded the model: answer without it and load it meanwhile
            log.warning("LLM call timed out after %.0f s", TIMEOUT_S)
            threading.Thread(target=warm_up, daemon=True).start()
            return None
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            log.warning("LLM call failed (attempt %s): %s", attempt, exc)
    _state["down_until"] = _time.monotonic() + RETRY_AFTER_S
    return None


def warm_up() -> None:
    """Load the model into memory (the first load takes ~1 minute). Until it is loaded, `available()` is
    False, so patients get the classifier's answer at once instead of waiting."""
    if not enabled() or not _load_lock.acquire(blocking=False):
        return  # off, or already loading
    _state["loading"] = True
    try:
        r = httpx.post(f"{URL}/api/chat", timeout=180, json={
            "model": MODEL, "stream": False, "keep_alive": "30m", "options": {**OPTIONS, "num_predict": 1},
            "messages": [{"role": "system", "content": _system_prompt()}, {"role": "user", "content": "hello"}]})
        r.raise_for_status()
        _state["down_until"] = 0.0
    except httpx.HTTPError as exc:
        log.warning("LLM warm-up failed: %s", exc)
        _state["down_until"] = _time.monotonic() + RETRY_AFTER_S
    finally:
        _state["loading"] = False
        _load_lock.release()
