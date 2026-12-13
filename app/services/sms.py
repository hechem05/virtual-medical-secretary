"""Simulated SMS. Nothing is sent: messages go to the sms_outbox table, shown in the demo outbox."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.clinic import get_clinic
from app.core.i18n import fmt_datetime, norm_lang
from app.db.models import SmsOutbox

_T = {
    "confirmation": {
        "en": "{clinic}: appointment {ref} confirmed with {doctor} on {when}. Arrive 10 min early. To cancel or move: patient portal.",
        "fr": "{clinic} : RDV {ref} confirmé avec {doctor} le {when}. Arrivez 10 min avant. Annuler ou déplacer : espace patient.",
        "ar": "{clinic}: الموعد {ref} مأكد مع {doctor} نهار {when}. إيجا 10 دقايق قبل. باش تبطل ولا تبدل: فضاء المريض.",
        "arabizi": "{clinic}: rdv {ref} mconfirmi m3a {doctor} nhar {when}. Iji 10 dkayek 9bal. Bech tbatel wala tbadel: espace patient.",
    },
    "moved": {
        "en": "{clinic}: appointment {ref} moved to {when} with {doctor}.",
        "fr": "{clinic} : RDV {ref} déplacé au {when} avec {doctor}.",
        "ar": "{clinic}: الموعد {ref} تبدل لنهار {when} مع {doctor}.",
        "arabizi": "{clinic}: rdv {ref} tbadel l nhar {when} m3a {doctor}.",
    },
    "cancellation": {
        "en": "{clinic}: appointment {ref} on {when} has been cancelled.",
        "fr": "{clinic} : RDV {ref} du {when} annulé.",
        "ar": "{clinic}: الموعد {ref} متاع {when} تبطل.",
        "arabizi": "{clinic}: rdv {ref} mta3 {when} tbatel.",
    },
    "reminder": {
        "en": "{clinic}: reminder — appointment {ref} tomorrow, {when}, with {doctor}.",
        "fr": "{clinic} : rappel — RDV {ref} demain, {when}, avec {doctor}.",
        "ar": "{clinic}: تذكير — عندك موعد {ref} غدوة، {when}، مع {doctor}.",
        "arabizi": "{clinic}: tadhkir — 3andek rdv {ref} ghodwa, {when}, m3a {doctor}.",
    },
}


def queue(session: Session, phone: str | None, kind: str, text: str) -> None:
    if phone:
        session.add(SmsOutbox(phone=phone, kind=kind, text=text))


def appointment_sms(session: Session, phone: str | None, kind: str, lang: str | None, *, ref: str,
                    doctor: str, start) -> None:
    lang = norm_lang(lang)
    text = _T[kind][lang].format(clinic="Les Oliviers", ref=ref, doctor=doctor, when=fmt_datetime(start, lang))
    queue(session, phone, kind, text)


def clinic_name() -> str:
    return get_clinic().name
