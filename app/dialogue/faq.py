"""Answers to routine questions, built from data/clinic.yaml so they are always consistent with the
booking rules (change the YAML → the answers change)."""
from __future__ import annotations

from datetime import date

from app.core.clinic import WEEKDAYS, Clinic, Provider, get_clinic
from app.core.i18n import day_name, fmt_date, norm_lang, text_lang
from app.nlu.entities import Entities

_DAY_SHORT = {
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "fr": ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."],
    "ar": ["الاثنين", "الثلاثاء", "الإربعاء", "الخميس", "الجمعة", "السبت", "الأحد"],
    "arabizi": ["thnin", "thletha", "erb3a", "khmis", "jom3a", "sebt", "a7ad"],
}
_AND = {"en": "and", "fr": "et", "ar": "و", "arabizi": "w"}
_CLOSED = {"en": "closed", "fr": "fermé", "ar": "مسكّر", "arabizi": "msaker"}


def _blocks(blocks) -> str:
    return ", ".join(f"{a:%H:%M}–{b:%H:%M}" for a, b in blocks)


def _days_list(days: list[int], lang: str) -> str:
    names = [_DAY_SHORT[lang][d] for d in days]
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + f" {_AND[lang]} " + names[-1]


def _latin(lang: str) -> str:
    """Arabizi readers write in Latin letters and use French medical words ("rdv chez le pédiatre")."""
    return "fr" if lang == "arabizi" else text_lang(lang)


def specialty_name(c: Clinic, key: str, lang: str) -> str:
    return c.specialties[key][_latin(lang)]


def service_name(c: Clinic, code: str, lang: str) -> str:
    return c.services[code].names[_latin(lang)]


def doctor_name(p: Provider, lang: str) -> str:
    if p.kind == "nurse":
        return {"en": "the nurse room", "fr": "la salle de soins", "ar": "قاعة التمريض", "arabizi": "salle de soins"}[lang]
    title = {"en": "Dr", "fr": "Dr", "ar": "الدكتور" if p.sex == "M" else "الدكتورة", "arabizi": "Dr"}[lang]
    return f"{title} {p.first_name} {p.last_name}"


def hours(e: Entities, lang: str) -> str:
    c, lang = get_clinic(), norm_lang(lang)
    if e.day:
        return _hours_on(c, e.day, lang)
    lines = []
    weekdays = [d for d in range(5) if c.opening_hours[WEEKDAYS[d]]]
    wk = c.opening_hours["mon"]
    sat = c.opening_hours["sat"]
    head = {"en": "Our opening hours:", "fr": "Nos horaires :", "ar": "الأوقات متاعنا:", "arabizi": "El aw9at mte3na:"}
    lines.append(head[lang])
    lines.append(f"• {_DAY_SHORT[lang][0]}–{_DAY_SHORT[lang][4]}: {_blocks(wk)}" if len(weekdays) == 5 else "")
    lines.append(f"• {_DAY_SHORT[lang][5]}: {_blocks(sat) if sat else _CLOSED[lang]}")
    lines.append(f"• {_DAY_SHORT[lang][6]}: {_CLOSED[lang]}")
    tail = {
        "en": "Closed on public holidays. During Ramadan: Mon–Sat 09:00–15:00. Blood tests: 08:00–10:00, Mon–Sat.",
        "fr": "Fermé les jours fériés. Pendant le Ramadan : lun.–sam. 09:00–15:00. Prises de sang : 08:00–10:00, du lundi au samedi.",
        "ar": "مسكّر في العطل الرسمية. في رمضان: من الاثنين للسبت 09:00–15:00. تحاليل الدم: 08:00–10:00 من الاثنين للسبت.",
        "arabizi": "Msaker fel 3otal el rasmiya. Fi Ramdhan: men thnin l sebt 09:00–15:00. Ta7alil dem: 08:00–10:00 men thnin l sebt.",
    }
    lines.append(tail[lang])
    return "\n".join(x for x in lines if x)


