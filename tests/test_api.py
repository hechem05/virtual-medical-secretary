"""API tests through FastAPI's TestClient: accounts, roles, privacy between patients, booking, inbox."""
from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.db.seed import create_staff


@pytest.fixture()
def client(db):
    with TestClient(app) as c:
        yield c


def _code(client, phone: str) -> str:
    sms = client.get("/auth/demo-sms", params={"phone": phone}).json()
    return re.search(r"\b(\d{6})\b", sms[0]["text"]).group(1)


def _register(client, phone="22 123 999", lang="fr", first="Amel"):
    r = client.post("/auth/register", json={"phone": phone, "password": "Secret2027", "first_name": first,
                                            "last_name": "Test", "sex": "F", "date_of_birth": "1990-05-04",
                                            "insurance": "cnam", "preferred_lang": lang, "consent": True})
    assert r.status_code == 200, r.text
    r = client.post("/auth/verify", json={"phone": phone, "code": _code(client, phone)})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _staff(client, db, role="receptionist", username="rim", provider_key=None):
    create_staff(db, username=username, password="Staff2027x", role=role, first_name="S", last_name=role,
                 provider_key=provider_key)
    r = client.post("/auth/login", json={"login": username, "password": "Staff2027x"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_register_verify_login(client):
    _register(client)
    r = client.post("/auth/login", json={"login": "+216 22 123 999", "password": "Secret2027"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "patient"


def test_registration_rules(client):
    base = {"phone": "22123998", "password": "Secret2027", "first_name": "A", "last_name": "B", "consent": True}
    assert client.post("/auth/register", json={**base, "phone": "12345"}).status_code == 422
    assert client.post("/auth/register", json={**base, "password": "short"}).status_code == 422
    assert client.post("/auth/register", json={**base, "consent": False}).status_code == 422
    client.post("/auth/register", json=base)
    assert client.post("/auth/verify", json={"phone": "22123998", "code": "000000"}).status_code == 400
    # unverified account cannot log in
    assert client.post("/auth/login", json={"login": "22123998", "password": "Secret2027"}).status_code == 403


def test_lockout_after_five_failures(client):
    _register(client)
    for _ in range(5):
        assert client.post("/auth/login", json={"login": "22123999", "password": "wrong"}).status_code == 401
    r = client.post("/auth/login", json={"login": "22123999", "password": "Secret2027"})
    assert r.status_code == 423


def test_password_reset(client):
    _register(client)
    client.post("/auth/forgot", json={"phone": "22123999"})
    r = client.post("/auth/reset", json={"phone": "22123999", "code": _code(client, "22123999"),
                                         "new_password": "Nouveau2027"})
    assert r.status_code == 200
    assert client.post("/auth/login", json={"login": "22123999", "password": "Nouveau2027"}).status_code == 200


def test_roles_are_enforced(client, db):
    h = _register(client)
    assert client.get("/staff/dashboard", headers=h).status_code == 403
    assert client.get("/admin/audit", headers=h).status_code == 403
    rec = _staff(client, db)
    assert client.get("/staff/dashboard", headers=rec).status_code == 200
    assert client.get("/admin/audit", headers=rec).status_code == 403
    assert client.get("/me", headers=rec).status_code == 403
    assert client.get("/staff/dashboard").status_code == 401


def test_chat_booking_and_patient_privacy(client, db):
    h1 = _register(client, "22123999")
    r = client.post("/chat", headers=h1, json={"text": "rdv généraliste demain matin"}).json()
    assert r["action"] == "propose_slots"
    conv = r["conversation_id"]
    client.post("/chat", headers=h1, json={"text": "1", "conversation_id": conv})
    r = client.post("/chat", headers=h1, json={"text": "oui", "conversation_id": conv}).json()
    assert r["action"] == "booked"
    ref = r["data"]["ref"]
    assert client.get("/me/appointments", headers=h1).json()["upcoming"][0]["ref"] == ref
    # a second patient can neither see nor cancel it, and cannot continue patient 1's conversation
    h2 = _register(client, "22123888", first="Other")
    assert client.get("/me/appointments", headers=h2).json()["upcoming"] == []
    assert client.post(f"/me/appointments/{ref}/cancel", headers=h2).status_code == 404
    r = client.post("/chat", headers=h2, json={"text": "oui", "conversation_id": conv}).json()
    assert r["conversation_id"] != conv
    # confirmation SMS
    assert any(m["kind"] == "confirmation" for m in client.get("/auth/demo-sms", params={"phone": "22123999"}).json())


def test_new_conversation_does_not_resume_the_old_one(client, db):
    h = _register(client, "22123777")
    first = client.post("/chat", headers=h, json={"text": "rdv généraliste demain matin"}).json()
    # no id: the patient resumes where they were; with the button: a new conversation, old booking forgotten
    assert client.post("/chat", headers=h, json={"text": "bonjour"}).json()["conversation_id"] == \
        first["conversation_id"]
    new = client.post("/chat", headers=h, json={"text": "1", "new_conversation": True}).json()
    assert new["conversation_id"] != first["conversation_id"]
    assert new["action"] != "ask_confirmation"
    assert client.get("/chat/history", headers=h).json()["conversation_id"] == new["conversation_id"]


def test_emergency_ticket_reaches_staff_dashboard(client, db):
    h = _register(client)
    r = client.post("/chat", headers=h, json={"text": "j'ai une douleur thoracique très forte"}).json()
    assert r["action"] == "emergency" and "190" in r["text"]
    rec = _staff(client, db)
    dash = client.get("/staff/dashboard", headers=rec).json()
    assert len(dash["emergencies"]) == 1
    tid = dash["emergencies"][0]["id"]
    detail = client.get(f"/staff/tickets/{tid}", headers=rec).json()
    assert any("thoracique" in m["text"] for m in detail["transcript"])
    client.post(f"/staff/tickets/{tid}/ack", headers=rec)
    assert client.get("/staff/dashboard", headers=rec).json()["emergencies"] == []


def test_medical_ticket_doctor_reply_reaches_patient(client, db):
    h = _register(client)
    client.post("/chat", headers=h, json={"text": "est-ce que je peux prendre du doliprane avec mon traitement ?"})
    rec = _staff(client, db)
    doc = _staff(client, db, role="doctor", username="dr.test", provider_key="ben_salah")
    t = client.get("/staff/tickets?status=active", headers=rec).json()[0]
    assert t["kind"] == "medical"
    # reception may not answer a medical question, only assign it
    assert client.post(f"/staff/tickets/{t['id']}/reply", headers=rec, json={"text": "x"}).status_code == 403
    doctor_id = client.get("/staff/doctors", headers=rec).json()[0]["user_id"]
    client.post(f"/staff/tickets/{t['id']}/assign", headers=rec, json={"doctor_user_id": doctor_id})
    r = client.post(f"/staff/tickets/{t['id']}/reply", headers=doc,
                    json={"text": "Merci de venir en consultation pour en parler."})
    assert r.status_code == 200
    msgs = client.get("/me/messages", headers=h).json()
    assert msgs["unread"] == 1 and msgs["threads"][0]["replies"][0]["author_role"] == "doctor"


def test_staff_books_and_checks_in(client, db):
    _register(client)
    rec = _staff(client, db)
    p = client.get("/staff/patients", params={"q": "22123999"}, headers=rec).json()[0]
    slot = client.get("/slots", params={"specialty": "general"}, headers=rec).json()[0]
    r = client.post("/staff/appointments", headers=rec, json={"patient_id": p["patient_id"],
                    "provider_key": slot["provider_key"], "service_code": "consultation", "start": slot["start"]})
    assert r.status_code == 200, r.text
    ref = r.json()["ref"]
    # same slot again → 409
    r2 = client.post("/staff/appointments", headers=rec, json={"patient_id": p["patient_id"],
                     "provider_key": slot["provider_key"], "service_code": "consultation", "start": slot["start"]})
    assert r2.status_code == 409
    assert client.post(f"/staff/appointments/{ref}/status", headers=rec,
                       json={"status": "checked_in"}).json()["status"] == "checked_in"
    cal = client.get("/staff/calendar", params={"day": slot["start"][:10]}, headers=rec).json()
    assert any(a["ref"] == ref for col in cal["columns"] for a in col["appointments"])


def test_admin_config_validation(client, db):
    adm = _staff(client, db, role="admin", username="boss")
    cfg = client.get("/admin/clinic-config", headers=adm).json()["yaml"]
    bad = client.put("/admin/clinic-config", headers=adm, json={"yaml": "clinic: [broken"})
    assert bad.status_code == 422
    assert client.get("/admin/clinic-config", headers=adm).json()["yaml"] == cfg
    assert client.get("/admin/analytics", headers=adm).status_code == 200
