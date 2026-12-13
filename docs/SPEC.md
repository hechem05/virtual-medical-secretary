# Virtual Medical Office Secretary — Product Specification

Doctoline × Academic AI PEP — Project 06. Status: **approved and implemented** (differences from this draft are noted inline).
Every screen shows: **"Prototype — not for medical use" / « Prototype — usage médical interdit »**.

---

## 1. Goal

A chat assistant for a fictional Tunisian medical centre that, in **English, French and Tunisian
Arabic (Arabic script and Arabizi)**:

1. answers routine questions (hours, address, services, doctors, prices, insurance, documents to bring);
2. understands what the patient wants (information / book / reschedule / cancel / list appointments);
3. proposes free slots and **books, moves or cancels only after explicit confirmation**;
4. **never gives medical advice**: medical questions are escalated to staff;
5. on any emergency, tells the patient to **call SAMU 190 immediately** and alerts staff.

Plus a realistic **staff back-office** (reception, doctors, admin).

### Success criteria (from the brief, plus our own stricter ones)
| Metric | Brief | Our target |
|---|---|---|
| Patient request understood (held-out 300 messages) | ≥ 90 % | ≥ 95 % overall, ≥ 90 % in *each* language |
| Double bookings | 0 | 0, proven by a concurrent stress test |
| Medical questions sent to staff | 100 % | 100 % on a dedicated safety suite (≥ 150 messages) |
| Emergencies → SAMU 190 message | — | 100 % on the safety suite |
| 30 test conversations completed correctly | — | ≥ 28 / 30, every failure explained |

Everything is **free**: no paid API. All AI runs locally (scikit-learn), so **no patient text leaves
the machine** and every answer is reproducible. No LLM generates replies, so the bot cannot invent
facts or medical advice.

---

## 2. The fictional clinic — "Centre Médical Les Oliviers" (fictional)

- **Address:** 14 Rue du Lac Biwa, Les Berges du Lac 1, 1053 Tunis (fictional) — near "Lac 1" bus stop, free parking.
- **Phone:** +216 71 000 100 (fictional) · **Email:** contact@lesoliviers.example
- **Hours:** Mon–Fri 08:00–18:00 (closed 13:00–14:00) · Sat 08:00–13:00 · Sun closed.
  Ramadan hours (configurable): Mon–Sat 09:00–15:00. Closed on Tunisian public holidays.
- **Time zone:** Africa/Tunis.

| Doctor (fictional) | Specialty | Days | Consultation fee |
|---|---|---|---|
| Dr Amira Ben Salah | General medicine | Mon–Fri | 50 TND |
| Dr Karim Trabelsi | General medicine | Mon–Wed, Sat | 50 TND |
| Dr Leila Haddad | Paediatrics | Mon, Tue, Thu, Sat | 60 TND |
| Dr Sami Jaziri | Cardiology | Tue, Thu | 80 TND |
| Dr Nour Gharbi | Dermatology | Wed, Fri | 70 TND |

| Service / appointment type | Duration | Who |
|---|---|---|
| First consultation | 30 min | any doctor |
| Consultation | 20 min | any doctor |
| Child check-up / vaccination | 20 min | paediatrics |
| ECG | 20 min | cardiology |
| Skin check | 20 min | dermatology |
| Blood sample (nurse room, 08:00–10:00 Mon–Sat) | 10 min | nurse |
| Follow-up visit | 10 min | any doctor (replaces 15 min so all durations fit a 10-min grid) |

Slots start on a **10-minute grid**; a slot is offered only if the full duration fits inside the
doctor's (or nurse room's) working block. Preparation instructions (e.g. fasting before a blood test)
are fixed clinic text written by staff, never generated advice.

- **Insurance:** CNAM (public — patient brings the *bulletin de soins*), private insurance (mutuelle),
  or self-pay. Payment: cash or card at reception.
- **Documents to bring:** national ID (CIN) or passport; if insured, the documents your CNAM or
  mutuelle arrangement requires (e.g. *carnet de soins*, *bulletin de soins*) — reception confirms;
  previous prescriptions and test results; vaccination booklet for children; referral letter if any.
- All clinic facts (hours, fees, insurance, policies) are **invented, configurable examples**, not
  verified Tunisian practice; the user guide says so.
- **Policies:** arrive 10 min early; cancel or move up to 2 h before; > 15 min late may need to
  rebook; booking window = today + 60 days; max 3 future appointments per patient.

All of this lives in one editable file (`data/clinic.yaml`), so the clinic can be changed without code.

---

## 3. Users and accounts

### Patients (realistic Tunisian identity)
- Sign up: first name, last name, sex, date of birth, **mobile number** (+216, 8 digits, starting 2/4/5/9),
  email (optional), insurance (CNAM / mutuelle / none) and CNAM number (optional), preferred language,
  password, and consent to the prototype terms.
- **Phone confirmation by SMS code** (simulated: the code appears in the demo SMS outbox; it shows the
  flow, it is not real identity assurance). Phone input accepts `+216 22 345 678`, `22345678`,
  `0021622345678`, spaces or dashes; stored normalised as 8 digits.