def _hours_on(c: Clinic, day: date, lang: str) -> str:
    hol = c.holiday(day)
    blocks = c.clinic_hours(day)
    when = fmt_date(day, lang)
    if hol:
        return {"en": f"On {when} the clinic is closed ({hol.names['en']}).",
                "fr": f"Le {when}, le centre est fermé ({hol.names['fr']}).",
                "ar": f"نهار {when} المركز مسكّر ({hol.names['ar']}).",
                "arabizi": f"Nhar {when} el centre msaker ({hol.names['fr']})."}[lang]
    if not blocks:
        return {"en": f"The clinic is closed on {when}.", "fr": f"Le centre est fermé le {when}.",
                "ar": f"المركز مسكّر نهار {when}.", "arabizi": f"El centre msaker nhar {when}."}[lang]
    return {"en": f"On {when} we're open {_blocks(blocks)}.", "fr": f"Le {when}, nous sommes ouverts {_blocks(blocks)}.",
            "ar": f"نهار {when} حالّين {_blocks(blocks)}.", "arabizi": f"Nhar {when} 7allin {_blocks(blocks)}."}[lang]


def address(lang: str) -> str:
    c, lang = get_clinic(), norm_lang(lang)
    info = c.raw["clinic"]
    tl = text_lang(lang)
    addr = info["address"][tl] if lang != "arabizi" else info["address"]["fr"]
    access = info["access"][tl] if lang != "arabizi" else info["access"]["fr"]
    phone = {"en": "Phone", "fr": "Téléphone", "ar": "التليفون", "arabizi": "Téléphone"}[lang]
    return f"📍 {addr}\n{access}\n📞 {phone}: {info['phone']}"


def services(lang: str) -> str:
    c, lang = get_clinic(), norm_lang(lang)
    head = {"en": "Our services:", "fr": "Nos services :", "ar": "الخدمات متاعنا:", "arabizi": "El services mte3na:"}[lang]
    lines = [head]
    for key in ("general", "paediatrics", "cardiology", "dermatology"):
        docs = [doctor_name(p, lang) for p in c.providers.values() if p.specialty == key]
        lines.append(f"• {specialty_name(c, key, lang)} — {', '.join(docs)}")
    extra = {
        "en": "• Child check-ups and vaccinations, ECG, skin checks, follow-up visits\n• Blood samples (nurse, 08:00–10:00)",
        "fr": "• Bilans et vaccins des enfants, ECG, contrôle de la peau, visites de contrôle\n• Prises de sang (infirmière, 08:00–10:00)",
        "ar": "• فحص الصغار والتلاقيح، تخطيط القلب، فحص الجلد، زيارات المتابعة\n• تحاليل الدم (الممرضة، 08:00–10:00)",
        "arabizi": "• Bilan w tal9i7 lel sghar, ECG, contrôle el jeld, visites de contrôle\n• Prise de sang (infirmière, 08:00–10:00)",
    }[lang]
    lines.append(extra)
    return "\n".join(lines)


def doctors(e: Entities, lang: str) -> str:
    c, lang = get_clinic(), norm_lang(lang)
    provs = [p for p in c.providers.values() if p.kind == "doctor"]
    if e.provider_key and e.provider_key in c.providers:
        provs = [c.providers[e.provider_key]]
    elif e.specialty:
        provs = [p for p in provs if p.specialty == e.specialty] or provs
    lines = []
    if len(provs) > 1:
        lines.append({"en": "Our doctors:", "fr": "Nos médecins :", "ar": "الأطباء متاعنا:", "arabizi": "El tboba mte3na:"}[lang])
    for p in provs:
        days = [i for i, d in enumerate(WEEKDAYS) if p.schedule.get(d)]
        lines.append(f"• {doctor_name(p, lang)} — {specialty_name(c, p.specialty, lang)} — {_days_list(days, lang)}")
    if e.day and len(provs) == 1:
        works = bool(c.provider_hours(provs[0], e.day))
        when = fmt_date(e.day, lang)
        lines.append({
            "en": f"{'Yes, available' if works else 'Not working'} on {when}.",
            "fr": f"{'Oui, présent(e)' if works else 'Absent(e)'} le {when}.",
            "ar": f"{'إيه، موجود' if works else 'موش موجود'} نهار {when}.",
            "arabizi": f"{'Ey, mawjoud' if works else 'Mouch mawjoud'} nhar {when}.",
        }[lang])
    return "\n".join(lines)


