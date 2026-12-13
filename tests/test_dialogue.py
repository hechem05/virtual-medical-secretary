"""End-to-end dialogue tests: text in → reply + database effects (clock frozen Mon 11 Jan 2027 08:00)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select

from app.booking import engine
from app.db.models import Appointment, Ticket
from app.db.seed import add_dependant
from app.services.chat import handle_message


class Chat:
    def __init__(self, db, user):
        self.db, self.user, self.conv = db, user, None
        self.actions: list[str] = []

    def say(self, text: str):
        self.conv, r = handle_message(text, self.user, conversation_id=self.conv, db=self.db)
        self.actions.append(r.action)
        return r


def _count(db, model, *where):
    with db.session() as s:
        return s.execute(select(func.count()).select_from(model).where(*where)).scalar_one()


def test_full_booking_french(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    r = c.say("Bonjour, je voudrais un rendez-vous avec un généraliste demain matin")
    assert r.action == "propose_slots" and r.lang == "fr"
    assert "12 janvier" in r.text or "mardi" in r.text.lower()
    r = c.say("le 2")
    assert r.action == "ask_confirmation"
    assert _count(db, Appointment) == 0          # nothing booked before the yes
    r = c.say("oui")
    assert r.action == "booked"
    appts = engine.upcoming_for_account(user.id, db=db)
    assert len(appts) == 1 and appts[0].start.date().isoformat() == "2027-01-12" and appts[0].start.hour < 13
    assert appts[0].ref in r.text


def test_darija_booking_exact_time(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    r = c.say("n7eb rdv m3a Dr Ben Salah nhar el khmis 3al 10")
    assert r.action == "ask_confirmation", r.text
    assert c.say("ey").action == "booked"
    a = engine.upcoming_for_account(user.id, db=db)[0]
    assert a.start == datetime(2027, 1, 14, 10, 0) and a.provider_key == "ben_salah"


def test_arabic_asks_for_specialty_then_books(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    r = c.say("نحب نحجز موعد")
    assert r.action == "ask_missing_info" and r.lang == "ar"
    assert c.say("1").action == "propose_slots"
    assert c.say("1").action == "ask_confirmation"
    assert c.say("إيه").action == "booked"


def test_no_then_change_of_mind(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    c.say("appointment with a GP tomorrow")
    c.say("1")
    r = c.say("no, Thursday afternoon instead")
    assert r.action == "propose_slots"
    assert "Thursday" in r.text or "14" in r.text
    c.say("1")
    assert c.say("yes").action == "booked"
    a = engine.upcoming_for_account(user.id, db=db)[0]
    assert a.start.date().isoformat() == "2027-01-14" and a.start.hour >= 14


def test_refusal_books_nothing(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    c.say("rdv généraliste demain")
    c.say("1")
    assert c.say("non").action == "no_change"
    assert _count(db, Appointment) == 0


def test_cancel_and_reschedule(db, make_patient):
    user, pid = make_patient()
    a = engine.book(patient_id=pid, provider_key="trabelsi", service_code="consultation",
                    start=datetime(2027, 1, 13, 9, 0), actor=user, db=db)
    c = Chat(db, user)
    r = c.say("je veux déplacer mon rendez-vous à vendredi")
    # Dr Trabelsi doesn't work on Fridays → says so, offers the next days (never earlier than Friday)
    assert r.action == "propose_slots"
    assert "vendredi" in r.text
    r = c.say("1")
    assert r.action == "ask_confirmation"
    assert c.say("oui").action == "rescheduled"
    moved = engine.upcoming_for_account(user.id, db=db)[0]
    assert moved.ref == a.ref and moved.start.date() >= datetime(2027, 1, 15).date()
    c2 = Chat(db, user)
    assert c2.say(f"annuler {a.ref}").action == "ask_confirmation"
    assert c2.say("oui").action == "cancelled"
    assert engine.upcoming_for_account(user.id, db=db) == []


def test_too_late_to_cancel_is_said_before_asking(db, make_patient):
    user, pid = make_patient()
    engine.book(patient_id=pid, provider_key="ben_salah", service_code="consultation",
                start=datetime(2027, 1, 11, 9, 30), actor=user, db=db)
    r = Chat(db, user).say("je veux annuler mon rendez-vous")
    assert r.action == "no_change" and "2 heures" in r.text


def test_someone_elses_reference(db, make_patient):
    owner, pid = make_patient()
    a = engine.book(patient_id=pid, provider_key="trabelsi", service_code="consultation",
                    start=datetime(2027, 1, 13, 9, 0), actor=owner, db=db)
    other, _ = make_patient()
    r = Chat(db, other).say(f"cancel {a.ref}")
    assert r.action == "no_change"
    assert len(engine.upcoming_for_account(owner.id, db=db)) == 1


def test_emergency_stops_booking_and_alerts_staff(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    c.say("rdv généraliste demain")
    r = c.say("mon père a une douleur dans la poitrine et il n'arrive pas à respirer")
    assert r.action == "emergency" and "190" in r.text
    assert _count(db, Ticket, Ticket.kind == "emergency") == 1
    assert c.say("oui").action != "booked"
    assert _count(db, Appointment) == 0


def test_medical_question_escalated_booking_continues(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    c.say("appointment with a GP tomorrow")
    r = c.say("can I take ibuprofen before coming?")
    assert r.action == "escalated_medical"
    assert "1." in r.text                      # the slot list is shown again
    assert _count(db, Ticket, Ticket.kind == "medical") == 1
    c.say("1")
    assert c.say("yes").action == "booked"


def test_faq_answers_from_clinic_data(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    assert "08:00" in c.say("what are your opening hours?").text
    assert "50" in c.say("combien coûte une consultation ?").text
    assert c.actions == ["answer_faq", "answer_faq"]


def test_two_misunderstandings_offer_human(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    c.say("who won the football match")
    r = c.say("what's the weather on mars")
    assert "reception" in r.text.lower()
    r = c.say("yes")
    assert r.action == "handoff_human"
    assert _count(db, Ticket, Ticket.kind == "human") == 1


def test_child_booking_paediatrics(db, make_patient):
    user, _ = make_patient()
    add_dependant(db, user.id, first_name="Lina", last_name="Patient", sex="F", date_of_birth=None)
    c = Chat(db, user)
    r = c.say("rdv pédiatre pour ma fille mardi")
    assert r.action == "propose_slots", r.text
    c.say("1")
    r = c.say("oui")
    assert r.action == "booked"
    a = engine.upcoming_for_account(user.id, db=db)[0]
    assert a.patient_name.startswith("Lina") and a.provider_key == "haddad"


def test_holiday_and_sunday(db, make_patient):
    user, _ = make_patient()
    r = Chat(db, user).say("appointment with a GP on Sunday")
    assert r.action == "propose_slots" and "closed" in r.text.lower()


def test_not_logged_in(db):
    r = Chat(db, None).say("je veux un rendez-vous demain")
    assert "connectez" in r.text
    assert Chat(db, None).say("quelle est votre adresse").action == "answer_faq"


def test_short_answer_keeps_conversation_language(db, make_patient):
    user, _ = make_patient()
    c = Chat(db, user)
    assert c.say("n7eb rdv m3a tbib 3am ghodwa sbe7").lang == "arabizi"
    r = c.say("1")
    assert r.lang == "arabizi" and "استشارة" not in r.text       # French medical words, Latin script
    r = c.say("oui")
    assert r.action == "booked" and r.lang == "arabizi"