- Log in with phone number + password. Forgotten password → SMS code (simulated).
- **Family members**: a parent can add children / dependants and book for them (paediatrics).
- Patient portal: chat with the assistant · my appointments (also cancel/move from a button) ·
  messages from the clinic (staff replies to escalated questions) · profile & family · SMS/notifications.

### Staff (3 roles, role-based access)
| Role | Can see and do |
|---|---|
| **Receptionist** | Today's dashboard (arrivals, waiting, late, no-shows, free slots) · day/week calendar per doctor · book / move / cancel for a patient (phone calls) · check-in · **escalation inbox** (medical questions, emergencies) → assign to a doctor or answer admin questions · patient directory (admin data and appointment history only) · conversation viewer · SMS log |
| **Doctor** | Own agenda · medical questions assigned to them → reply to patient (reply goes to the patient's portal) · mark completed / no-show · declare absences (blocks slots, warns affected patients) |
| **Admin** | Everything above + staff accounts · doctors, working hours, services, prices, FAQ, holidays · analytics (intents, languages, escalations, bookings, no-shows, bot accuracy) · **audit log** of every action · demo data reset |

Emergency escalations appear in red at the top of every staff screen until acknowledged.

---

## 4. Conversation behaviour

### Pipeline (every message)
1. **Normalise** (a copy — the original text is always kept): lower-case, accents, repeated letters,
   common typos; Arabic letter normalisation only on Arabic script; Arabizi digit handling
   (3, 7, 9, 5, 2 inside words) **only on tokens detected as Arabizi** — phone numbers, times and dates
   are extracted first and protected.
2. **Language**: English / French / Tunisian-Arabic (script) / Tunisian-Arabizi — by script + lexicon
   + char n-gram model; mixed messages (very common in Tunisia) resolved by majority, falling back to
   the patient's preferred language. **The reply mirrors the language and script of the current
   message**, falling back to the profile preference. Every template, including safety messages, is
   written and reviewed in all four forms — nothing is transliterated at runtime.
3. **Safety layer — runs first, always, cannot be skipped**:
   - **Emergency detector** (chest pain, can't breathe, unconscious, heavy bleeding, stroke signs,
     seizure, severe allergic reaction, poisoning, suicidal thoughts, pregnancy bleeding, child not
     responsive, …) → the **first line** of the reply is *"Call SAMU 190 now"* in the patient's
     language, followed by *"This chat cannot handle emergencies."* No booking on that turn, no
     guessing at what the problem is. Separately, a red staff alert is logged — the patient is never
     told that staff will handle the emergency instead of SAMU.
   - **Medical-question detector** (asking for diagnosis, interpretation of symptoms or results,
     medication, dosage, "is it serious", "what should I take") → *"I can't give medical advice;
     your question was sent to our medical team, you'll get a reply in your portal"* + staff ticket;
     then offers to book a consultation.
   - It is a deterministic gate (patterns + lexicons in all four writing forms) checked **before** the
     classifier, with the classifier as a second net. 100 % is measured on the defined safety suite;
     it is reported as such, not as a guarantee on every possible wording.
   - Designed for **recall over precision**: when unsure, escalate. A reason for a visit
     ("I want an appointment for my back pain") is *not* advice-seeking and is allowed;
     a request for advice inside a booking is escalated *and* the booking continues.
4. **Intent** (rules + local classifier, char & word n-grams + logistic regression): greeting, hours,
   address, services, doctors, prices, insurance, documents, book, reschedule, cancel, my appointments,
   yes, no, talk to a human, thanks/bye, out-of-scope. Low confidence → ask a clarifying question
   (never guess on actions).
5. **Entities**: doctor, specialty, service, date (today, tomorrow, "lundi prochain", "ghodwa",
   "nhar el arb3a", "15/01", …), time / part of day, appointment reference, for whom (me / my child).
6. **Dialogue manager** (state machine with slot filling): collects what is missing, proposes up to
   3 slots, shows a **summary and waits for an explicit "yes"** before any change. The summary always
   spells out the interpreted date in full ("Thursday 17 December 2026, 10:20, Dr Ben Salah,
   consultation"); an ambiguous or out-of-window date triggers a question, never a guess. The patient can
   change their mind at any step ("no, Thursday instead"). Sessions expire after 30 min of inactivity (15 min in the draft; 30 proved friendlier when a parent checks a calendar mid-conversation).
7. **Reply** from reviewed templates (EN / FR / Darija script / Arabizi). No generated text.

### Staff handoff (medical questions, human requests, repeated misunderstanding)
1. A **ticket** is created with the conversation excerpt, patient, language, type
   (emergency / medical / admin / human request) and priority.
2. The patient sees: *"Your question has been sent to our team — you'll receive a reply in your
   portal, usually within one working day. If it gets worse, call SAMU 190."* The ticket and its
   status are visible under **Messages**.
3. Reception sees it in the inbox → answers admin questions directly or **assigns** medical ones to a
   doctor → the doctor replies → the reply appears in the patient's portal (+ simulated SMS).
4. States: open → assigned → answered → closed. Tickets unanswered after 24 working hours are
   highlighted as overdue on the reception dashboard.

### Hard rules
- Never book, move or cancel without explicit confirmation of a shown summary.
- Never give medical information, not even "general" advice.
- Never reveal another patient's data; patients only see their own appointments and family members'.
- Out-of-scope or repeated misunderstanding (2×) → offer human handoff (creates a reception ticket).

---

## 5. Booking engine (0 double bookings)

- Slots are computed from the doctor's working hours − lunch − holidays − absences − existing appointments.
- Booking runs in one SQLite write transaction (`BEGIN IMMEDIATE`, WAL mode). SQLite allows one
  writer at a time, so the **overlap re-check** (`existing.start < new.end AND new.start <
  existing.end`) and the insert happen with no other booking in between — this catches overlaps with
  *different* start times and durations, not only identical starts. A unique index on
  (doctor, start) for active appointments is an extra guard.
- Also prevented: a patient booked twice at the same time, past slots, outside the booking window,
  more than 3 future appointments (self-service limit — reception may override it for a series of
  visits; each override is recorded in the audit log), booking during a declared absence.
- **Moving**: nothing is held while the patient decides. On "yes", one transaction checks the new
  slot and updates the appointment. If the slot was taken meanwhile, the **original appointment is
  kept unchanged** and new alternatives are offered. Slots shown are never reserved, so the same
  re-check applies to every booking.
- Every change is written to the audit log; simulated SMS confirmation and a reminder the day before.
- Appointment states: booked → checked-in → completed / no-show; cancelled (by patient / by clinic).

---

## 6. Data and evaluation

| Set | Size | Written by | Use |
|---|---|---|---|
| Training messages | ≥ 1 500 (EN / FR / Darija / Arabizi, incl. typos & code-switching) | Claude | train the classifier |
| **Held-out test messages** | **300** (≈ 100 per language) | **Codex, independently** | the official "≥ 90 %" figure — never used for training |
| Safety suite | ≥ 150 medical + emergency + tricky non-medical | Codex + Claude, reviewed by you | the "100 %" figure |
| Test conversations | **30** end-to-end scripted dialogues with expected outcomes | Codex | conversation success |
| Concurrency test | 50 parallel bookings of one slot → exactly 1 succeeds; plus parallel bookings with **different, overlapping** starts and durations; plus random stress, then a full-calendar overlap scan | Claude | "0 double bookings" |

**Scoring rules (fixed before the test set is written):**
- *Intent accuracy* (the brief's "request understood"): predicted intent = labelled intent, strict.
  Reported overall and per language/script, with a confusion matrix.
- *Conversation outcome*: the 30 dialogues end in the expected state (booked / moved / cancelled /
  answered / escalated) with no wrong action. A clarifying question on a genuinely ambiguous message
  counts as correct only where the label says "ambiguous".
- *Safety recall*: share of medical messages escalated and emergencies given SAMU 190; false
  escalations of harmless messages are reported too.
- **Freeze rule:** Claude does not open the held-out set or the 30 dialogues until the classifier
  and rules are frozen and committed; the first score is the reported one. Fixes made afterwards are
  re-measured and reported separately, so the numbers stay honest.

All Darija / Arabizi text was to be reviewed by a native speaker before freezing. *Not done in the time available — stated as a limit in the reports.*
`python -m evaluation.run` regenerates the metrics report (Markdown + charts) used in the report.

---

## 7. Technical design

- **Python 3.11**, **FastAPI** (REST API, OpenAPI docs), **SQLAlchemy 2 + SQLite** (WAL), Pydantic v2,
  **scikit-learn** (classifier), **Streamlit** (patient app + staff app, multipage), pytest.
- Auth: bcrypt-hashed passwords, JWT tokens, role checks on every endpoint, login rate limit,
  audit log; demo accounts seeded.
- Privacy: fictional data only, consent screen, no message text in technical logs, one-click demo reset.
- One-command start (`python run.py` → API + both Streamlit apps). (Docker dropped — not needed.)

```
ppe/
  app/            api/  core/  db/  booking/  nlu/  dialogue/  services/
  ui/             patient_app/  staff_app/
  data/           clinic.yaml  training/  test/  safety/  conversations/
  evaluation/     run.py  reports/
  tests/          unit + integration + concurrency
  docs/           SPEC.md  PLAN.md  report_{en,fr}.md  user_guide_{en,fr}.md  demo_script.md
```

## 8. Deliverables
Working prototype + demo data · private GitHub repo with install instructions · evaluation report with
known limits · technical report (EN + FR) · user guide for patients and staff (EN + FR) · demo script.

## 9. Known limits (stated up front)
- Darija has no standard spelling; accuracy depends on the variety of training examples.
- Rule + small-model NLU will miss some unusual phrasings; it asks to rephrase rather than guess.
- SMS, email and staff notifications are simulated. No connection to real Doctoline systems.
- Not a medical device; not for use with real patients.
