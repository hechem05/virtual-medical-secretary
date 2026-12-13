"""Deterministic intent rules for unambiguous action words, applied after the classifier.

A statistical model trained on templates confuses "move my appointment" with "book an appointment"
(evaluation #1). Verbs such as annuler / cancel / نلغي / fas5ouli or déplacer / reporter / نأجل / n2ajel
leave no doubt, so they decide. Order: cancel > reschedule > my_appointments."""
from __future__ import annotations

from app.nlu.lexicon import PhraseSet, msg_tokens

CANCEL = PhraseSet([
    "cancel", "cancelling", "canceling", "call off", "remove my appointment", "delete my appointment",
    "remove my booking", "remove my follow up", "wont be coming", "will not come", "annuler", "annulez", "annule",
    "annulation", "supprimer mon", "supprimez", "je ne viendrai pas", "decommander", "نبطل", "بطلو", "بطلي", "بطل",
    "نلغي", "الغيو", "الغي", "الغيه", "نفسخ", "فسخو", "فسخ", "ما عادش باش نجي", "nbatel", "batlouli", "batel",
    "batlou", "fas5", "fasa5", "fas5ouli", "nfasa5", "annuli", "annulou", "annulouli", "ncancel", "cancelli",
    "ma3adech bech nji",
], max_gap=2, fuzzy=False)

MOVE = PhraseSet([
    "move my", "move the", "move it", "reschedule", "postpone", "push back", "bring forward", "shift my",
    "switch my appointment", "change my appointment", "change the appointment", "change the date",
    "change the time", "another day instead", "different day", "later time", "deplacer", "deplacez", "decaler",
    "decalez", "reporter", "reportez", "avancer mon", "changer mon rendez", "changer mon rdv", "changer la date",
    "changer l heure", "modifier mon", "un autre jour", "plus tard", "نبدل", "بدلو", "بدلولي", "نأجل", "ناجل",
    "اجل", "نأخر", "ناخر", "نقدم الموعد", "نحرك", "حركو", "nbadel", "badlou", "badlouli", "n2ajel", "najjel",
    "n2a5er", "na5er", "nwa5er", "a5arli", "n7arek", "7arkouli",
], max_gap=2, fuzzy=False)

MY_APPTS = PhraseSet([
    "my appointments", "my appointment", "my booking", "my bookings", "do i have", "have i got", "when is my",
    "what time is my", "anything booked", "anything scheduled", "mes rendez vous", "mes rdv", "mon rendez vous",
    "mon rdv", "j ai un rendez vous", "j ai un rdv", "j ai quelque chose", "c est a quelle heure", "quelle heure",
    "rdv mte3i", "rdv mta3i", "les rdv mte3i", "3andi rdv", "3andi chay", "chnowa 3andi", "مواعيدي", "موعدي",
    "المواعيد اللي عندي", "المواعيد متاعي", "الموعد متاعي", "عندي موعد", "عندي حاجه", "على قداش",
], max_gap=2, fuzzy=False)

QUESTION = PhraseSet(["?", "when", "what", "which", "do i", "have i", "quand", "quelle", "est ce", "c est",
                      "wa9tech", "9adech", "chnowa", "وقتاش", "قداش", "شنوه", "anehou", "انهو"], max_gap=1,
                     fuzzy=False)


def override(text: str, intent: str) -> str:
    """Return the intent to use (unchanged when no rule applies)."""
    toks = msg_tokens(text)
    if not toks:
        return intent
    if intent in ("yes", "no", "greeting", "goodbye", "human", "emergency", "medical_question"):
        return intent
    if CANCEL.match(toks):
        return "cancel"
    if MOVE.match(toks):
        return "reschedule"
    if intent not in ("my_appointments",) and MY_APPTS.match(toks) and \
            ("?" in text or "؟" in text or QUESTION.match(toks)):
        return "my_appointments"
    return intent