def prices(e: Entities, lang: str) -> str:
    c, lang = get_clinic(), norm_lang(lang)
    head = {"en": "Our fees (TND):", "fr": "Nos tarifs (TND) :", "ar": "الأسوام (بالدينار):", "arabizi": "El as3ar (TND):"}[lang]
    lines = [head]
    for key in ("general", "paediatrics", "cardiology", "dermatology"):
        if e.specialty and e.specialty != key:
            continue
        fee = next(p.fee_tnd for p in c.providers.values() if p.specialty == key)
        lines.append(f"• {service_name(c, 'consultation', lang)} — {specialty_name(c, key, lang)}: {fee}")
    if not e.specialty:
        for code in ("follow_up", "child_checkup", "ecg", "skin_check", "blood_sample"):
            s = c.services[code]
            lines.append(f"• {service_name(c, code, lang)}: {s.fee}")
    note = {
        "en": "Blood test: sample collection only — lab analyses are billed by the lab. Payment by cash or card.",
        "fr": "Prise de sang : prélèvement seulement — les analyses sont facturées par le laboratoire. Paiement en espèces ou par carte.",
        "ar": "تحليل الدم: السوم متاع أخذ العينة برك — التحاليل يخلّصها المخبر. الخلاص كاش ولا بالكارطة.",
        "arabizi": "Ta7lil dem: el soum mta3 prélèvement bark — el ta7alil ykhalsouha fel labo. El khlas cash wala bel carte.",
    }[lang]
    lines.append(note)
    return "\n".join(lines)


def insurance(lang: str) -> str:
    c, lang = get_clinic(), norm_lang(lang)
    pol = c.policies
    tl = text_lang(lang)
    if lang == "arabizi":
        return ("Na9blou el mardha mta3 el CNAM w akther les mutuelles. Jib el watha2e9 eli ytalbouhom el CNAM "
                "wala l assurance mte3ek; l accueil y2akkedlek chnowa lezem. El khlas cash wala bel carte.")
    return f"{pol['insurance'][tl]}\n{pol['payment'][tl]}."


def documents(lang: str) -> str:
    c, lang = get_clinic(), norm_lang(lang)
    head = {"en": "Please bring:", "fr": "Merci d'apporter :", "ar": "جيب معاك:", "arabizi": "Jib m3ak:"}[lang]
    if lang == "arabizi":
        items = ["la carte d'identité (CIN) wala passeport",
                 "ken 3andek assurance: el watha2e9 eli ytalebha el CNAM wala l assurance (carnet de soins, bulletin de soins)",
                 "el ordonnances w el ta7alil el 9dom", "carnet de vaccination lel sghar", "lettre d'orientation ken 3andek"]
    else:
        items = c.policies["documents"][text_lang(lang)]
    tail = {"en": "Please arrive 10 minutes early.", "fr": "Merci d'arriver 10 minutes en avance.",
            "ar": "إيجا 10 دقايق قبل الموعد.", "arabizi": "Iji 10 d9aye9 9bal el rdv."}[lang]
    return "\n".join([head] + [f"• {i}" for i in items] + [tail])


def answer(intent: str, e: Entities, lang: str) -> str:
    return {
        "hours": lambda: hours(e, lang), "address": lambda: address(lang), "services": lambda: services(lang),
        "doctors": lambda: doctors(e, lang), "prices": lambda: prices(e, lang), "insurance": lambda: insurance(lang),
        "documents": lambda: documents(lang),
    }[intent]()


FAQ_INTENTS = ("hours", "address", "services", "doctors", "prices", "insurance", "documents")
__all__ = ["answer", "FAQ_INTENTS", "doctor_name", "service_name", "specialty_name", "day_name"]
