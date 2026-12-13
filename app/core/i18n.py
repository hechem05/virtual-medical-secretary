"""Language codes and date/time formatting for EN / FR / Tunisian Arabic (script) / Arabizi."""
from __future__ import annotations

from datetime import date, datetime

LANGS = ("en", "fr", "ar", "arabizi")

_DAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
    "ar": ["الاثنين", "الثلاثاء", "الإربعاء", "الخميس", "الجمعة", "السبت", "الأحد"],
    "arabizi": ["el ethnin", "ethlathe", "el erb3a", "el khmis", "ej jom3a", "es sebt", "el a7ad"],
}
# Tunisian usage: French-derived month names, in Arabic script too.
_MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
           "octobre", "novembre", "décembre"],
    "ar": ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر",
           "نوفمبر", "ديسمبر"],
    "arabizi": ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre",
                "octobre", "novembre", "decembre"],
}


def norm_lang(lang: str | None) -> str:
    return lang if lang in LANGS else "fr"


def text_lang(lang: str | None) -> str:
    """Key used for clinic texts stored as en/fr/ar (Arabizi falls back to Arabic-script texts
    only where no Arabizi version exists)."""
    lang = norm_lang(lang)
    return "ar" if lang == "arabizi" else lang


def fmt_date(d: date, lang: str | None) -> str:
    lang = norm_lang(lang)
    day, month = _DAYS[lang][d.weekday()], _MONTHS[lang][d.month - 1]
    if lang == "en":
        return f"{day} {d.day} {month} {d.year}"
    return f"{day} {d.day} {month} {d.year}"


def fmt_time(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def fmt_datetime(dt: datetime, lang: str | None) -> str:
    lang = norm_lang(lang)
    joiner = {"en": "at", "fr": "à", "ar": "على", "arabizi": "3al"}[lang]
    return f"{fmt_date(dt.date(), lang)} {joiner} {fmt_time(dt)}"


def day_name(d: date, lang: str | None) -> str:
    return _DAYS[norm_lang(lang)][d.weekday()]
