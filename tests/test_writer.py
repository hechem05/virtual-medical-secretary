"""The AI reply writer: facts and safety texts can never be changed by the model."""
from app.dialogue import writer


def fake_model(monkeypatch, output: str):
    calls = []

    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": output}}

    def post(url, json, timeout):
        calls.append(json)
        return R()

    monkeypatch.setattr(writer.llm, "available", lambda: True)
    monkeypatch.setattr(writer.httpx, "post", post)
    return calls


def test_natural_wording_is_used_when_facts_are_kept(monkeypatch):
    fake_model(monkeypatch, "Sure! A consultation costs 50 TND.")
    assert writer.write("The consultation fee is 50 TND.", "answer_faq", "en", "price?") == \
        "Sure! A consultation costs 50 TND."


def test_swapped_or_invented_numbers_fall_back_to_the_template(monkeypatch):
    draft = "Your appointment is on 12/05 at 14:30 for 50 TND."
    for bad in ("Your appointment is on 05/12 at 14:30 for 12 TND.",   # numbers swapped
                "Your appointment is on 12/05 at 15:30 for 50 TND.",   # time changed
                "Your appointment is at 14:30 for 50 TND.",             # date dropped
                "Sure! 12/05 at 14:30, 50 TND, about 20 minutes."):     # number added
        fake_model(monkeypatch, bad)
        assert writer.write(draft, "answer_faq", "en", "x") == draft


def test_safety_and_booking_texts_are_never_rewritten(monkeypatch):
    calls = fake_model(monkeypatch, "anything")
    for action in ("emergency", "escalated_medical", "booked", "cancelled"):
        assert writer.write("Call SAMU 190 now.", action, "en", "x") == "Call SAMU 190 now."
    assert calls == []


def test_tunisian_keeps_the_template(monkeypatch):
    calls = fake_model(monkeypatch, "anything")
    assert writer.write("Behi.", "answer_faq", "arabizi", "x") == "Behi."
    assert writer.write("باهي.", "answer_faq", "ar", "x") == "باهي."
    assert calls == []


def test_the_list_of_times_is_never_given_to_the_model(monkeypatch):
    calls = fake_model(monkeypatch, "Of course, here are the next free times:")
    draft = ("Here are the next available times:\n1. Monday 11 January 2027 at 09:00 — Dr A\n"
             "2. Monday 11 January 2027 at 09:30 — Dr A\nReply with the number (1, 2).")
    out = writer.write(draft, "propose_slots", "en", "hello")
    assert out.splitlines()[1:] == draft.splitlines()[1:]
    assert "09:00" not in calls[0]["messages"][1]["content"]


def test_model_text_that_sounds_medical_is_rejected(monkeypatch):
    fake_model(monkeypatch, "Hello! You should take paracetamol for that.")
    assert writer.write("Hello! How can I help?", "greeting", "en", "hi") == "Hello! How can I help?"


def test_model_down_sends_the_template(monkeypatch):
    monkeypatch.setattr(writer.llm, "available", lambda: False)
    assert writer.write("Hello!", "greeting", "en", "hi") == "Hello!"
