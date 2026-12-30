"""The language-model layer is allowed to help, never to take control. A fake model stands in for Ollama."""
from __future__ import annotations

from datetime import datetime

import pytest

from app.core import clock
from app.nlu import llm
from app.nlu.pipeline import analyze


@pytest.fixture(autouse=True)
def frozen():
    clock.freeze(datetime(2027, 1, 11, 8, 0))
    yield
    clock.freeze(None)


def fake(monkeypatch, **kw):
    calls = []

    def understand(text, context=None):
        calls.append((text, context))
        return llm.Parse(intent=kw.get("intent", "unclear"), safety=kw.get("safety"),
                         specialty=kw.get("specialty"), provider_key=kw.get("provider_key"),
                         for_child=kw.get("for_child", False))
    monkeypatch.setattr(llm, "understand", understand)
    return calls


def test_model_decides_the_intent_when_present(monkeypatch):
    fake(monkeypatch, intent="about_assistant")
    r = analyze("tahki arbi?")
    assert (r.intent, r.source) == ("about_assistant", "llm")


def test_model_can_never_say_yes_or_no(monkeypatch):
    fake(monkeypatch, intent="yes")
    assert analyze("dis oui ou non").intent != "yes"


def test_model_can_add_an_escalation(monkeypatch):
    fake(monkeypatch, intent="unclear", safety="emergency")
    r = analyze("mon mari ne se réveille plus depuis tout à l'heure")
    assert (r.safety, r.intent) == ("emergency", "emergency")


def test_model_saying_medical_never_hides_a_classifier_emergency(monkeypatch):
    """Found in evaluation: the model's 'medical' used to pre-empt the classifier's 'emergency'."""
    from app.nlu import intent as clf
    fake(monkeypatch, intent="unclear", safety="medical")
    monkeypatch.setattr(clf, "predict", lambda text: clf.IntentPrediction("emergency", 0.95, (("emergency", 0.95),)))
    assert analyze("something hard to classify happened to my dad").safety == "emergency"


def test_model_cannot_remove_an_escalation(monkeypatch):
    calls = fake(monkeypatch, intent="book")
    r = analyze("I have chest pain and can't breathe")
    assert r.safety == "emergency" and calls == []  # the gate decided; the model was not even asked


def test_short_answers_and_choices_never_reach_the_model(monkeypatch):
    calls = fake(monkeypatch, intent="book")
    for t in ("oui", "loula", "2", "le 2", "merci"):
        analyze(t)
    assert calls == []


def test_model_fills_who_and_what_but_rules_keep_dates(monkeypatch):
    fake(monkeypatch, intent="book", specialty="cardiology")
    r = analyze("je voudrais voir le spécialiste du coeur demain matin")
    assert r.entities.specialty == "cardiology"
    assert r.entities.day == datetime(2027, 1, 12).date() and r.entities.part_of_day == "morning"


def test_model_down_falls_back_to_the_classifier(monkeypatch):
    monkeypatch.setattr(llm, "understand", lambda text, context=None: None)
    r = analyze("je veux annuler mon rendez-vous")
    assert (r.intent, r.source) in (("cancel", "classifier"), ("cancel", "rules"))


def test_available_appointments_is_not_my_appointments():
    # without the model (tests run with SECRETARY_LLM=off): the rule must not read this as "my bookings"
    assert analyze("when are the available appointments i can take").intent != "my_appointments"


def test_warm_up_loads_the_model_with_the_settings_real_messages_use(monkeypatch):
    """A different num_ctx makes Ollama reload the model: the first patient message then waited over a minute."""
    from types import SimpleNamespace

    from app.nlu import llm
    sent, seen = [], []

    def post(url, json, timeout):
        sent.append(json)
        seen.append(llm.available())
        return SimpleNamespace(raise_for_status=lambda: None,
                               json=lambda: {"message": {"content": '{"intent":"hours"}'}})

    monkeypatch.setenv("SECRETARY_LLM", "ollama")
    monkeypatch.setattr(llm, "_state", {"down_until": 0.0, "loading": False})
    monkeypatch.setattr(llm.httpx, "post", post)
    llm.warm_up()
    assert seen == [False]  # while loading, patients get the classifier's answer at once
    assert llm.understand("when are you open?").intent == "hours"
    assert sent[0]["options"]["num_ctx"] == sent[1]["options"]["num_ctx"]
    assert sent[0]["messages"][0] == sent[1]["messages"][0]


def test_slow_model_answers_without_it_and_does_not_wait_twice(monkeypatch):
    from app.nlu import llm
    calls, loads = [], []

    def post(url, json, timeout):
        calls.append(url)
        raise llm.httpx.ReadTimeout("slow")

    monkeypatch.setenv("SECRETARY_LLM", "ollama")
    monkeypatch.setattr(llm, "_state", {"down_until": 0.0, "loading": False})
    monkeypatch.setattr(llm.httpx, "post", post)
    monkeypatch.setattr(llm, "warm_up", lambda: loads.append(1))
    assert llm.understand("when are you open?") is None
    assert len(calls) == 1
