"""Build the demo database: staff, fictional patients and three weeks of appointments.

    python -m app.db.demo            # (re)create instance/secretary.db around today's date
    python -m app.db.demo --date 2027-01-11T08:00   # around a fixed date (evaluation / rehearsal)

ALL DATA IS FICTIONAL. Names are common Tunisian names combined at random; phone numbers are random.
Every appointment is created through the booking engine, so the demo calendar obeys the same rules
(no overlaps, working hours, holidays) as real bookings.
"""
from __future__ import annotations

import argparse
import random
from datetime import date, datetime, time, timedelta

from sqlalchemy import select

from app.booking import engine
from app.booking import errors as E
from app.booking.slots import free_slots_for_day
from app.core import clock
from app.core.clinic import get_clinic
from app.core.security import hash_password
from app.db.base import Database, get_db
from app.db.models import CANCELLED, COMPLETED, NO_SHOW, Appointment
from app.db.seed import add_dependant, create_patient_account, create_staff, get_user, sync_providers

# Demo logins (local prototype only). Also listed in docs/DEMO_ACCOUNTS.md.
STAFF = [
    # username, password, role, first, last, provider
    ("admin", "Admin2027!", "admin", "Hela", "Mansour", None),
    ("accueil", "Accueil2027!", "receptionist", "Rim", "Ben Hassine", None),
    ("accueil2", "Accueil2027!", "receptionist", "Aymen", "Chebbi", None),
    ("dr.bensalah", "Docteur2027!", "doctor", "Amira", "Ben Salah", "ben_salah"),
    ("dr.trabelsi", "Docteur2027!", "doctor", "Karim", "Trabelsi", "trabelsi"),
    ("dr.haddad", "Docteur2027!", "doctor", "Leila", "Haddad", "haddad"),
    ("dr.jaziri", "Docteur2027!", "doctor", "Sami", "Jaziri", "jaziri"),
    ("dr.gharbi", "Docteur2027!", "doctor", "Nour", "Gharbi", "gharbi"),
]
DEMO_PATIENT = dict(phone="22123456", password="Patient2027!", first_name="Sami", last_name="Ben Amor",
                    sex="M", date_of_birth=date(1988, 4, 12), email="sami.benamor@example.com",
                    insurance="cnam", cnam_number="1234567890", preferred_lang="fr")
PATIENT_PASSWORD = "Patient2027!"
N_PATIENTS = 350
MAX_UPCOMING = 2  # seeded patients get at most 2 future visits (the real limit is 3), so the demo patient can still book

MALE = ["Mohamed", "Ahmed", "Youssef", "Amine", "Mehdi", "Bilel", "Wassim", "Hamza", "Skander", "Aziz",
        "Firas", "Oussema", "Khalil", "Nizar", "Habib", "Slim"]
FEMALE = ["Ines", "Mariem", "Sarra", "Yasmine", "Rania", "Salma", "Hiba", "Asma", "Emna", "Olfa", "Fatma",
          "Nadia", "Souha", "Amel", "Molka", "Chaima"]
LAST = ["Mejri", "Jlassi", "Hammami", "Dridi", "Ayari", "Khelifi", "Mabrouk", "Saidi", "Zouari", "Ferchichi",
        "Ben Youssef", "Chaouch", "Masmoudi", "Bouslama", "Kchaou", "Sassi", "Baccouche", "Hamdi", "Ouertani",
        "Ben Romdhane"]
CHILD_M = ["Adam", "Yassine", "Ayoub", "Iyed", "Rayen"]
CHILD_F = ["Lina", "Eya", "Malek", "Sirine", "Jana"]
REASONS = [None, None, None, "control", "renouvellement ordonnance", "certificat médical", "suivi tension",
           "bilan annuel", "vaccin", "eczéma", "toux persistante", "douleur au dos"]


