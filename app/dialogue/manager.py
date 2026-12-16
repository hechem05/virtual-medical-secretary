"""Dialogue manager — a state machine with slot filling.

Turn order (every message):
  1. safety: emergency → SAMU 190 message, stop everything; medical question → hand to staff
     (and continue a booking already in progress);
  2. the current step of the conversation (choosing a slot, confirming, choosing who / which
     appointment) interprets short answers ("2", "yes", "loula", "Thursday instead");
  3. otherwise the intent decides (FAQ, book, move, cancel, list, human, ...).

Hard rules: nothing is booked, moved or cancelled without an explicit "yes" to a summary that spells
out the date in full; an ambiguous request triggers a question, never a guess.

``respond`` returns a ``Reply`` whose ``action`` is one of the labels used by the evaluation
(docs/EVAL_FORMAT.md): answer_faq, ask_missing_info, propose_slots, ask_confirmation, booked,
rescheduled, cancelled, list_appointments, escalated_medical, emergency, handoff_human, clarify,
goodbye, no_change (+ greeting).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from app.booking import engine
from app.booking import errors as E
from app.booking.slots import search
from app.core import clock
from app.core.clinic import get_clinic
from app.core.i18n import fmt_date, fmt_datetime, norm_lang
from app.db.base import Database, get_db
from app.db.models import User
from app.dialogue import faq
from app.dialogue.templates import t
from app.nlu import smalltalk
from app.nlu.entities import Entities, bare_ordinal
from app.nlu.lexicon import PhraseSet, msg_tokens
from app.nlu.pipeline import NLUResult
from app.nlu.safety import BOOKING_CUES

SPECIALTY_MENU = {1: "general", 2: "paediatrics", 3: "cardiology", 4: "dermatology", 5: "nursing"}

# Word lists that keep these paths working without the language model (it adds the same intents)
MORE_TIMES = PhraseSet([
    "another time", "other time", "other times", "another slot", "other slots", "other options", "anything else",
    "something else", "any other", "later", "earlier", "different time", "more times", "next ones",
    "autre heure", "autre creneau", "autres creneaux", "d autres", "un autre", "plus tard", "plus tot",
    "autre chose", "waket ekher", "wa9t ekher", "wakt ekher", "aw9at okhrin", "aw9at o5rin", "wa9t a5er",
    "ekher", "okhra", "o5ra", "o5rin", "وقت آخر", "وقت اخر", "اوقات اخرى", "أوقات أخرى", "وقت اخر", "غيرهم",
], max_gap=1, fuzzy=False)
CANT = PhraseSet([
    "i cant", "i can not", "cant make", "doesnt suit", "dont suit", "none of these", "none of them",
    "not good for me", "busy then", "je ne peux pas", "je peux pas", "aucun", "ca ne me convient pas",
    "pas possible", "ma najemch", "ma nnajemch", "ma ynasbounich", "ma ynasbnich", "mch ynasbni",
    "ما نجمش", "ما يناسبونيش", "ما يناسبنيش",
], max_gap=1, fuzzy=False)
MEDICAL_INTRO = PhraseSet([
    "medical question", "health question", "question for the doctor", "ask the doctor", "ask a doctor",
    "question medicale", "question pour le medecin", "demander au medecin", "so2el tebbi", "sou2el tebbi",
    "nes2el tbib", "nes2el el tbib", "سؤال طبي", "نسأل الطبيب", "نسال الطبيب",
], max_gap=2, fuzzy=False)
WANTS_TO_ASK = PhraseSet([
    "ask you a question", "ask you something", "have a question", "got a question", "can i ask",
    "une question", "vous demander", "te demander", "nes2lek", "n7eb nes2lek", "3andi so2el", "3andi sou2el",
    "عندي سؤال", "نحب نسألك", "نحب نسالك",
], max_gap=2, fuzzy=False)


@dataclass
class PersonRef:
    patient_id: int
    name: str
    relation: str  # self | child | other
    sex: str | None = None


@dataclass
class Ctx:
    user: User | None
    people: list[PersonRef]
    db: Database | None = None

    @property
    def me(self) -> PersonRef | None:
        return next((p for p in self.people if p.relation == "self"), None)

    @property
    def children(self) -> list[PersonRef]:
        return [p for p in self.people if p.relation != "self"]


@dataclass
class Reply:
    text: str
    action: str
    lang: str
    intent: str
    safety: str | None = None
    suggestions: list[str] = field(default_factory=list)
    tickets: list[tuple[str, str | None]] = field(default_factory=list)  # (kind, reason)
    data: dict = field(default_factory=dict)


def new_state(lang: str | None = None) -> dict:
    return {"lang": lang, "flow": None, "stage": None, "slots": {}, "proposals": [], "target": None,
            "pending": None, "misunderstood": 0}


# ======================================================================= helpers
def _reset_flow(state: dict) -> None:
    state.update(flow=None, stage=None, slots={}, proposals=[], target=None, pending=None)


def _when_slots(e: Entities) -> dict:
    out = {}
    if e.day:
        out["day"] = e.day.isoformat()
        out.pop("day_from", None)
    if e.day_from:
        out["day_from"], out["day_to"] = e.day_from.isoformat(), e.day_to.isoformat()
    if e.at_time:
        out["at_time"] = e.at_time.strftime("%H:%M")
    if e.part_of_day:
        out["part_of_day"] = e.part_of_day
    if e.not_before:
        out["not_before"] = e.not_before.strftime("%H:%M")
    if e.not_after:
        out["not_after"] = e.not_after.strftime("%H:%M")
    if e.earliest:
        out["earliest"] = True
    return out


def _merge_when(slots: dict, e: Entities) -> bool:
    """Update the 'when' part of the request. Returns True if anything changed."""
    new = _when_slots(e)
    if not new:
        return False
    if "day" in new or "day_from" in new:  # a new day replaces the old day/range and its time
        for k in ("day", "day_from", "day_to", "at_time", "part_of_day", "not_before", "not_after", "earliest"):
            slots.pop(k, None)
    elif "at_time" in new:
        slots.pop("part_of_day", None)
    elif "part_of_day" in new:
        slots.pop("at_time", None)
    slots.update(new)
    return True


def _merge_what(slots: dict, e: Entities) -> bool:
    changed = False
    clinic = get_clinic()
    if e.provider_key:
        slots["provider_key"] = e.provider_key
        slots["specialty"] = clinic.providers[e.provider_key].specialty
        changed = True
    elif e.specialty and e.specialty != slots.get("specialty"):
        slots["specialty"] = e.specialty
        slots.pop("provider_key", None)
        changed = True
    if e.service:
        slots["service"] = e.service
        changed = True
    if e.for_child:
        slots["for_child"] = True
        if e.child_sex:
            slots["child_sex"] = e.child_sex
        changed = True
    return changed


def _service_for(slots: dict) -> str:
    sp = slots.get("specialty")
    svc = slots.get("service")
    clinic = get_clinic()
    if svc and (not sp or sp in clinic.services[svc].specialties):
        return svc
    if sp == "nursing":
        return "blood_sample"
    return "consultation"


def _slot_line(i: int, provider_key: str, start: datetime, lang: str) -> str:
    p = get_clinic().providers[provider_key]
    return f"{i}. {fmt_datetime(start, lang)} — {faq.doctor_name(p, lang)}"


def _appt_line(a: engine.AppointmentInfo, lang: str, i: int | None = None) -> str:
    c = get_clinic()
    prefix = f"{i}. " if i is not None else "• "
    return (f"{prefix}{fmt_datetime(a.start, lang)} — {faq.service_name(c, a.service_code, lang)}, "
            f"{faq.doctor_name(c.providers[a.provider_key], lang)} — {a.patient_name} ({a.ref})")


def _reply(state: dict, text: str, action: str, nlu: NLUResult, **kw) -> Reply:
    return Reply(text=text, action=action, lang=state["lang"], intent=nlu.intent, safety=nlu.safety, **kw)


def _err_reason(exc: E.BookingError, lang: str) -> str:
    labels = {
        "too_soon": {"en": "too soon or in the past", "fr": "trop tôt ou déjà passé", "ar": "قريب برشا ولا فات",
                     "arabizi": "9rib barcha wala fet"},
        "beyond_window": {"en": "more than 60 days ahead", "fr": "plus de 60 jours à l'avance",
                          "ar": "أكثر من 60 يوم لقدام", "arabizi": "akther men 60 nhar l 9odem"},
        "closed": {"en": "the clinic or doctor is not available then", "fr": "le centre ou le médecin n'est pas disponible",
                   "ar": "المركز ولا الطبيب موش متوفر في الوقت هذا", "arabizi": "el centre wala el tbib mouch disponible"},
        "provider_absent": {"en": "the doctor is absent", "fr": "le médecin est absent", "ar": "الطبيب غايب",
                            "arabizi": "el tbib ghayeb"},
        "patient_busy": {"en": "you already have an appointment at that time",
                         "fr": "vous avez déjà un rendez-vous à cette heure", "ar": "عندك ديجا موعد في الوقت هذا",
                         "arabizi": "3andek déjà rdv fel wa9t hedha"},
        "service_not_offered": {"en": "this doctor doesn't do that kind of appointment",
                                "fr": "ce médecin ne fait pas ce type de rendez-vous",
                                "ar": "الطبيب هذا ما يعملش النوع هذا", "arabizi": "el tbib hedha ma ya3melch hedha"},
    }
    return labels.get(exc.code, {}).get(lang) or exc.code


# ======================================================================= booking flow
def _start_booking(state: dict, nlu: NLUResult, ctx: Ctx, prefix: str = "") -> Reply:
    _reset_flow(state)
    state["flow"] = "book"
    _merge_what(state["slots"], nlu.entities)
    _merge_when(state["slots"], nlu.entities)
    return _advance_booking(state, nlu, ctx, prefix)


def _advance_booking(state: dict, nlu: NLUResult, ctx: Ctx, prefix: str = "") -> Reply:
    lang, slots = state["lang"], state["slots"]
    if ctx.user is None:
        _reset_flow(state)
        return _reply(state, prefix + t("login_required", lang), "ask_missing_info", nlu)
    # 1. what kind of appointment
    if not slots.get("specialty"):
        if slots.get("for_child"):
            slots["specialty"] = "paediatrics"
        else:
            state["stage"] = "ask_specialty"
            return _reply(state, prefix + t("ask_specialty", lang), "ask_missing_info", nlu,
                          suggestions=["1", "2", "3", "4", "5"])
    # 2. for whom
    if not slots.get("patient_id"):
        wants_child = slots.get("for_child") or slots["specialty"] == "paediatrics"
        if wants_child:
            kids = ctx.children
            if not kids:
                _reset_flow(state)
                return _reply(state, prefix + t("need_child", lang), "ask_missing_info", nlu)
            # "mon fils" when the only child on file is a daughter: ask, never assume
            matching = [k for k in kids if not slots.get("child_sex") or not k.sex or k.sex == slots["child_sex"]]
            if len(kids) == 1 and matching:
                slots["patient_id"] = kids[0].patient_id
            else:
                state["stage"] = "ask_patient"
                opts = "\n".join(f"{i}. {k.name}" for i, k in enumerate(kids, 1))
                return _reply(state, prefix + t("ask_patient", lang, options=opts), "ask_missing_info", nlu,
                              suggestions=[str(i) for i in range(1, len(kids) + 1)])
        else:
            slots["patient_id"] = ctx.me.patient_id
    # 3. find times
    return _propose(state, nlu, ctx, prefix)


def _search_args(slots: dict) -> dict:
    args: dict = {}
    if slots.get("day"):
        d = date.fromisoformat(slots["day"])
        args["from_day"], args["to_day"] = d, d
    elif slots.get("day_from"):
        args["from_day"], args["to_day"] = date.fromisoformat(slots["day_from"]), date.fromisoformat(slots["day_to"])
    if slots.get("part_of_day"):
        args["part_of_day"] = slots["part_of_day"]
    if slots.get("not_before"):
        args["not_before"] = time.fromisoformat(slots["not_before"])
    if slots.get("not_after"):
        args["not_after"] = time.fromisoformat(slots["not_after"])
    return args


def _providers(slots: dict) -> list[str] | None:
    if slots.get("provider_key"):
        return [slots["provider_key"]]
    clinic = get_clinic()
    sp = slots.get("specialty")
    return [p.key for p in clinic.providers.values() if p.specialty == sp] if sp else None


def _more_times(state: dict, nlu: NLUResult, ctx: Ctx) -> Reply:
    """"Another time?" / "fama wa9t ekher?" — the next free times after the ones already shown."""
    lang, slots = state["lang"], state["slots"]
    shown = {(p["provider_key"], p["start"]) for p in state.get("shown", [])}
    db = ctx.db or get_db()
    clinic = get_clinic()
    with db.session() as s:
        found = search(s, clinic, _service_for(slots), provider_keys=_providers(slots),
                       patient_id=slots.get("patient_id"), limit=len(shown) + 3, **_search_args(slots))
        found = [x for x in found if (x.provider_key, x.start.isoformat()) not in shown][:3]
        if not found and _search_args(slots):  # nothing more that day: look at the following days
            last = max((datetime.fromisoformat(st) for _, st in shown), default=None)
            widened = {k: v for k, v in _search_args(slots).items() if k not in ("from_day", "to_day")}
            more = search(s, clinic, _service_for(slots), provider_keys=_providers(slots),
                          patient_id=slots.get("patient_id"), limit=len(shown) + 3,
                          from_day=(last.date() if last else None), **widened)
            found = [x for x in more if (x.provider_key, x.start.isoformat()) not in shown][:3]
    if not found:
        state["stage"] = "ask_when"
        return _reply(state, t("no_more_times", lang), "ask_missing_info", nlu)
    state["proposals"] = [{"provider_key": x.provider_key, "start": x.start.isoformat()} for x in found]
    state["shown"] = state.get("shown", []) + state["proposals"]
    state["stage"] = "choose_slot"
    options = "\n".join(_slot_line(i, x.provider_key, x.start, lang) for i, x in enumerate(found, 1))
    return _reply(state, t("more_times", lang, options=options), "propose_slots", nlu,
                  suggestions=[str(i) for i in range(1, len(found) + 1)], data={"proposals": state["proposals"]})


def _propose(state: dict, nlu: NLUResult, ctx: Ctx, prefix: str = "", exclude_ref: str | None = None) -> Reply:
    lang, slots = state["lang"], state["slots"]
    db = ctx.db or get_db()
    clinic = get_clinic()
    service = _service_for(slots)
    slots["service"] = service
    providers = _providers(slots)
    patient_id = slots.get("patient_id")
    notes: list[str] = []
    with db.session() as s:
        # exact time requested → book that if free
        if slots.get("at_time") and (slots.get("day")):
            d, tm = date.fromisoformat(slots["day"]), time.fromisoformat(slots["at_time"])
            exact = search(s, clinic, service, provider_keys=providers, from_day=d, to_day=d, not_before=tm,
                           not_after=tm, patient_id=patient_id, limit=1)
            if exact and exact[0].start.time() == tm:
                return _ask_confirm(state, nlu, ctx, exact[0].provider_key, exact[0].start, prefix)
            notes.append(t("requested_unavailable", lang,
                           when=fmt_datetime(datetime.combine(d, tm), lang)))
        args = _search_args(slots)
        if "at_time" in slots and "day" in slots:
            # around the requested time on that day first, else later days
            args.pop("not_before", None)
        found = search(s, clinic, service, provider_keys=providers, patient_id=patient_id, limit=3, **args)
        if not found and slots.get("day"):
            d = date.fromisoformat(slots["day"])
            if not clinic.clinic_hours(d):
                hol = clinic.holiday(d)
                hol_txt = f" ({hol.names['en' if lang == 'en' else 'ar' if lang == 'ar' else 'fr']})" if hol else ""
                notes.append(t("closed_day", lang, day=fmt_date(d, lang), holiday=hol_txt))
            elif not notes:
                notes.append(t("requested_unavailable", lang, when=fmt_date(d, lang)))
            widened = {k: v for k, v in args.items() if k not in ("from_day", "to_day")}
            found = search(s, clinic, service, provider_keys=providers, patient_id=patient_id, limit=3,
                           from_day=d, **widened)
            if not found:
                found = search(s, clinic, service, provider_keys=providers, patient_id=patient_id, limit=3, from_day=d)
        elif not found and args:
            notes.append(t("requested_unavailable", lang, when="—"))
            found = search(s, clinic, service, provider_keys=providers, patient_id=patient_id, limit=3)
    if not found:
        state["stage"] = "no_slots"
        return _reply(state, prefix + "\n".join(notes + [t("no_slots", lang)]), "propose_slots", nlu)
    state["proposals"] = [{"provider_key": x.provider_key, "start": x.start.isoformat()} for x in found]
    state["shown"] = list(state["proposals"])  # a new search: "another time?" starts after these
    state["stage"] = "choose_slot"
    options = "\n".join(_slot_line(i, x.provider_key, x.start, lang) for i, x in enumerate(found, 1))
    qualifier = ""
    if slots.get("provider_key"):
        qualifier = f" ({faq.doctor_name(clinic.providers[slots['provider_key']], lang)})"
    elif slots.get("specialty"):
        qualifier = f" ({faq.specialty_name(clinic, slots['specialty'], lang)})"
    text = prefix + "\n".join(notes + [t("proposals", lang, qualifier=qualifier, options=options)])
    return _reply(state, text, "propose_slots", nlu, suggestions=[str(i) for i in range(1, len(found) + 1)],
                  data={"proposals": state["proposals"]})


def _person_name(ctx: Ctx, patient_id: int) -> str:
    return next((p.name for p in ctx.people if p.patient_id == patient_id), "")


def _ask_confirm(state: dict, nlu: NLUResult, ctx: Ctx, provider_key: str, start: datetime, prefix: str = "") -> Reply:
    lang, slots = state["lang"], state["slots"]
    if state["flow"] == "book" and not slots.get("patient_id"):
        return _advance_booking(state, nlu, ctx, prefix)  # never confirm a booking without knowing for whom
    clinic = get_clinic()
    p = clinic.providers[provider_key]
    service = slots["service"]
    if state["flow"] == "move":
        a = state["target"]
        state["pending"] = {"op": "move", "ref": a["ref"], "provider_key": provider_key, "start": start.isoformat()}
        state["stage"] = "confirm"
        text = t("confirm_move", lang, ref=a["ref"], service=faq.service_name(clinic, a["service_code"], lang),
                 doctor=faq.doctor_name(p, lang), old=fmt_datetime(datetime.fromisoformat(a["start"]), lang),
                 new=fmt_datetime(start, lang))
        return _reply(state, prefix + text, "ask_confirmation", nlu, suggestions=["yes", "no"])
    state["pending"] = {"op": "book", "provider_key": provider_key, "start": start.isoformat(), "service": service,
                        "patient_id": slots["patient_id"]}
    state["stage"] = "confirm"
    text = t("confirm_book", lang, service=faq.service_name(clinic, service, lang), doctor=faq.doctor_name(p, lang),
             when=fmt_datetime(start, lang), patient=_person_name(ctx, slots["patient_id"]),
             fee=clinic.services[service].fee_for(p))
    return _reply(state, prefix + text, "ask_confirmation", nlu, suggestions=["yes", "no"])


def _execute(state: dict, nlu: NLUResult, ctx: Ctx) -> Reply:
    lang, pending = state["lang"], state["pending"]
    clinic = get_clinic()
    db = ctx.db or get_db()
    start = datetime.fromisoformat(pending["start"])
    try:
        if pending["op"] == "book":
            a = engine.book(patient_id=pending["patient_id"], provider_key=pending["provider_key"],
                            service_code=pending["service"], start=start, actor=ctx.user, channel="chat", db=db)
            svc = clinic.services[a.service_code]
            extra = ""
            if svc.instructions:
                extra = "\n" + svc.instructions[lang if lang in svc.instructions else "fr" if lang != "ar" else "ar"]
            text = t("booked", lang, ref=a.ref, service=faq.service_name(clinic, a.service_code, lang),
                     doctor=faq.doctor_name(clinic.providers[a.provider_key], lang), when=fmt_datetime(a.start, lang),
                     extra=extra)
            _reset_flow(state)
            return _reply(state, text + "\n" + t("anything_else", lang), "booked", nlu, data={"ref": a.ref})
        if pending["op"] == "move":
            a = engine.reschedule(ref=pending["ref"], new_start=start, new_provider_key=pending["provider_key"],
                                  actor=ctx.user, channel="chat", db=db)
            text = t("moved", lang, ref=a.ref, when=fmt_datetime(a.start, lang),
                     doctor=faq.doctor_name(clinic.providers[a.provider_key], lang))
            _reset_flow(state)
            return _reply(state, text + "\n" + t("anything_else", lang), "rescheduled", nlu, data={"ref": a.ref})
        if pending["op"] == "cancel":
            a = engine.cancel(ref=pending["ref"], actor=ctx.user, channel="chat", db=db)
            _reset_flow(state)
            return _reply(state, t("cancelled", lang, ref=a.ref), "cancelled", nlu, data={"ref": a.ref})
    except E.SlotTaken:
        state["pending"] = None
        return _propose(state, nlu, ctx, prefix=t("slot_taken", lang) + "\n")
    except E.TooManyAppointments:
        _reset_flow(state)
        return _reply(state, t("too_many", lang), "no_change", nlu)
    except E.TooLateToChange:
        _reset_flow(state)
        return _reply(state, t("too_late_to_change", lang), "no_change", nlu)
    except E.NotFound:
        _reset_flow(state)
        return _reply(state, t("ref_not_found", lang), "no_change", nlu)
    except E.BookingError as exc:
        state["pending"] = None
        return _propose(state, nlu, ctx, prefix=t("booking_failed", lang, reason=_err_reason(exc, lang)) + "\n")
    raise AssertionError(pending)


# ======================================================================= existing appointments
def _upcoming(ctx: Ctx) -> list[engine.AppointmentInfo]:
    if ctx.user is None:
        return []
    return [a for a in engine.upcoming_for_account(ctx.user.id, db=ctx.db) if a.status == "booked"]


def _pick_existing(state: dict, nlu: NLUResult, ctx: Ctx, op: str) -> Reply:
    lang = state["lang"]
    if ctx.user is None:
        return _reply(state, t("login_required", lang), "ask_missing_info", nlu)
    appts = _upcoming(ctx)
    e = nlu.entities
    target = None
    if e.refs:
        target = next((a for a in appts if a.ref == e.refs[0]), None)
        if target is None:
            _reset_flow(state)
            return _reply(state, t("ref_not_found", lang), "no_change", nlu)
    if not appts:
        _reset_flow(state)
        return _reply(state, t("no_appointments", lang), "no_change", nlu)
    if target is None and len(appts) == 1:
        target = appts[0]
    if target is None:
        # narrow down by what the patient said (day, doctor, child, specialty)
        cands = appts
        which_day = e.from_day or e.day  # no match on that day -> keep every candidate
        if which_day:
            cands = [a for a in cands if a.start.date() == which_day] or cands
        if e.provider_key:
            cands = [a for a in cands if a.provider_key == e.provider_key] or cands
        elif e.specialty:
            cands = [a for a in cands if a.specialty == e.specialty] or cands
        if e.for_child:
            kid_ids = {p.patient_id for p in ctx.children}
            cands = [a for a in cands if a.patient_id in kid_ids] or cands
        if len(cands) == 1:
            target = cands[0]
        else:
            state.update(flow=op, stage="choose_appt", proposals=[a.ref for a in cands])
            items = "\n".join(_appt_line(a, lang, i) for i, a in enumerate(cands, 1))
            return _reply(state, t("choose_appointment", lang, items=items), "ask_missing_info", nlu,
                          suggestions=[str(i) for i in range(1, len(cands) + 1)])
    return _with_target(state, nlu, ctx, op, target)


def _with_target(state: dict, nlu: NLUResult, ctx: Ctx, op: str, a: engine.AppointmentInfo) -> Reply:
    lang = state["lang"]
    clinic = get_clinic()
    deadline = timedelta(hours=clinic.policies["cancel_deadline_hours"])
    if not engine.is_staff(ctx.user) and a.start - clock.now() < deadline:
        _reset_flow(state)
        return _reply(state, t("too_late_to_change", lang), "no_change", nlu)
    state["flow"] = op
    state["target"] = {"ref": a.ref, "service_code": a.service_code, "provider_key": a.provider_key,
                       "start": a.start.isoformat(), "patient_id": a.patient_id}
    if op == "cancel":
        state["pending"] = {"op": "cancel", "ref": a.ref, "start": a.start.isoformat()}
        state["stage"] = "confirm"
        text = t("confirm_cancel", lang, ref=a.ref, service=faq.service_name(clinic, a.service_code, lang),
                 doctor=faq.doctor_name(clinic.providers[a.provider_key], lang), when=fmt_datetime(a.start, lang),
                 patient=a.patient_name)
        return _reply(state, text, "ask_confirmation", nlu, suggestions=["yes", "no"])
    # move: same doctor by default (the patient can name another one)
    state["slots"] = {"provider_key": a.provider_key, "specialty": a.specialty, "service": a.service_code,
                      "patient_id": a.patient_id}
    if _merge_when(state["slots"], nlu.entities):
        return _propose(state, nlu, ctx)
    state["stage"] = "ask_when"
    return _reply(state, t("ask_new_time", lang, item=_appt_line(a, lang)), "ask_missing_info", nlu)


# ======================================================================= main entry
def respond(state: dict, nlu: NLUResult, ctx: Ctx) -> Reply:
    state.setdefault("misunderstood", 0)
    # A one- or two-word answer ("oui", "ok", "2", "merci") says little about the language: keep the
    # conversation's language instead of switching ("ey" → "oui" from a button must not flip to French).
    short = len(nlu.text.split()) <= 2 and (nlu.intent in ("yes", "no", "greeting", "goodbye")
                                            or bare_ordinal(nlu.text) is not None)
    if not (short and state.get("lang")):
        state["lang"] = nlu.lang
    lang = state["lang"]
    e = nlu.entities

    # 1. safety ------------------------------------------------------------------------------
    if nlu.safety == "emergency":
        _reset_flow(state)
        return _reply(state, t("emergency", lang), "emergency", nlu, tickets=[("emergency", nlu.safety_reason)])
    if nlu.safety == "medical":
        text = t("medical_escalated", lang)
        tickets = [("medical", nlu.safety_reason)]
        wants_booking = bool(BOOKING_CUES.match(msg_tokens(nlu.text))) and not state.get("flow")
        if state.get("flow") and state.get("stage"):
            follow = _reprompt(state, nlu, ctx)
            return _reply(state, text + "\n\n" + follow.text, "escalated_medical", nlu, tickets=tickets,
                          suggestions=follow.suggestions, data=follow.data)
        if wants_booking and ctx.user is not None:
            follow = _start_booking(state, nlu, ctx)
            return _reply(state, text + "\n\n" + follow.text, "escalated_medical", nlu, tickets=tickets,
                          suggestions=follow.suggestions, data=follow.data)
        state["stage"] = "offer_booking"
        state["flow"] = None
        return _reply(state, text + "\n" + t("offer_booking_after_medical", lang), "escalated_medical", nlu,
                      tickets=tickets, suggestions=["yes", "no"])

    # 2. the current step interprets short answers ---------------------------------------------
    stage = state.get("stage")
    if stage:
        r = _handle_stage(state, nlu, ctx, stage)
        if r is not None:
            state["misunderstood"] = 0
            return r

    # 3. intent --------------------------------------------------------------------------------
    return _handle_intent(state, nlu, ctx)


def _yes(nlu: NLUResult) -> bool:
    """Agreement — also "Oui, annulez-le svp", "إي، أكد الموعد", "Yes, book it" (opens with yes, no "no")."""
    return nlu.intent == "yes" or smalltalk.is_yes(nlu.text) or smalltalk.starts_yes(nlu.text)


def _no(nlu: NLUResult) -> bool:
    return nlu.intent == "no" or smalltalk.is_no(nlu.text) or smalltalk.starts_no(nlu.text)


_AVAILABILITY = ("available", "availability", "free time", "another time", "other time", "slot", "creneau",
                 "dispo", "disponible", "autre heure", "autre jour", "wa9t", "وقت", "فارغ")


def _asks_for_times(nlu: NLUResult) -> bool:
    """"Could you show me an available time instead?" during a booking = show slots, not opening hours."""
    low = nlu.text.lower().replace("é", "e")
    return any(w in low for w in _AVAILABILITY)


def _refines_booking(nlu: NLUResult) -> bool:
    """A message that names a doctor / specialty / service, or asks for free times, while choosing a slot
    refines the request ("Avec Dr Ben Salah, s il y a une place") — even if it reads like an FAQ."""
    e = nlu.entities
    return bool(e.provider_key or e.specialty or e.service or _when_slots(e) or _asks_for_times(nlu)) \
        and nlu.intent in ("doctors", "services", "hours", "book", "unknown", "yes", "prices")


def _ordinal(nlu: NLUResult) -> int | None:
    return bare_ordinal(nlu.text) or nlu.entities.ordinal


def _handle_stage(state: dict, nlu: NLUResult, ctx: Ctx, stage: str) -> Reply | None:
    lang, e = state["lang"], nlu.entities
    switching = nlu.intent in ("cancel", "reschedule", "my_appointments", "human") and nlu.confidence >= 0.6 \
        and not (state["flow"] == "move" and nlu.intent == "reschedule") \
        and not (state["flow"] == "cancel" and nlu.intent == "cancel")

    if stage == "confirm":
        if _yes(nlu):
            return _execute(state, nlu, ctx)
        if _no(nlu) and not _when_slots(e):
            _reset_flow(state)
            return _reply(state, t("not_changed", lang) + "\n" + t("anything_else", lang), "no_change", nlu)
        if state["flow"] in ("book", "move") and (_when_slots(e) or e.provider_key or e.specialty):
            # change of mind: "no, Thursday instead"
            state["pending"] = None
            _merge_what(state["slots"], e) if state["flow"] == "book" else None
            _merge_when(state["slots"], e)
            return _propose(state, nlu, ctx)
        if switching or nlu.intent in ("book",) or nlu.intent in faq.FAQ_INTENTS:
            return None
        return _reply(state, t("yes_or_no", lang), "clarify", nlu, suggestions=["yes", "no"])

    if stage == "choose_slot":
        props = state["proposals"]
        k = _ordinal(nlu)
        if k is not None and props:
            idx = len(props) - 1 if k == -1 else k - 1
            if 0 <= idx < len(props):
                p = props[idx]
                return _ask_confirm(state, nlu, ctx, p["provider_key"], datetime.fromisoformat(p["start"]))
        if e.at_time and not e.day:
            for p in props:
                st = datetime.fromisoformat(p["start"])
                if st.time() == e.at_time:
                    return _ask_confirm(state, nlu, ctx, p["provider_key"], st)
        if _yes(nlu) and len(props) == 1:
            p = props[0]
            return _ask_confirm(state, nlu, ctx, p["provider_key"], datetime.fromisoformat(p["start"]))
        if _yes(nlu) and len(props) > 1 and not _when_slots(e):
            follow = _reprompt(state, nlu, ctx)
            return _reply(state, t("which_one", lang) + "\n" + follow.text, "propose_slots", nlu,
                          suggestions=follow.suggestions)
        new_info = bool(_when_slots(e) or e.provider_key or e.specialty or e.service)
        if not new_info and (nlu.intent == "more_options" or MORE_TIMES.match(msg_tokens(nlu.text))):
            return _more_times(state, nlu, ctx)
        if not new_info and (nlu.intent == "cant" or CANT.match(msg_tokens(nlu.text))):
            state["stage"] = "ask_when"
            return _reply(state, t("which_time_suits", lang), "ask_missing_info", nlu)
        if not new_info and nlu.intent == "book":  # "I want an appointment" while the times are on screen
            return _reprompt(state, nlu, ctx)
        if _refines_booking(nlu) and not switching:
            if state["flow"] == "book":
                _merge_what(state["slots"], e)
            _merge_when(state["slots"], e)
            return _propose(state, nlu, ctx)
        if switching or nlu.intent in faq.FAQ_INTENTS and not _when_slots(e):
            return None
        if _when_slots(e) or e.provider_key or e.specialty:
            if state["flow"] == "book":
                _merge_what(state["slots"], e)
            _merge_when(state["slots"], e)
            return _propose(state, nlu, ctx)
        if _no(nlu):
            state["stage"] = "ask_when"
            return _reply(state, t("which_time_suits", lang), "ask_missing_info", nlu)
        return None

    if stage == "await_medical":
        # the patient was invited to write their medical question: this message is it
        state["stage"] = None
        if _no(nlu) or nlu.intent in ("goodbye",):
            return _reply(state, t("anything_else", lang), "no_change", nlu)
        if switching or (nlu.intent in ("book", "reschedule", "cancel", "my_appointments")
                         and nlu.confidence >= 0.8 and len(nlu.text.split()) <= 6):
            return None
        state["stage"] = "offer_booking"
        return _reply(state, t("medical_escalated", lang) + "\n" + t("offer_booking_after_medical", lang),
                      "escalated_medical", nlu, tickets=[("medical", "patient asked a medical question")],
                      suggestions=["yes", "no"])

    if stage == "ask_when":
        if _when_slots(e) or e.provider_key:
            if state["flow"] == "book":
                _merge_what(state["slots"], e)
            _merge_when(state["slots"], e)
            return _propose(state, nlu, ctx)
        if _no(nlu):
            _reset_flow(state)
            return _reply(state, t("not_changed", lang) + "\n" + t("anything_else", lang), "no_change", nlu)
        return None

    if stage == "ask_specialty":
        k = _ordinal(nlu) or (int(nlu.text.strip()) if nlu.text.strip() in ("4", "5") else None)
        if k in SPECIALTY_MENU:
            state["slots"]["specialty"] = SPECIALTY_MENU[k]
            return _advance_booking(state, nlu, ctx)
        if e.specialty or e.provider_key or e.service or e.for_child:
            _merge_what(state["slots"], e)
            _merge_when(state["slots"], e)
            return _advance_booking(state, nlu, ctx)
        return None

    if stage == "ask_patient":
        kids = ctx.children
        k = _ordinal(nlu)
        chosen = None
        if k is not None and 1 <= k <= len(kids):
            chosen = kids[k - 1]
        else:
            low = nlu.text.lower()
            chosen = next((c for c in kids if c.name.split()[0].lower() in low), None)
        if chosen is None and len(kids) == 1 and not _no(nlu) and not switching:
            chosen = kids[0]  # one child on file and the parent did not say "no": it is that child
        if chosen:
            state["slots"]["patient_id"] = chosen.patient_id
            _merge_when(state["slots"], e)
            return _advance_booking(state, nlu, ctx)
        if _when_slots(e) and not switching:
            # "Il a 6 ans, mardi matin": keep the time, still ask which child
            _merge_when(state["slots"], e)
            return _advance_booking(state, nlu, ctx)
        return None

    if stage == "choose_appt":
        refs = state["proposals"]
        k = _ordinal(nlu)
        ref = e.refs[0] if e.refs else (refs[k - 1] if k and 1 <= k <= len(refs) else None)
        if ref:
            a = next((x for x in _upcoming(ctx) if x.ref == ref), None)
            if a:
                return _with_target(state, nlu, ctx, state["flow"], a)
        if e.day:
            matches = [x for x in _upcoming(ctx) if x.ref in refs and x.start.date() == e.day]
            if len(matches) == 1:
                return _with_target(state, nlu, ctx, state["flow"], matches[0])
        return None

    if stage == "offer_booking":
        state["stage"] = None
        if _yes(nlu):
            return _start_booking(state, nlu, ctx)
        if _no(nlu):
            return _reply(state, t("anything_else", lang), "no_change", nlu)
        return None

    if stage == "offer_human":
        state["stage"] = None
        if _yes(nlu):
            state["misunderstood"] = 0
            return _reply(state, t("handoff", lang), "handoff_human", nlu, tickets=[("human", None)])
        if _no(nlu):
            return _reply(state, t("anything_else", lang), "no_change", nlu)
        return None

    if stage == "no_slots":
        if _yes(nlu) or nlu.intent == "human":
            _reset_flow(state)
            return _reply(state, t("handoff", lang), "handoff_human", nlu, tickets=[("human", None)])
        if e.provider_key or e.specialty or _when_slots(e):
            _merge_what(state["slots"], e)
            _merge_when(state["slots"], e)
            return _propose(state, nlu, ctx)
        return None
    return None


def _reprompt(state: dict, nlu: NLUResult, ctx: Ctx) -> Reply:
    """Repeat the question of the current step (after an interruption such as a FAQ answer)."""
    stage, lang = state.get("stage"), state["lang"]
    if stage == "choose_slot" and state["proposals"]:
        opts = "\n".join(_slot_line(i, p["provider_key"], datetime.fromisoformat(p["start"]), lang)
                         for i, p in enumerate(state["proposals"], 1))
        return _reply(state, t("proposals", lang, qualifier="", options=opts), "propose_slots", nlu,
                      suggestions=[str(i) for i in range(1, len(state["proposals"]) + 1)])
    if stage == "confirm" and state.get("pending"):
        p = state["pending"]
        if p["op"] == "cancel":
            a = next((x for x in _upcoming(ctx) if x.ref == p["ref"]), None)
            if a:
                return _with_target(state, nlu, ctx, "cancel", a)
        else:
            return _ask_confirm(state, nlu, ctx, p["provider_key"], datetime.fromisoformat(p["start"]))
    if stage == "ask_specialty":
        return _reply(state, t("ask_specialty", lang), "ask_missing_info", nlu, suggestions=["1", "2", "3", "4", "5"])
    if stage in ("ask_when",) and state.get("target"):
        a = next((x for x in _upcoming(ctx) if x.ref == state["target"]["ref"]), None)
        if a:
            return _reply(state, t("ask_new_time", lang, item=_appt_line(a, lang)), "ask_missing_info", nlu)
    if state.get("flow") == "book":
        return _advance_booking(state, nlu, ctx)
    return _reply(state, t("anything_else", lang), "clarify", nlu)


def _handle_intent(state: dict, nlu: NLUResult, ctx: Ctx) -> Reply:
    lang, e, intent = state["lang"], nlu.entities, nlu.intent
    in_flow = bool(state.get("flow") and state.get("stage"))
    toks = msg_tokens(nlu.text)

    # "I have a medical question" (the question itself is not written yet): invite it, the next message
    # becomes the ticket for the doctors
    if intent == "medical_intro" or MEDICAL_INTRO.match(toks):
        state["misunderstood"] = 0
        _reset_flow(state)
        state["stage"] = "await_medical"
        return _reply(state, t("medical_invite", lang), "ask_missing_info", nlu)

    # "I want to ask you something" / "j'ai une question"
    if intent == "wants_to_ask" or (WANTS_TO_ASK.match(toks) and intent in ("unknown", "out_of_scope",
                                                                             "about_assistant")):
        state["misunderstood"] = 0
        if in_flow:
            follow = _reprompt(state, nlu, ctx)
            return _reply(state, t("go_ahead", lang) + "\n\n" + follow.text, "clarify", nlu,
                          suggestions=follow.suggestions)
        return _reply(state, t("go_ahead", lang), "clarify", nlu)

    if intent in faq.FAQ_INTENTS:
        state["misunderstood"] = 0
        text = faq.answer(intent, e, lang)
        if in_flow:
            follow = _reprompt(state, nlu, ctx)
            return _reply(state, text + "\n\n" + follow.text, "answer_faq", nlu, suggestions=follow.suggestions)
        return _reply(state, text + "\n\n" + t("anything_else", lang), "answer_faq", nlu)

    wants = any(w in nlu.text.lower() for w in ("rdv", "rendez", "appointment", "book", "n7eb", "nheb", "نحب",
                                                "موعد", "je veux", "voudrais", "i want", "i need", "besoin"))
    if intent == "book" or (intent == "unknown" and (e.specialty or e.service or e.provider_key) and wants
                            and not in_flow):
        state["misunderstood"] = 0
        return _start_booking(state, nlu, ctx)

    if intent in ("reschedule", "cancel"):
        state["misunderstood"] = 0
        _reset_flow(state)
        return _pick_existing(state, nlu, ctx, "move" if intent == "reschedule" else "cancel")

    if intent == "my_appointments":
        state["misunderstood"] = 0
        if ctx.user is None:
            return _reply(state, t("login_required", lang), "list_appointments", nlu)
        appts = _upcoming(ctx)
        if not appts:
            return _reply(state, t("no_appointments", lang), "list_appointments", nlu)
        items = "\n".join(_appt_line(a, lang) for a in appts)
        return _reply(state, t("list_appointments", lang, items=items) + "\n\n" + t("anything_else", lang),
                      "list_appointments", nlu)

    if intent == "human":
        state["misunderstood"] = 0
        _reset_flow(state)
        return _reply(state, t("handoff", lang), "handoff_human", nlu, tickets=[("human", None)])

    if intent == "greeting":
        if in_flow:
            follow = _reprompt(state, nlu, ctx)
            return _reply(state, t("hello_again", lang) + "\n" + follow.text, follow.action, nlu,
                          suggestions=follow.suggestions)
        return _reply(state, t("greet", lang), "greeting", nlu)

    if intent == "about_assistant":  # "tahki arbi?", "tu me comprends ?", "who are you?"
        state["misunderstood"] = 0
        if in_flow:
            follow = _reprompt(state, nlu, ctx)
            return _reply(state, t("about_me", lang) + "\n\n" + follow.text, "answer_faq", nlu,
                          suggestions=follow.suggestions)
        return _reply(state, t("about_me", lang) + "\n\n" + t("anything_else", lang), "answer_faq", nlu)

    if intent == "goodbye":
        _reset_flow(state)
        state["misunderstood"] = 0
        return _reply(state, t("goodbye", lang), "goodbye", nlu)

    # when / doctor details without a clear intent, while a booking is going on
    if in_flow and state["flow"] in ("book", "move") and (_when_slots(e) or e.provider_key or e.specialty):
        if state["flow"] == "book":
            _merge_what(state["slots"], e)
        _merge_when(state["slots"], e)
        return _propose(state, nlu, ctx)

    # yes / no / out of scope / unknown
    state["misunderstood"] = state.get("misunderstood", 0) + 1
    if state["misunderstood"] >= 2:
        state["misunderstood"] = 0
        _reset_flow(state)
        state["stage"] = "offer_human"
        return _reply(state, t("offer_human", lang), "clarify", nlu, suggestions=["yes", "no"])
    if intent == "out_of_scope":
        text = t("out_of_scope", lang)
    else:
        text = t("clarify", lang)
    if in_flow:
        follow = _reprompt(state, nlu, ctx)
        return _reply(state, text + "\n\n" + follow.text, "clarify", nlu, suggestions=follow.suggestions)
    return _reply(state, text, "clarify", nlu)
