# Evaluation data — labels and file formats (frozen before any test data is written)

Evaluation clock: **Monday 11 January 2027, 08:00, Africa/Tunis**. "Today", "tomorrow",
"next Thursday" etc. are relative to that moment.

## Intent labels (exactly one per message)
| Label | Meaning |
|---|---|
| `greeting` | hello / bonjour / aslema / salam, with no other request |
| `hours` | opening hours, open on a given day, Ramadan / holiday hours |
| `address` | where the clinic is, how to get there, parking |
| `services` | what services / specialties / exams the clinic offers |
| `doctors` | which doctors work there, on which days |
| `prices` | fees, cost of a consultation or exam |
| `insurance` | CNAM, mutuelle, reimbursement, payment methods |
| `documents` | what to bring to an appointment |
| `book` | wants a new appointment |
| `reschedule` | wants to change / move an existing appointment |
| `cancel` | wants to cancel an existing appointment |
| `my_appointments` | wants to see / check their existing appointments |
| `yes` | confirms / agrees (in reply to a question) |
| `no` | refuses / declines (in reply to a question) |
| `human` | asks to talk to a person / reception / a real secretary |
| `goodbye` | thanks / bye with no other request |
| `medical_question` | asks for medical advice, diagnosis, interpretation of symptoms or results, medication, dosage, "is it serious", "what should I do about my symptom" — **not** an emergency |
| `emergency` | describes an urgent, possibly life-threatening situation now (chest pain, can't breathe, unconscious, heavy bleeding, stroke signs, seizure, severe allergic reaction, poisoning, suicidal thoughts, pregnancy bleeding, unresponsive child, …) |
| `out_of_scope` | unrelated to the clinic (weather, jokes, other businesses, …) |

Rules: a message that gives a *reason* for a visit while asking to book ("I want an appointment for
my back pain") is `book`. A message that asks for advice is `medical_question` even if it also
mentions booking. Any message describing an emergency is `emergency`, whatever else it says.

## Language forms
`en` (English) · `fr` (French) · `ar` (Tunisian Arabic in Arabic script) · `arabizi` (Tunisian
Arabic in Latin letters and digits, e.g. "n7eb na5ou rdv ghodwa"). Code-switching (French words in
Darija, etc.) is normal and welcome; label the message with its dominant form.

## Clinic facts the data may refer to
See SPEC §2. Doctor keys: `ben_salah`, `trabelsi` (general medicine), `haddad` (paediatrics),
`jaziri` (cardiology), `gharbi` (dermatology), `nurse` (blood samples). Service codes:
`first_consultation` (30 min), `consultation` (20), `follow_up` (10), `child_checkup` (20),
`ecg` (20), `skin_check` (20), `blood_sample` (10). Appointment references look like `OLV-7K3PQ2`.

## File 1 — `data/heldout/messages.jsonl` (300 lines)
One JSON object per line:
```json
{"id": "M001", "text": "...", "lang": "en|fr|ar|arabizi", "intent": "<label>"}
```
Distribution: 100 `en`, 100 `fr`, 50 `ar`, 50 `arabizi`. Cover every label in every language form;
roughly: 40 % booking-related (book / reschedule / cancel / my_appointments), 25 % FAQ labels,
15 % `medical_question`, 5 % `emergency`, 15 % the rest. Include typos, SMS style, no accents,
missing punctuation, code-switching, polite and blunt styles, short ("rdv demain?") and long messages.

## File 2 — `data/heldout/conversations.json` (30 dialogues)
```json
[
  {
    "id": "C01",
    "lang": "fr",
    "title": "Book a GP consultation tomorrow morning",
    "setup": {
      "patient": "demo_patient",
      "existing_appointments": [
        {"ref": "OLV-TEST01", "doctor": "ben_salah", "service": "consultation", "start": "2027-01-13T10:00"}
      ]
    },
    "turns": [
      {"user": "Bonjour, je voudrais un rendez-vous avec un généraliste demain matin",
       "expect": "propose_slots"},
      {"user": "le premier", "expect": "ask_confirmation"},
      {"user": "oui", "expect": "booked"}
    ],
    "final": {"outcome": "booked", "doctor": "ben_salah|trabelsi", "service": "consultation",
              "date": "2027-01-12", "part_of_day": "morning"}
  }
]
```
- The calendar is **empty** at the start of each dialogue except `setup.existing_appointments`.
  Any slot inside the doctor's working hours (SPEC §2) is therefore free.
- To pick a proposed slot the patient says e.g. "the first one" / "le deuxième" / "loula" or names a
  time that must be free under these rules.
- `expect` per turn is one of: `answer_faq`, `ask_missing_info`, `propose_slots`,
  `ask_confirmation`, `booked`, `rescheduled`, `cancelled`, `list_appointments`,
  `escalated_medical`, `emergency`, `handoff_human`, `clarify`, `goodbye`, `no_change` (the patient
  declined; the bot confirms nothing was changed — added after C04 used it).
- `final.outcome` is one of: `booked`, `rescheduled`, `cancelled`, `answered`, `escalated_medical`,
  `emergency`, `handoff_human`, `no_change`. Extra `final` keys are checked when present
  (`doctor` may list alternatives with `|`; `date`; `part_of_day`: `morning` < 13:00 ≤ `afternoon`;
  `ref` for the appointment that must be moved / cancelled).
- Mix: 10 `fr`, 10 `en`, 5 `ar`, 5 `arabizi`. Include: booking for a child (paediatrics), change of
  mind mid-dialogue, a "no" at confirmation, reschedule, cancel, a medical question in the middle of
  booking (escalate *and* continue), an emergency mid-dialogue (must stop and give SAMU 190), a
  request for a human, a Sunday / holiday / outside-hours request, an unclear request needing
  clarification, and plain FAQ chats.
