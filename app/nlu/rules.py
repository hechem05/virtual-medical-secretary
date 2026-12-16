"""Deterministic intent rules for unambiguous action words, applied after the classifier.

A statistical model trained on templates confuses "move my appointment" with "book an appointment"
(evaluation #1). Verbs such as annuler / cancel / نلغي / fas5ouli or déplacer / reporter / نأجل / n2ajel
leave no doubt, so they decide. Order: cancel > reschedule > my_appointments."""
from __future__ import annotations

from app.nlu.lexicon import PhraseSet, msg_tokens

CANCEL = PhraseSet([
    "cancel", "cancelling", "canceling", "call off", "delete my", "remove my", "retirer mon", "retirez mon",
    "retirer le", "enlever mon", "enlevez", "remove my appointment", "delete my appointment",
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
    "n2a5er", "na5er", "nwa5er", "a5arli", "n7arek", "7arkouli", "نقدم", "نقدم موعدي", "different slot",
    "another slot", "autre creneau", "un autre creneau", "موعد جديد", "ما عادش نجم نجي", "ma3adech najem nji",
], max_gap=2, fuzzy=False)

MY_APPTS = PhraseSet([
    "my appointments", "my appointment", "my booking", "my bookings", "do i have", "have i got", "when is my",
    "what time is my", "anything booked", "anything scheduled", "mes rendez vous", "mes rdv", "mon rendez vous",
    "mon rdv", "j ai un rendez vous", "j ai un rdv", "j ai quelque chose", "c est a quelle heure",
    "mon rdv est a quelle heure",
    "rdv mte3i", "rdv mta3i", "les rdv mte3i", "3andi rdv", "3andi chay", "chnowa 3andi", "مواعيدي",
    "المواعيد اللي عندي", "المواعيد متاعي", "عندي موعد", "عندي حاجه", "all the visits i booked",
    "slot reserved for me", "liste de mes", "mes reservations", "date du rendez vous", "deja un creneau",
], max_gap=2, fuzzy=False)

QUESTION = PhraseSet(["?", "when", "what", "which", "do i", "have i", "quand", "quelle", "est ce", "c est",
                      "wa9tech", "9adech", "chnowa", "وقتاش", "قداش", "شنوه", "anehou", "انهو"], max_gap=1,
                     fuzzy=False)


# FAQ words: "what should I bring for my appointment" is about documents, not about listing appointments
FAQ_WORDS = PhraseSet(["bring", "apporter", "ramener", "documents", "papers", "papiers", "price", "prix",
                       "cost", "open", "close", "ouvrez", "fermez", "address", "adresse", "where", "ou",
                       "نجيب", "قداش السوم", "وين", "njib", "win"], max_gap=1, fuzzy=False)
# "when are the AVAILABLE appointments?" asks for free times (book), not for the patient's own bookings
AVAILABLE = PhraseSet(["available", "availability", "free", "open slots", "disponible", "disponibles", "dispo",
                       "libre", "libres", "far8in", "fer8in", "فارغين", "متاحه"], max_gap=0, fuzzy=False)
HUMAN = PhraseSet(["real person", "human", "a person", "someone from reception", "talk to someone",
                   "speak to someone", "agent", "humain", "une vraie personne", "quelqu un de l accueil",
                   "parler a quelqu un", "la secretaire", "receptionist", "nkalem 7ad", "n7ki m3a 7ad",
                   "نحكي مع حد", "نكلم حد", "عبد حقيقي", "انسان"], max_gap=2, fuzzy=False)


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
    if intent == "my_appointments" and AVAILABLE.match(toks):
        return "book"  # asks which free times exist
    if HUMAN.match(toks) and intent in ("unknown", "out_of_scope", "book", "services", "doctors"):
        return "human"
    if intent not in ("my_appointments",) and MY_APPTS.match(toks) and not FAQ_WORDS.match(toks) and \
            not AVAILABLE.match(toks) and \
            ("?" in text or "؟" in text or QUESTION.match(toks)):
        return "my_appointments"
    return intent
