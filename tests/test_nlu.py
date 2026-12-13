"""NLU development tests (Claude's own examples — the held-out sets are only used by the evaluation)."""
from __future__ import annotations

from datetime import date, datetime, time

import pytest

from app.core import clock
from app.nlu import smalltalk
from app.nlu.entities import extract
from app.nlu.language import detect
from app.nlu.normalize import find_refs, norm
from app.nlu.pipeline import analyze

NOW = datetime(2027, 1, 11, 8, 0)  # Monday


@pytest.fixture(autouse=True)
def frozen():
    clock.freeze(NOW)
    yield
    clock.freeze(None)


@pytest.mark.parametrize("text,lang", [
    ("I would like an appointment tomorrow", "en"), ("Je voudrais un rendez-vous demain", "fr"),
    ("نحب موعد غدوة", "ar"), ("n7eb rdv ghodwa", "arabizi"), ("nheb rdv demain svp", "arabizi"),
    ("annuler OLV-7K3PQ2 svp", "fr"), ("3andi rdv?", "arabizi"), ("what time do you open", "en"),
])
def test_language(text, lang):
    assert detect(text) == lang


def test_normalisation_protects_times_and_refs():
    assert norm("n7eb rdv 3al 10h30") == "nheb rdv aal 10h30"
    assert find_refs("annuler olv 7k3pq2 stp") == ["OLV-7K3PQ2"]


@pytest.mark.parametrize("text,expected", [
    ("demain matin", {"day": date(2027, 1, 12), "part_of_day": "morning"}),
    ("ghodwa la3chiya", {"day": date(2027, 1, 12), "part_of_day": "afternoon"}),
    ("ba3d ghodwa", {"day": date(2027, 1, 13)}),
    ("nhar el khmis 3al 10 w nos", {"day": date(2027, 1, 14), "at_time": time(10, 30)}),
    ("next Tuesday at 3pm", {"day": date(2027, 1, 12), "at_time": time(15, 0)}),
    ("lundi", {"day": date(2027, 1, 11)}),          # today is Monday
    ("lundi prochain", {"day": date(2027, 1, 18)}),
    ("le 15 janvier vers 14h30", {"day": date(2027, 1, 15), "at_time": time(14, 30)}),
    ("15/01 à 9h", {"day": date(2027, 1, 15), "at_time": time(9, 0)}),
    ("الخميس على الساعة 11", {"day": date(2027, 1, 14), "at_time": time(11, 0)}),
    ("après 15h", {"not_before": time(15, 0)}),
    ("la semaine prochaine", {"day_from": date(2027, 1, 18)}),
    ("ma fille a 3 ans", {"for_child": True}),
])
def test_dates_and_times(text, expected):
    e = extract(text)
    for k, v in expected.items():
        assert getattr(e, k) == v, (k, e.as_dict())


@pytest.mark.parametrize("text", [
    "déplacer mon rendez-vous de demain à jeudi après-midi", "move my appointment from tomorrow to Thursday",
    "n7eb nbadel rdv mel ghodwa lel khmis", "نحب نبدل الموعد من غدوة للخميس",
])
def test_move_from_one_day_to_another(text):
    e = extract(text)
    assert (e.from_day, e.day) == (date(2027, 1, 12), date(2027, 1, 14)), e.as_dict()


def test_tbib_3am_is_not_3_am():
    assert extract("tbib 3am ghodwa").at_time is None


def test_three_years_old_is_not_a_time():
    assert extract("ma fille a 3 ans").at_time is None


@pytest.mark.parametrize("text,provider,specialty,service", [
    ("rdv avec Dr Ben Salah", "ben_salah", None, None), ("tbib el 9alb", None, "cardiology", None),
    ("ECG please", None, "cardiology", "ecg"), ("prise de sang samedi", None, "nursing", "blood_sample"),
    ("vaccin pour ma fille", None, "paediatrics", "child_checkup"), ("طبيب الأطفال", None, "paediatrics", None),
    ("dermato", None, "dermatology", None), ("n7eb rdv m3a tbib 3am", None, "general", None),
])
def test_doctor_specialty_service(text, provider, specialty, service):
    e = extract(text)
    assert (e.provider_key, e.specialty, e.service) == (provider, specialty, service)


@pytest.mark.parametrize("text,label", [
    ("oui", "yes"), ("ey", "yes"), ("behi", "yes"), ("ok parfait", "yes"), ("باهي", "yes"),
    ("non", "no"), ("la", "no"), ("le merci", "no"), ("لا", "no"),
    ("bonjour", "greeting"), ("aslema", "greeting"), ("عسلامة", "greeting"),
    ("merci", "goodbye"), ("y3aychek", "goodbye"), ("thanks bye", "goodbye"), ("يعيشك", "goodbye"),
    ("je veux un rdv", None),
])
def test_smalltalk(text, label):
    assert smalltalk.classify(text) == label


@pytest.mark.parametrize("text,intent", [
    ("Je voudrais un rendez-vous avec un généraliste demain matin", "book"),
    ("n7eb nbatel rdv mte3i", "cancel"), ("can I move my appointment to Friday", "reschedule"),
    ("wa9tech t7ellou nhar es sebt", "hours"), ("9adech el consultation", "prices"),
    ("vous acceptez la CNAM ?", "insurance"), ("شنوة نجيب معايا للموعد", "documents"),
    ("when is my appointment", "my_appointments"), ("je veux parler à une vraie personne", "human"),
    ("who won the match yesterday", "out_of_scope"), ("where is the clinic", "address"),
    ("I have chest pain", "emergency"), ("can I take ibuprofen", "medical_question"),
])
def test_pipeline_intents(text, intent):
    r = analyze(text)
    assert r.intent == intent, (r.intent, r.confidence, r.ranking)
