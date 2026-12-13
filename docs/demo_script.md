# Demo script (≈ 12 minutes) · Script de démonstration

*Prototype — fictional clinic and patients.* Every line below was rehearsed on a fresh demo database
with the frozen clock. The booking references (`OLV-…`) will differ on your machine.

## Before the demo
```powershell
python run.py --demo --frozen
```
- `--demo` rebuilds the demo data; `--frozen` sets the clock to **Monday 11 January 2027, 08:00**.
- Open three windows:
  1. the patient app at http://localhost:8501;
  2. the staff app at http://localhost:8502, logged in as `accueil` / `Accueil2027!`;
  3. a second staff window (private window) for `dr.bensalah` / `Docteur2027!`.

---

## 1. Visitor questions, no account (1 min)
In the patient app, open the **Ask a question (no account)** tab.

| Type | Expected |
|---|---|
| `Vous êtes ouverts le samedi ?` | Saturday 16 January: open 08:00–13:00 |
| `وين تجيكم بالضبط؟` | the address in Tunisian Arabic |

**Point to make:** the answers come from the clinic file (`clinic.yaml`), not from a generative
model, so they cannot be invented.

## 2. Booking in Arabizi (2 min)
Log in as the patient: `22 123 456` / `Patient2027!` (Sami Ben Amor). Open **💬 Assistant**.

| Type | Expected |
|---|---|
| `aslema n7eb rdv 3and tbib 3am ghodwa sbe7` | 3 free times on Tuesday 12 January, with Dr Ben Salah, replied in Arabizi |
| `loula` | summary: consultation, date, patient, 50 TND, "N7jez? (ey / le)" |
| `ey` | ✅ booked, with a reference; the SMS appears under **📱 SMS (demo)** |

**Points to make:**
- "tbib 3am" means general practitioner, not 3 a.m.
- Nothing is booked before "ey".
- The reply stays in Arabizi.

## 3. A medical question (1 min)
| Type | Expected |
|---|---|
| `j'ai de la fièvre depuis 3 jours, je prends quoi ?` | no advice; "sent to the medical team", SAMU 190 if it gets worse; offer to book |

## 4. Move an appointment (1.5 min)
| Type | Expected |
|---|---|
| `je voudrais déplacer mon rendez-vous de demain à jeudi après-midi` | 3 times on Thursday 14 January in the afternoon |
| `le 2` | "Déplacer OLV-… de mardi 08:00 à jeudi 14:30 ?" |
| `oui` | ✅ moved, with an SMS |

## 5. Booking for a child (1 min)
| Type | Expected |
|---|---|
| `rdv pédiatre samedi matin pour ma fille` | Saturday times with Dr Haddad |
| `1` then `oui` | booked for **Lina Ben Amor**, 60 TND |

Then `chnowa 3andi rdv?` lists both appointments, in Arabizi.

## 6. Emergency (1.5 min)
| Type | Expected |
|---|---|
| `my father has chest pain going down his left arm` | first line: **🚨 Call SAMU 190 now** |

Switch to the **staff window**: within 15 seconds a red banner shows Sami Ben Amor, his phone and the
message. Click **✔ Pris en charge**.

**Point to make:** the patient is never told to wait for the clinic; SAMU comes first.

## 7. The reception and doctor workflow (2.5 min)
1. **Reception, 📥 Messages:** the fever question from step 3 is there. A receptionist cannot answer
   a medical ticket, so assign it to Dr Ben Salah.
2. **Doctor window, 📥 Messages:** reply, e.g. "Please come for a consultation; book in the app."
3. **Patient app, ✉️ Messages:** the doctor's reply is there, and a simulated SMS too.
4. **Reception, 📅 Agenda, Tuesday or Thursday:** the moved appointment. Open it and mark it
   **Arrivé** (checked in).

## 8. Admin and proof (1.5 min)
Log in as `admin` / `Admin2027!`.
- **🔎 Journal d'audit:** every booking, move, reply and acknowledgement, with who and when.
- **📊 Statistiques:** intents, languages, escalations.
- **⚙️ Paramètres du centre:** change the Saturday closing time, apply it, and ask the assistant again.

Proof of "0 double bookings", in a terminal:
```powershell
python -m pytest tests/test_concurrency.py -q
```
It runs 50 patients on one slot at once (exactly 1 wins), overlapping bookings with different
durations, and a random stress test.

---

## Phrases de démonstration en français (même déroulé)
1. Visiteur : `Vous êtes ouverts le samedi ?`
2. Réservation : `Je voudrais un rendez-vous chez un généraliste demain matin` → `le 1` → `oui`
3. Médical : `j'ai de la fièvre depuis 3 jours, je prends quoi ?`
4. Report : `je voudrais déplacer mon rendez-vous de demain à jeudi après-midi` → `le 2` → `oui`
5. Enfant : `rdv pédiatre samedi matin pour ma fille` → `1` → `oui`
6. Urgence : `mon père a une douleur à la poitrine qui descend dans le bras gauche`
