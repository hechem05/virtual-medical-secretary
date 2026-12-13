"""Entity extraction: dates, times, part of day, doctor, specialty, service, appointment reference,
who the appointment is for, and choice of a proposed option — in EN / FR / Tunisian Arabic / Arabizi.

Dates are resolved against the clinic clock. Rules (stated in the user guide):
- a weekday ("Thursday", "jeudi", "el khmis", "الخميس") = the next such day, today included;
- "next Thursday" = the next such day after today;
- "the 15th" = the next 15th of a month; "15/01" = next 15 January.
Anything ambiguous is left empty so the dialogue asks rather than guesses.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from app.core import clock
from app.nlu.lexicon import PhraseSet, msg_tokens
from app.nlu.normalize import find_refs, light

_REF_STRIP = re.compile(r"\bolv[\s\-]?[a-z0-9]{6}\b", re.I)


@dataclass
class Entities:
    refs: list[str] = field(default_factory=list)
    day: date | None = None             # a single day
    from_day: date | None = None        # "from tomorrow to Thursday": the day of the appointment to change
    day_from: date | None = None        # a range ("next week")
    day_to: date | None = None
    weekday_only: bool = False          # the day came from a bare weekday name
    at_time: time | None = None
    part_of_day: str | None = None      # morning | afternoon
    not_before: time | None = None
    not_after: time | None = None
    provider_key: str | None = None
    specialty: str | None = None
    service: str | None = None
    for_child: bool = False
    child_sex: str | None = None   # "M" son / "F" daughter, when the patient says which
    for_self: bool = False
    ordinal: int | None = None          # 1, 2, 3, or -1 for "the last one"
    earliest: bool = False              # "as soon as possible"

    def has_when(self) -> bool:
        return bool(self.day or self.day_from or self.at_time or self.part_of_day or self.earliest)

    def as_dict(self) -> dict:
        d = {}
        for k, v in self.__dict__.items():
            if v in (None, False, []):
                continue
            d[k] = v.isoformat() if isinstance(v, (date, time)) else v
        return d


# --------------------------------------------------------------------------- vocabularies
# No bare "mon": in French "mon rendez-vous" = "my appointment".
WEEKDAYS: list[list[str]] = [
    ["monday", "lundi", "الاثنين", "اثنين", "الثنين", "tnin", "thnin", "ethnin", "lethnin", "el ethnin", "letnin", "etnin", "nhar el thnin"],
    ["tuesday", "tue", "tues", "mardi", "الثلاثاء", "الثلاث", "ثلاثاء", "tleta", "thleth", "ethleth", "ethlatha", "thletha", "tlath", "ethlath", "talat"],
    ["wednesday", "wed", "mercredi", "الاربعاء", "الاربعا", "الاربع", "اربعاء", "erb3a", "larb3a", "lerb3a", "arb3a", "el erb3a", "larbaa"],
    ["thursday", "thu", "thurs", "jeudi", "الخميس", "خميس", "khmis", "lekhmis", "el khmis", "5mis", "l5mis", "le5mis"],
    ["friday", "fri", "vendredi", "الجمعه", "جمعه", "jom3a", "jem3a", "ejjom3a", "el jom3a", "ej jem3a", "jomaa"],
    ["saturday", "sat", "samedi", "السبت", "سبت", "sebt", "essebt", "es sebt", "el sebt", "sabt", "essabt", "es sabt",
     "el sabt", "nhar essabt"],
    ["sunday", "sun", "dimanche", "الاحد", "احد", "a7ad", "la7ad", "el a7ad", "ahad", "lahad"],
]
_WEEKDAY_SETS = [PhraseSet(ws, max_gap=0, fuzzy=False) for ws in WEEKDAYS]
_FUZZY_WEEKDAY_SETS = [PhraseSet([w for w in ws if len(w) >= 6], max_gap=0) for ws in WEEKDAYS]

TODAY = PhraseSet(["today", "tonight", "this afternoon", "this morning", "aujourd hui", "aujourdhui", "auj",
                   "ce matin", "cet apres midi", "lyoum", "el youm", "elyoum", "lyouma", "اليوم", "ليوم"], max_gap=0, fuzzy=False)
TOMORROW = PhraseSet(["tomorrow", "tmrw", "tmw", "tomorow", "demain", "dmain", "ghodwa", "ghadwa", "ghudwa", "ghodoua",
                      "ghodwaa", "غدوه", "غدا", "غدوا"], max_gap=0)
AFTER_TOMORROW = PhraseSet(["day after tomorrow", "apres demain", "apres-demain", "baad ghodwa", "baad ghadwa",
                            "بعد غدوه", "بعد غدا"], max_gap=0)
NEXT = PhraseSet(["next", "prochain", "prochaine", "jey", "jeya", "eli jey", "elli jey", "jeye", "الجاي", "الجايه",
                  "الي جاي", "coming", "qui vient"], max_gap=0, fuzzy=False)
NEXT_WEEK = PhraseSet(["next week", "semaine prochaine", "la semaine prochaine", "prochaine semaine", "jemaa jeya",
                       "el jemaa el jeya", "simana jeya", "semaine jeya", "الجمعه الجايه", "السيمانه الجايه",
                       "الاسبوع الجاي", "الاسبوع القادم"], max_gap=1, fuzzy=False)
THIS_WEEK = PhraseSet(["this week", "cette semaine", "hal jemaa", "el jemaa hedhi", "hedhi jemaa", "simana hedhi",
                       "الجمعه هذي", "هالجمعه", "السيمانه هذي", "هالسيمانه"], max_gap=1, fuzzy=False)
ASAP = PhraseSet(["as soon as possible", "asap", "earliest", "first available", "soonest", "au plus vite",
                  "au plus tot", "des que possible", "le plus tot", "premier creneau", "premiere disponibilite",
                  "fi aqrab waqt", "akrab waqt", "aqreb waqt", "bekri", "taw", "tawa", "في اقرب وقت", "اقرب وقت",
                  "توا", "بكري"], max_gap=1)
MORNING = PhraseSet(["morning", "matin", "matinee", "le matin", "sbeh", "sbah", "fel sbeh", "sbe7", "es sbeh",
                     "qbal dhohr", "qbal ledhohr", "الصباح", "صباح", "في الصباح", "قبل الظهر", "am"], max_gap=0,
                    fuzzy=False)
AFTERNOON = PhraseSet(["afternoon", "evening", "apres midi", "aprem", "aprems", "soir", "soiree", "fin de journee",
                       "baad dhohr", "baad ledhohr", "laachiya", "aachiya", "achiya", "lachiya", "aachia",
                       "العشيه", "عشيه", "بعد الظهر", "المسا", "pm"], max_gap=1, fuzzy=False)

PROVIDERS = {
    "ben_salah": ["ben salah", "bensalah", "dr amira", "docteur amira", "amira", "بن صالح", "بنصالح", "اميره"],
    "trabelsi": ["trabelsi", "trablsi", "dr karim", "docteur karim", "karim", "الطرابلسي", "طرابلسي"],
    "haddad": ["haddad", "hadad", "dr leila", "docteur leila", "leila", "layla", "حداد", "الحداد", "ليلى"],
    "jaziri": ["jaziri", "jeziri", "el jaziri", "الجزيري", "جزيري"],
    "gharbi": ["gharbi", "el gharbi", "dr nour", "docteur nour", "الغربي", "غربي"],
}
_PROVIDER_SETS = {k: PhraseSet(v, max_gap=0) for k, v in PROVIDERS.items()}

SPECIALTIES = {
    "general": ["generaliste", "generalist", "general practitioner", "gp", "medecin general", "medecine generale",
                "general medicine", "family doctor", "medecin de famille", "general doctor", "tbib aam", "tbib 3am", "tbib el 3am", "docteur 3am", "tbib general",
                "tbib generaliste", "medecin traitant", "طبيب عام", "طب عام", "طبيب عائله", "generale"],
    "paediatrics": ["pediatre", "pediatrician", "paediatrician", "pediatrie", "paediatrics", "pediatrics",
                    "pediatric", "children doctor", "childrens doctor", "child doctor", "doctor for children",
                    "doctor for my son", "doctor for my daughter", "medecin pour enfants", "medecin des enfants",
                    "tbib sghar", "tbib esghar", "tbib atfel", "tbib el atfel", "tbib zghar", "طبيب اطفال",
                    "طبيب الاطفال", "طبيب الصغار", "طب الاطفال"],
    "cardiology": ["cardiologue", "cardiologist", "cardiology", "cardio", "heart doctor", "heart specialist",
                   "specialiste du coeur", "medecin du coeur", "tbib qalb", "tbib el qalb", "tbib galb",
                   "طبيب قلب", "طبيب القلب", "امراض القلب", "cardiologie"],
    "dermatology": ["dermatologue", "dermatologist", "dermatology", "dermato", "derma", "skin doctor",
                    "skin specialist", "medecin de la peau", "tbib jeld", "tbib el jeld", "tbib jild", "طبيب جلد",
                    "طبيب الجلد", "امراض الجلد", "dermatologie"],
}
_SPECIALTY_SETS = {k: PhraseSet(v, max_gap=1) for k, v in SPECIALTIES.items()}

SERVICES = {
    "first_consultation": ["first time", "first visit", "new patient", "never been", "premiere fois",
                           "premiere consultation", "nouveau patient", "nouvelle patiente", "jamais venu",
                           "awel marra", "awel mara", "اول مره", "اول مرة"],
    "follow_up": ["follow up", "followup", "follow-up", "control visit", "check my results", "show my results",
                  "bring my results", "controle", "visite de controle", "suivi", "montrer mes resultats",
                  "montrer les analyses", "controle", "kontrol", "control", "nwarri ta7alil", "nwarih ta7alil",
                  "كونترول", "مراقبه", "نوري التحاليل", "visite de suivi", "re consultation"],
    "child_checkup": ["vaccine", "vaccines", "vaccination", "vaccinate", "jab", "vaccin", "vaccins", "vacciner",
                      "rappel de vaccin", "talqih", "tal9i7", "تلقيح", "تلقيحه", "bilan de l enfant", "check up for my son",
                      "check up for my daughter", "checkup for my child", "child check up", "bilan de croissance",
                      "visite systematique"],
    "ecg": ["ecg", "ekg", "electrocardiogram", "electrocardiogramme", "electro", "heart tracing", "تخطيط القلب",
            "takhtit", "takhtit qalb", "رسم القلب"],
    "skin_check": ["skin check", "mole check", "check my moles", "moles", "grain de beaute", "grains de beaute",
                   "controle de la peau", "naevus", "chama", "شامه", "فحص الجلد"],
    "blood_sample": ["blood test", "blood sample", "blood work", "bloodwork", "prise de sang", "prelevement",
                     "analyse de sang", "analyses de sang", "bilan sanguin", "faire des analyses", "faire une analyse",
                     "tahlil dem", "tahlil dam", "tahalil", "nakhou tahalil", "naamel tahalil", "naamel tahlil",
                     "تحليل دم", "تحليل الدم", "تحاليل", "نعمل تحاليل", "analyse"],
}
_SERVICE_SETS = {k: PhraseSet(v, max_gap=1) for k, v in SERVICES.items()}

CHILD = PhraseSet(["my son", "my daughter", "my child", "my kid", "my kids", "my baby", "my boy", "my girl",
                   "my children", "mon fils", "ma fille", "mon enfant", "mes enfants", "mon bebe", "mon petit",
                   "ma petite", "notre fils", "notre fille", "weldi", "wildi", "wlidi", "binti", "bnayti", "sghiri",
                   "sghira mtai", "bebe mtai", "weld", "ولدي", "بنتي", "صغيري", "الصغير", "البيبي", "وليدي", "بنيتي",
                   "for my son", "pour mon fils", "pour ma fille", "lel sghir", "lweldi", "lbinti", "لولدي", "لبنتي"],
                  max_gap=0)
# Only explicit English/French words: in everyday Tunisian "weldi / ولدي" is often used for "my child".
SON = PhraseSet(["son", "boy", "fils", "garcon"], max_gap=0, fuzzy=False)
DAUGHTER = PhraseSet(["daughter", "girl", "fille"], max_gap=0, fuzzy=False)
SELF = PhraseSet(["for me", "for myself", "pour moi", "pour moi meme", "lia", "liya", "ليا", "لروحي", "lrouhi"],
                 max_gap=0, fuzzy=False)

ORDINALS = {
    1: ["first", "1st", "first one", "premier", "premiere", "le premier", "la premiere", "1er", "1ere", "loula",
        "lowla", "lowel", "el awel", "el oula", "elloula", "lawla", "الاولى", "الاول", "اللولى", "اللول", "option 1",
        "number 1", "numero 1", "n 1"],
    2: ["second", "2nd", "second one", "deuxieme", "2eme", "2e", "seconde", "le deuxieme", "la deuxieme", "thenia",
        "ethenia", "ethania", "thani", "ethani", "الثانيه", "الثاني", "option 2", "number 2", "numero 2"],
    3: ["third", "3rd", "third one", "troisieme", "3eme", "3e", "le troisieme", "la troisieme", "theltha",
        "ethaltha", "ethelth", "thaleth", "ethaleth", "الثالثه", "الثالث", "option 3", "number 3", "numero 3"],
    -1: ["last", "last one", "dernier", "derniere", "le dernier", "la derniere", "lekhra", "lekher", "el ekher",
         "الاخر", "الاخره", "التالي"],
}
_ORDINAL_SETS = {k: PhraseSet(v, max_gap=0, fuzzy=False) for k, v in ORDINALS.items()}

_MONTHS = {
    1: ["january", "jan", "janvier", "janv", "جانفي", "يناير"], 2: ["february", "feb", "fevrier", "fev", "فيفري", "فبراير"],
    3: ["march", "mar", "mars", "مارس"], 4: ["april", "apr", "avril", "avr", "افريل", "ابريل"],
    5: ["may", "mai", "ماي", "مايو"], 6: ["june", "jun", "juin", "جوان", "يونيو"],
    7: ["july", "jul", "juillet", "juil", "جويليه", "يوليو"], 8: ["august", "aug", "aout", "اوت", "اغسطس"],
    9: ["september", "sept", "sep", "septembre", "سبتمبر"], 10: ["october", "oct", "octobre", "اكتوبر"],
    11: ["november", "nov", "novembre", "نوفمبر"], 12: ["december", "dec", "decembre", "ديسمبر"],
}
_MONTH_WORD = {w: m for m, ws in _MONTHS.items() for w in ws}
_MONTH_ALT = "|".join(sorted((re.escape(w) for w in _MONTH_WORD), key=len, reverse=True))

_NUM_DATE = re.compile(r"\b(\d{1,2})[/\-.](\d{1,2})(?:[/\-.](\d{2,4}))?\b")
_DAY_MONTH = re.compile(rf"\b(\d{{1,2}})(?:er|st|nd|rd|th)?\s+(?:de\s+)?({_MONTH_ALT})\b")
_MONTH_DAY = re.compile(rf"\b({_MONTH_ALT})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b")
_DAY_ONLY = re.compile(r"\b(?:le|the|on the|nhar|el|يوم|نهار)\s+(\d{1,2})(?:er|st|nd|rd|th)?\b(?!\s*[h:]|\s*(?:am|pm))")
_TIME_HM = re.compile(r"\b([01]?\d|2[0-3])\s*(?:h|:|heures?|hrs?)\s*([0-5]\d)?\b")
# "tbib 3am" = general practitioner in Arabizi, not 3 a.m.
_TIME_AMPM = re.compile(r"(?<!tbib )(?<!tbib el )(?<!docteur )\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*(am|pm)\b")
_TIME_PREP = re.compile(
    r"(?:\b(?:at|a|vers|around|aal|3al|3la|fel|f|m3a|maa|mea)|على|الساعه|مع|في|ع)\s*([01]?\d|2[0-3])"
    r"(?:\s*[h:]([0-5]\d)?)?\b(?!\s*[/\-.]\d)(?!\s*(?:ans|years|an|sna|snin|عام|سنين|سنه))")
_HALF = re.compile(r"(?:\bet demi|\bw nos|\bwnos|\band a half|و نص|ونص)")
_NOT_BEFORE = re.compile(r"(?:\b(?:after|apres|ba3d|baad)|من بعد|بعد)\s*([01]?\d|2[0-3])(?:\s*[h:]([0-5]\d)?)?\b")
_NOT_AFTER = re.compile(r"(?:\b(?:before|avant|9bal|qbal)|قبل)\s*([01]?\d|2[0-3])(?:\s*[h:]([0-5]\d)?)?\b")


def _hour(h: int) -> int:
    """Clinic opens 08:00–18:00: '3' means 15:00, '10' means 10:00."""
    return h + 12 if 1 <= h <= 7 else h


def _next_weekday(today: date, wd: int, strictly_after: bool) -> date:
    delta = (wd - today.weekday()) % 7
    if delta == 0 and strictly_after:
        delta = 7
    return today + timedelta(days=delta)


def _future_date(today: date, month: int, day: int, year: int | None = None) -> date | None:
    try:
        if year:
            year = year + 2000 if year < 100 else year
            return date(year, month, day)
        d = date(today.year, month, day)
        return d if d >= today else date(today.year + 1, month, day)
    except ValueError:
        return None


def _parse_dates(text: str, low: str, toks: list[str], today: date, e: Entities) -> None:
    if AFTER_TOMORROW.match(toks):
        e.day = today + timedelta(days=2)
        return
    if TOMORROW.match(toks):
        e.day = today + timedelta(days=1)
        return
    if TODAY.match(toks):
        e.day = today
        return
    if NEXT_WEEK.match(toks):
        start = _next_weekday(today, 0, strictly_after=True)
        e.day_from, e.day_to = start, start + timedelta(days=5)
        return
    if THIS_WEEK.match(toks):
        e.day_from, e.day_to = today, today + timedelta(days=(5 - today.weekday()) % 7)
        return
    m = _NUM_DATE.search(low)
    if m:
        d = _future_date(today, int(m.group(2)), int(m.group(1)), int(m.group(3)) if m.group(3) else None)
        if d:
            e.day = d
            return
    m = _DAY_MONTH.search(low) or None
    if m:
        d = _future_date(today, _MONTH_WORD[m.group(2)], int(m.group(1)))
        if d:
            e.day = d
            return
    m = _MONTH_DAY.search(low)
    if m:
        d = _future_date(today, _MONTH_WORD[m.group(1)], int(m.group(2)))
        if d:
            e.day = d
            return
    # weekday names — "jemaa jeya" (next week) handled above
    nxt = bool(NEXT.match(toks))
    for wd, ps in enumerate(_WEEKDAY_SETS):
        if ps.match(toks) or _FUZZY_WEEKDAY_SETS[wd].match(toks):
            e.day = _next_weekday(today, wd, strictly_after=nxt)
            e.weekday_only = not nxt
            return
    m = _DAY_ONLY.search(low)
    if m:
        day = int(m.group(1))
        if 1 <= day <= 31:
            month, year = today.month, today.year
            for _ in range(3):
                try:
                    d = date(year, month, day)
                    if d >= today:
                        e.day = d
                        return
                except ValueError:
                    pass
                month, year = (1, year + 1) if month == 12 else (month + 1, year)


def _parse_times(low: str, toks: list[str], e: Entities) -> None:
    clean = _NUM_DATE.sub(" ", low)
    m = _NOT_BEFORE.search(clean)
    if m:
        e.not_before = time(_hour(int(m.group(1))), int(m.group(2) or 0))
    m = _NOT_AFTER.search(clean)
    if m:
        e.not_after = time(_hour(int(m.group(1))), int(m.group(2) or 0))
    if e.not_before or e.not_after:
        clean = _NOT_BEFORE.sub(" ", _NOT_AFTER.sub(" ", clean))
    m = _TIME_AMPM.search(clean)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(3) == "pm" else 0)
        e.at_time = time(h, int(m.group(2) or 0))
    else:
        m = _TIME_HM.search(clean) or _TIME_PREP.search(clean)
        if m:
            h = _hour(int(m.group(1)))
            minute = int(m.group(2) or 0)
            if not m.group(2) and _HALF.search(clean):
                minute = 30
            if 0 <= h <= 23:
                e.at_time = time(h, minute)
    if "midi" in toks and "apres" not in toks and not e.at_time:
        e.at_time = time(12, 0)
    if MORNING.match(toks):
        e.part_of_day = "morning"
    elif AFTERNOON.match(toks):
        e.part_of_day = "afternoon"


# "move it FROM tomorrow TO Thursday" / "de demain à jeudi" / "mel ghodwa lel khmis" / "من غدوة للخميس":
# the day after the marker is the new day, the one before it names the appointment to change.
_TO_MARKER = re.compile(r"\s(?:to|until|a|au|vers|pour|l|lel|ila|il|للـ?|لل|ل|الى|إلى)\s+")


def _split_from_to(low: str, today: date, e: Entities) -> None:
    if not e.day:
        return
    low = re.sub(r"(\s)لل(?=\S)", r"\1لل ال", low)  # Arabic "للخميس" = "لل" + "(ال)خميس"
    for m in reversed(list(_TO_MARKER.finditer(low))):
        left, right = low[:m.start()], low[m.end():]
        a, b = Entities(), Entities()
        _parse_dates(left, left, msg_tokens(left), today, a)
        _parse_dates(right, right, msg_tokens(right), today, b)
        if a.day and b.day and a.day != b.day:
            e.from_day, e.day, e.weekday_only = a.day, b.day, b.weekday_only
            return


def extract(text: str, now: datetime | None = None) -> Entities:
    now = now or clock.now()
    today = now.date()
    e = Entities(refs=find_refs(text))
    low_dt = _REF_STRIP.sub(" ", light(text))  # keeps "/", ":" and Arabizi digits for the regexes
    toks = msg_tokens(text)
    _parse_dates(text, low_dt, toks, today, e)
    _split_from_to(low_dt, today, e)
    _parse_times(low_dt, toks, e)
    if ASAP.match(toks):
        e.earliest = True
    for key, ps in _PROVIDER_SETS.items():
        if ps.match(toks):
            e.provider_key = key
            break
    for key, ps in _SPECIALTY_SETS.items():
        if ps.match(toks):
            e.specialty = key
            break
    for key, ps in _SERVICE_SETS.items():
        if ps.match(toks):
            e.service = key
            break
    if e.service == "ecg" and not e.specialty:
        e.specialty = "cardiology"
    if e.service == "skin_check" and not e.specialty:
        e.specialty = "dermatology"
    if e.service == "blood_sample":
        e.specialty = "nursing"
    e.for_child = bool(CHILD.match(toks))
    if e.for_child:
        e.child_sex = "M" if SON.match(toks) and not DAUGHTER.match(toks) else \
            "F" if DAUGHTER.match(toks) and not SON.match(toks) else None
    # "contrôle / checkup / bilan" for a child is a child check-up, not an adult follow-up visit
    if e.service == "follow_up" and (e.for_child or e.specialty == "paediatrics") and \
            any(w in toks for w in ("controle", "control", "kontrol", "checkup", "check", "bilan", "كونترول")):
        e.service = "child_checkup"
    if e.service == "child_checkup":
        e.for_child = True
        e.specialty = e.specialty or "paediatrics"
    e.for_self = bool(SELF.match(toks))
    for k, ps in _ORDINAL_SETS.items():
        if ps.match(toks):
            e.ordinal = k
            break
    return e


def bare_ordinal(text: str) -> int | None:
    """A message that is just '1', '2' or '3' (answer to a numbered list)."""
    # "2", "le 2", "numéro 2", "option 2 svp", "رقم 2", "n°2", "#2" — answers to a numbered list
    s = re.sub(r"[.!)?,#°]", " ", text.lower())
    words = [w for w in s.split() if w not in _CHOICE_FILLER]
    if len(words) == 1 and words[0].isdigit() and 1 <= int(words[0]) <= 9:
        return int(words[0])
    if len(words) == 1 and words[0] in _ARABIC_DIGITS:
        return _ARABIC_DIGITS[words[0]]
    return None


_CHOICE_FILLER = frozenset("le la l the number num numero numéro no n nr option choix choice رقم نومرو ok okay "
                           "svp stp please pls brabi من فضلك بربي je prends i take i ll take n5ou nekhou "
                           "يعطيك merci thanks".split())
_ARABIC_DIGITS = {d: i for i, d in enumerate("٠١٢٣٤٥٦٧٨٩") if i}