def build(db: Database, around: datetime, seed: int = 2027) -> dict:
    rng = random.Random(seed)
    clinic = get_clinic()
    db.drop_all()
    db.create_all()
    sync_providers(db)

    staff_ids = {}
    for username, pw, role, first, last, prov in STAFF:
        staff_ids[username] = create_staff(db, username=username, password=pw, role=role, first_name=first,
                                           last_name=last, provider_key=prov,
                                           email=f"{username.replace('.', '_')}@lesoliviers.example")
    reception = get_user(db, staff_ids["accueil"])

    pw_hash = hash_password(PATIENT_PASSWORD)
    patients: list[int] = []  # patient ids (people receiving care)
    children: list[int] = []
    uid, pid = create_patient_account(db, password_hash=pw_hash, **DEMO_PATIENT)
    patients.append(pid)
    kid = add_dependant(db, uid, first_name="Lina", last_name="Ben Amor", sex="F", date_of_birth=date(2019, 9, 3))
    children.append(kid)
    used_phones = {DEMO_PATIENT["phone"]}
    for i in range(N_PATIENTS):
        sex = rng.choice("MF")
        first = rng.choice(MALE if sex == "M" else FEMALE)
        last = rng.choice(LAST)
        phone = None
        while phone is None or phone in used_phones:
            phone = rng.choice("2459") + "".join(rng.choice("0123456789") for _ in range(7))
        used_phones.add(phone)
        dob = date(rng.randint(1950, 2005), rng.randint(1, 12), rng.randint(1, 28))
        lang = rng.choices(["fr", "ar", "arabizi", "en"], weights=[45, 25, 25, 5])[0]
        uid, pid = create_patient_account(
            db, phone=phone, password="", password_hash=pw_hash, first_name=first, last_name=last, sex=sex,
            date_of_birth=dob, insurance=rng.choices(["cnam", "mutuelle", "none"], weights=[70, 15, 15])[0],
            preferred_lang=lang, email=None,
        )
        patients.append(pid)
        n_kids = rng.choice([0, 1, 1, 2]) if 25 <= (around.year - dob.year) <= 45 else 0
        for _ in range(n_kids):
            csex = rng.choice("MF")
            children.append(add_dependant(db, uid, first_name=rng.choice(CHILD_M if csex == "M" else CHILD_F),
                                          last_name=last, sex=csex,
                                          date_of_birth=date(rng.randint(2012, 2025), rng.randint(1, 12), 15)))

    # Appointments from 7 days before to 14 days after `around`, booked "the day before" so the
    # engine accepts past dates; then past ones get a realistic outcome.
    fill = {"general": 0.55, "paediatrics": 0.45, "cardiology": 0.5, "dermatology": 0.45, "nursing": 0.5}
    made = 0
    upcoming: dict[int, int] = {}
    reserved = set(patients[:1]) | set(children[:1])  # the demo family starts with an empty calendar
    for offset in range(-7, 15):
        day = around.date() + timedelta(days=offset)
        with clock.frozen(datetime.combine(day, time(7, 0))):
            for prov in clinic.providers.values():
                services = [s for s in clinic.services.values() if prov.specialty in s.specialties]
                pool = children if prov.specialty == "paediatrics" else patients
                main = "blood_sample" if prov.kind == "nurse" else "consultation"
                svc = clinic.services[main]
                for slot in free_slots_for_day_safe(db, clinic, prov, svc, day):
                    if rng.random() > fill[prov.specialty]:
                        continue
                    service = svc if prov.kind == "nurse" else rng.choices(
                        services, weights=[3 if s.code == "consultation" else 1 for s in services])[0]
                    future = slot.start >= around
                    choices = [p for p in pool if p not in reserved
                               and (not future or upcoming.get(p, 0) < MAX_UPCOMING)]
                    if not choices:
                        continue
                    who = rng.choice(choices)
                    try:
                        engine.book(patient_id=who, provider_key=prov.key, service_code=service.code,
                                    start=slot.start, actor=reception, channel=rng.choice(["chat", "staff", "portal"]),
                                    reason=rng.choice(REASONS), db=db, notify=False)
                        made += 1
                        if future:
                            upcoming[who] = upcoming.get(who, 0) + 1
                    except E.BookingError:
                        pass  # slot taken by a longer service, or patient busy — skip
    # Outcomes for past appointments; a few cancellations in the future.
    with db.session() as s:
        for a in s.execute(select(Appointment)).scalars():
            if a.end <= around:
                a.status = rng.choices([COMPLETED, NO_SHOW, CANCELLED], weights=[88, 6, 6])[0]
            elif rng.random() < 0.05:
                a.status, a.cancelled_at, a.cancel_reason = CANCELLED, around, "empêchement"
    return {"staff": len(STAFF), "patients": len(patients), "children": len(children), "appointments": made}


def free_slots_for_day_safe(db: Database, clinic, prov, svc, day: date):
    with db.session() as s:
        return free_slots_for_day(s, clinic, prov, svc, day, staff=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="build the calendar around this moment (default: now)")
    args = ap.parse_args()
    around = datetime.fromisoformat(args.date) if args.date else clock.now()
    stats = build(get_db(), around)
    overlaps = engine.find_overlaps()
    print(f"Demo database ready around {around:%Y-%m-%d %H:%M}: {stats}; overlaps: {len(overlaps)}")


if __name__ == "__main__":
    main()
