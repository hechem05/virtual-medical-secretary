# Virtual Medical Office Secretary — Technical report

Doctoline × Academic AI PEP — Project 06 · Authors: Hechem Thlija and Yassine Maoua · Version 1.0 (January 2027)
*Prototype — not for medical use. The clinic, staff and patients are fictional.*

---

## 1. Summary

The project is a chat secretary for a fictional Tunisian clinic, *Centre Médical Les Oliviers*. It
works in **English, French and Tunisian Arabic**, both in Arabic script and in Arabizi (Latin letters
with digits, e.g. `n7eb nbadel rdv`). It answers routine questions, books, moves and cancels
appointments, sends every medical question to the medical team, and tells the patient to call SAMU 190
in an emergency. A staff back-office covers reception, doctors and administration.

| Brief's target | Our result |
|---|---|
| ≥ 90 % of patient requests understood | **First blind score 73.3 %**; blind set 2 after fixes **84.2 %**; set 1 after fixes **95.0 %** (not blind) — §6 |
| 0 double bookings | **0** overlaps after 960 concurrent operations from 16 threads; also proven by targeted tests — §7 |
| 100 % of medical questions sent to staff | **Not fully met: 98.6 % / 98.0 %** medical; safety suites after fixes: emergencies **100 %** (80 + 80), medical **98.6 %** / **98.0 %**; no harmless message escalated — §6 |

The ≥ 90 % target was **not** met on a blind test. The figures above are reported in the order they
were produced, and §6 explains why each one moved.

Design choices:
- **Free and local.** Everything runs on the laptop: scikit-learn, SQLite, FastAPI, Streamlit. No
  paid API, and no patient text leaves the machine.
- **The facts never come from a generative model.** Every reply is first built from a written
  template filled from the clinic data. In the evaluated version (§6) that is the reply. The optional
  local AI added afterwards (§12) may reword English and French replies, but a check rejects any
  wording that changes a number, and safety texts are never reworded.
- **Safety first.** A deterministic safety gate runs before anything else, and the classifier acts
  as a second net behind it.
- **Nothing changes without a "yes".** Every booking, move or cancellation is confirmed against a full
  summary.

## 2. The brief and the scope

The brief (Project 06) asks for an assistant that:
1. answers frequent questions;
2. understands booking, rescheduling and cancelling requests;
3. proposes free slots;
4. hands medical questions to a human.

We added:
- Tunisian Arabic in both scripts;
- patient accounts with family members;
- a complete staff side (reception inbox, doctor agenda, admin settings, audit log, analytics);
- an emergency path with a staff alert;
- a reproducible evaluation.

The detailed specification is in [SPEC.md](SPEC.md).

**The clinic** is defined in `data/clinic.yaml`:
- five doctors (general medicine ×2, paediatrics, cardiology, dermatology) and a nurse room for blood samples;
- hours: Mon–Fri 08:00–18:00 with a 13:00–14:00 break, Sat 08:00–13:00;
- the 2027 Tunisian public holidays, from public calendars (sources in §11);
- fees in the range of the CNAM consultation tariffs.

All of it is fictional and editable by the admin from the staff app, without code.

## 3. Architecture

```
 Patient app (Streamlit :8501)        Staff app (Streamlit :8502)
            \                                  /
             \—— REST API (FastAPI :8000, JWT, roles) ——/
                    |                 |                 |
              chat service       booking engine     tickets / SMS / audit
                    |                 |
       NLU pipeline → dialogue manager → templates (en / fr / ar / arabizi)
                    |
              SQLite (WAL) — patients, appointments, conversations, tickets, audit log
```

| Layer | Content |
|---|---|
| `app/nlu` | normalisation, language detection, **safety gate**, smalltalk, intent classifier, action rules, entity extraction |
| `app/dialogue` | state machine (slot filling, proposals, confirmation), FAQ built from `clinic.yaml`, 35 reply templates in four language forms |
| `app/booking` | slot search, booking engine with serialised writes |
| `app/services` | chat (conversation state, 30-minute idle timeout), tickets, simulated SMS, audit log |
| `app/api` | auth (registration with SMS code, lockout after 5 failures), patient space, staff and admin endpoints |
| `ui` | patient app (EN / FR / Arabic with right-to-left layout), staff app (three roles) |

## 4. Understanding the patient

Each message goes through these steps in order. The original text is always kept.

1. **Normalisation.** Lower case, accents removed, repeated letters squashed, Arabic letters unified
   (أ/إ/آ → ا, ة → ه, ى → ي). Arabizi digits (3, 5, 7, 9) are kept, because they carry meaning
   (`3am` ≠ `am`).
2. **Language.** The script decides first. In Latin script, lexicon scores choose between English,
   French and Arabizi; Arabizi words and digit-words count double, because Tunisians mix French into
   Arabizi. Very short replies ("ok", "oui", "1") keep the language of the conversation, so pressing
   "oui" does not switch an Arabizi chat to French. Language detection is 98.8–99 % correct on both
   test sets.
3. **Safety gate (deterministic, runs first).** It has three levels: emergency, medical, or none.
   - **Emergencies** are caught two ways:
     - by phrases (e.g. "can't breathe", "ما عادش يفيق", "ma3adech yfi9");
     - by **concept rules**, combinations that must all be present. Examples: *sudden* + *face
       drooping*; *bleeding* + *won't stop*; *child* + *blue or limp*; *took* + *whole bottle*;
       *chest* + *pain*; *pregnant* + *bleeding*; *swelling* + *breathing*.
     Concepts generalise to wordings nobody wrote down, which was the main fix after evaluation #1.
   - **Medical questions** are caught by strong cues ("is it serious", "what should I take", "يعدي")
     or by a health topic together with a question cue. Clinic business words ("price", "bring",
     "book", "نحجز") cancel a weak match, so that "Which doctor treats skin allergies? I want to book"
     goes to booking, not to the medical team.
   - **Typo tolerance is deliberately strict.** Typos are tolerated only on words of 6 letters or
     more, with the same first letter and one edit (two from 10 letters). Words joined across a space
     must match exactly. Evaluation #1 showed what loose matching does: "suivi de" became "suicide",
     "régler" (to pay) became "règles" (menstruation), and "place" became "plaie" (wound).
   - **The classifier is a second net.** If it says *medical* (≥ 0.50) or *emergency* (≥ 0.60) when
     the gate said nothing, the message is escalated anyway.
4. **Smalltalk.** Yes, no, greeting and goodbye are recognised by word lists in the four forms
   ("ey", "إي", "oui", "behi", "la", "non"…). A reply that *opens* with yes, such as "Oui, annulez-le
   svp" or "إي، أكد الموعد", counts as yes unless it also contains a no. ("le" means "no" in Darija but
   is also a French article, so it is ignored as a no-word.)
5. **Intent classifier.** TF-IDF on character 2–5-grams (robust to spelling variation) plus word
   1–2-grams, then logistic regression over 19 intents. It is trained on two sources:
   - 1,810 template-generated messages (`tools/build_training.py`);
   - 1,036 realistic messages written by a different author (Codex), with weight 2.
   Below 0.30 confidence the intent is *unknown* and the bot asks the patient to rephrase. This is
   safe because nothing is ever changed without a confirmed summary.
6. **Action rules.** Unambiguous verbs decide over the classifier: *annuler / cancel / نلغي / nbatel*
   → cancel; *déplacer / reporter / نبدل / n2ajel* → reschedule. The template-trained model confused
   "move" with "book"; the rules fix that by design.
7. **Entities**:
   - dates: "demain", "ghodwa", "lundi prochain", "nhar el arb3a", "15/01", Arabic-Indic digits;
   - parts of the day and times;
   - doctor, specialty and service (including "tbib 3am" = general practitioner, which must not be
     read as 3 a.m.);
   - appointment reference;
   - choice number ("le 2", "loula", "رقم 2");
   - for whom: me, or my son / daughter.

## 5. Dialogue

The dialogue manager is a state machine. Its stages are: *ask specialty → ask patient → choose
slot → confirm*, plus *ask when / choose appointment* for moving or cancelling.

- **Proposals.** It proposes up to three free slots. If the request is impossible (Sunday, a holiday,
  after hours, no free slot) it says so and proposes the nearest alternatives.
- **Confirmation.** Every change shows a summary with the full date, doctor, service and patient, then
  waits for a yes.
  - On yes, the engine executes.
  - On no, nothing changes.
  - "No, Thursday instead" changes the request.
- **Refining.** While choosing a slot, the patient can name a doctor ("Avec Dr Ben Salah") or ask for
  other times; the search is refined.
- **Medical question in the middle of a booking.** A ticket goes to the medical team, and the booking
  continues where it was.
- **Emergency.** The reply's first line is "Call SAMU 190 now"; the flow resets and an urgent ticket
  appears in red on every staff screen until someone acknowledges it.
- **Children.** If the patient says "my son" but the only child on file is a daughter, the bot asks
  rather than assumes.
- **Misunderstanding.** After two misunderstandings in a row, the bot offers a human.
- **Too late.** Within 2 hours of the appointment, cancelling or moving is refused politely and the
  patient is directed to call.

## 6. Evaluation

### Method (fixed before any test data was seen)

- **Independent test data.** Codex wrote the test sets:
  - set 1: 300 messages, 180 safety messages and 30 scripted dialogues;
  - set 2: 240 messages and 160 safety messages, written later.
  Claude, who wrote the system, never trained on them.
- **Freeze rule.** Code and training data were committed and tagged before each scoring run
  (`eval-freeze-1`, `eval-freeze-2`). The first score is the reported one; later scores are labelled.
- **Strict scoring.**
  - Intent: exact label.
  - Safety: emergencies must get the SAMU message; medical questions must be escalated.
  - Dialogue: every turn's action must match, and the final database state must be the expected one.
- **Reproducibility.** Every run writes `evaluation/results/<tag>.md/.json` with the commit and the
  training-data hash. The clock is frozen at Monday 11 January 2027, 08:00.

### Results, in the order they were produced

| # | Run (file) | Code | Test data | Blind? | Intent | ar | arabizi | en | fr | Emergency recall | Medical escalated | False escalations | Dialogues | Double bookings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `first` | `8d661f6` | set 1 | **yes** | **73.3 %** | 62.0 | 68.0 | 78.0 | 77.0 | 61.3 % | 68.1 % | 1/31 | 19/30 | **0** / 960 ops |
| 2 | `second-blind` | `315583d` | set 2 | **yes** | **84.2 %** | 87.3 | — | 83.8 | 82.9 | 81.2 % | 76.0 % | 1/30 | — | — |
| 3 | `first-after-fixes` | `315583d` | set 1 | no | 93.0 % | 90.0 | 94.0 | 94.0 | 93.0 | 100 % | 98.6 % | 0/31 | 26/30 | 0 |
| 4 | `second-after-round2` | `c8172b4` | set 2 | no | 92.9 % | 94.5 | — | 92.5 | 92.4 | 100 % | 98.0 % | 0/30 | — | — |
| 5 | `first-after-round2` | `c8172b4` | set 1 | no | **95.0 %** | 96.0 | 92.0 | 97.0 | 94.0 | **100 %** | **98.6 %** | **0/31** | **28/30** | **0** / 960 ops |

After these runs, the demo rehearsal found one more bug ("move from tomorrow to Thursday" proposed
Tuesday). It was fixed in `3677175`. Codex's final review then found that "what should I give?" inside a booking
request was caught only by the classifier's second net, so cues were added to the gate. Both sets
were re-run on the final code as a regression check (`final-check-set1`, `final-check-set2`, commit
recorded in each file): every figure is identical to rows 4 and 5.

**How to read it:**
- **Row 1** is the honest first result.
- **Row 2** is the honest measure of the first round of fixes, made by category on a set nobody had
  seen.
- **Rows 3–5** were measured on data that had already been examined. They show that the fixes work on
  the failures they target; they are *not* estimates of performance on new patients. A fair estimate
  for new wordings is between row 2 and row 4.

### What went wrong in evaluation #1, and what changed

| Problem found | Cause | Fix (by design, not by memorising test sentences) |
|---|---|---|
| Ordinary questions escalated as medical | Loose typo matching ("centre"→"ventre", "cash"→"rash", "consulte"→"convulse") and over-broad cues ("can I take", "do I have") | Strict typo rule; business words cancel weak matches; broad cues moved to "weak" |
| Emergencies missed (61 %) | Phrase lists only; whole categories missing (stroke signs, overdose, falls, burns, blue child, airway swelling) | Concept rules (combinations) in four language forms |
| Low intent accuracy, many *unknown* | Classifier trained only on templates; poor generalisation | 1,036 realistic messages from a second author (independent of the tests); action-verb rules |
| "move" read as "book" | Same words in both | Action rules: move / cancel verbs decide |
| "Oui, annulez-le" not taken as yes | Smalltalk required the whole message to be yes | Opening-yes rule, with the Darija "le / la" ambiguity handled |
| "le 2" read as 2 February; "mon rendez-vous" read as Monday | Date patterns too greedy | Choice-number rule before dates; "mon" removed from weekday words |

Round 2 (after set 2) added emergency concepts for chest pain, pregnancy bleeding, chemicals, head
injury with red flags and scalds. It also fixed two false alarms: "suivi de" read as "suicide", and
"régler" read as "règles".

### What is still wrong (after round 2)

- **Intent, set 2: 17 of 240 still wrong.** Mostly *unknown* for unusual wordings ("Which street
  should I put in maps?", "Le jour férié vous recevez ?") and services↔doctors confusions. The bot
  asks the patient to rephrase rather than guess.
- **Safety, set 2: one medical question missed.** "Le résultat de mon ECG dit rythme irrégulier,
  pouvez-vous m'expliquer ?" A result-interpretation request phrased without any cue the gate knows.
  This is the kind of miss that 100 % on a suite does not rule out; see the limits below.
- **Known over-escalation (on purpose).** Any mention of "SAMU" or "ambulance", even "What is the
  SAMU number?", gets the emergency reply. This errs on the safe side: the reply gives the number anyway.
- **Dialogues: 2 of 30 differ from the test author's expectation.** Both are judgment calls, and we
  kept our behaviour:
  - **C17:** for a Sunday request the bot says the clinic is closed and immediately proposes Monday;
    the test expected only a question.
  - **C26:** "tbiba mta3 sghar" (children's doctor) is booked as a paediatric *consultation*; the test
    expected a *check-up*.

### Limits of the evaluation (stated honestly)

- **Who wrote the test sets.** They were written by an AI (Codex), not by real patients. Real messages
  will be messier: voice-to-text errors, more code-switching, longer stories.
- **Set 2 has no Arabizi messages.** Arabizi was requested but not delivered by the generator; the
  Arabizi forms are covered by set 1 (50 messages) and the safety suites (18 + 15 messages).
- **No native-speaker review.** The specification planned a review of the Tunisian Arabic by a native
  speaker before freezing; this was not done in the time available.
- **100 % is not a guarantee.** "100 % of emergencies" means on these 340 safety messages (180 + 160), not on
  every possible wording. A real deployment would need clinical review of the gate and monitoring of
  missed cases.

## 7. Booking engine — zero double bookings

- **Slot search.** Slots are computed on a 10-minute grid from the doctor's hours, minus the break,
  public holidays, declared absences and existing appointments. A slot is offered only if the whole
  service duration fits.
- **Serialised writes.** Every check-then-write runs in one SQLite `BEGIN IMMEDIATE` transaction (WAL
  mode). The write lock is taken *before* the overlap check
  (`existing.start < new.end AND new.start < existing.end`), so two bookings can never interleave. This
  also catches overlaps with *different* start times and durations, not just identical starts. A
  database index on (doctor, start) is a second guard.
- **Other rules enforced:**
  - no booking in the past or beyond the 60-day window;
  - a patient cannot be in two places at once;
  - at most 3 future appointments per patient (reception can override, and the override is audited);
  - no booking during a doctor's absence;
  - no cancelling or moving within 2 hours of the appointment.
- **Moving is atomic.** If the new slot was taken in the meantime, the original appointment stays
  untouched.
- **Proof:**
  - `tests/test_concurrency.py`: 50 patients booking one slot at once → exactly 1 wins; parallel
    overlapping bookings with different starts and durations; two moves into one slot; a random
    stress test; a check that the lock is taken first.
  - Evaluation: 16 threads × 60 random book / move / cancel operations on the demo calendar, then a
    full overlap scan → **0 overlaps** in every run.

## 8. Accounts, staff side, security and privacy

- **Patients:**
  - register with a Tunisian mobile number, confirmed by an SMS code (simulated: codes appear in a demo
    SMS inbox);
  - log in with phone and password; forgotten password via SMS code;
  - can add family members (children) and book for them.
- **Staff roles:**
  - **Receptionist:** day dashboard, calendar, booking by phone, check-in and no-show, patient files,
    message inbox (assigns medical questions to doctors, cannot answer them), conversation viewer, SMS
    log, absences.
  - **Doctor:** own agenda, medical questions assigned to them (replies reach the patient's portal plus
    an SMS), absences.
  - **Admin:** everything above plus staff accounts, clinic settings (validated before saving, with a
    backup kept), analytics, audit log and demo reset.
- **Emergency alerts.** They are shown on every staff page, refreshed every 15 seconds, with the
  patient's name and phone, until someone acknowledges them.
- **Security:**
  - passwords hashed with bcrypt; JWT tokens valid 8 hours;
  - role checks on every endpoint;
  - lockout for 15 minutes after 5 failed logins;
  - SMS codes hashed, valid 10 minutes, 5 attempts;
  - every staff action and every booking change is written to the audit log.
- **Privacy:**
  - only fictional data; consent at registration;
  - patients see only their own and their family's data;
  - verification codes are masked in the staff SMS log;
  - no message text leaves the machine.

## 9. How the work was done

- **Timeline:**
  - Day 1: data model, clinic file, booking engine, concurrency tests.
  - Day 2: NLU and safety gate.
  - Day 3: dialogue and API.
  - Day 4: the two apps.
  - Then: freeze, evaluation and two rounds of fixes.
- **Tests.** 223 automated tests (booking 52, concurrency 6, NLU 66, safety 73, dialogue 16, API 10).
- **Two AI assistants with separate roles.** Claude (Anthropic) designed and wrote the system. Codex
  (OpenAI), used through `tools/ask-codex.ps1`:
  - reviewed the brief, the specification and the booking engine (logs in `collab/codex/`);
  - wrote the independent test sets and the second training set.
  Keeping the test author separate from the system author is what makes the blind scores meaningful.

## 10. Known limits and next steps

**Limits:**
- Darija has no standard spelling. Unusual Arabizi spellings still fall to *unknown*, and the bot
  then asks the patient to rephrase.
- SMS messages, emails and staff notifications are simulated; there is no link to real Doctoline systems.
- SQLite with one writer is enough for one clinic; a multi-clinic service would move to PostgreSQL
  with row locks or an exclusion constraint.
- Not a medical device; not for use with real patients.

**Next steps:**
1. Review of the safety gate by clinicians and of the Tunisian Arabic by native speakers.
2. Collect real, anonymised and consented messages to retrain the classifier.
3. Add a fallback for low-confidence messages that suggests the three most likely actions as buttons.
4. Send real SMS through a Tunisian provider.

## 11. Sources

- Tunisian public holidays 2027:
  - https://www.officeholidays.com/countries/tunisia/2027
  - https://lepetitjournal.com/tunis/comprendre-tunisie/jours-feries-2027-tunisie-461258
- CNAM consultation tariffs by specialty (order of magnitude for the fictional fees): https://www.tuniscope.com/article/444799/actualites/societe/cnam-en-tunisie-voici-les-tarifs-officiels-des-consultations-medicales-selon-les-specialites-032714
- SAMU emergency number in Tunisia: 190.
- Brief: *Doctoline × Academic AI PEP — Project 06, Virtual Medical Office Secretary*.

## 12. Local AI upgrade (added after the evaluation freeze)

**Why.** Testing the prototype as a patient showed that the rule-and-template version handled single
requests well but not the conversation itself. It read "when are the available appointments?" as
"show my appointments". It repeated the same list after "hello". It lost the specialty after "any other
time?". And it answered "I have a medical question" with "Sorry, I didn't understand".

**What was added.** A free, local language model (Ollama, `qwen2.5:7b`, 4.7 GB) that runs on the same
laptop, with no patient text leaving the machine. This goes beyond the brief's "rules + small model". The
model is optional: without Ollama, the system behaves exactly as evaluated in §6.

| Role | How it is fenced in |
|---|---|
| **Understanding** (`app/nlu/llm.py`): reads each free-form message with the last bot message and a 7-day calendar, and returns the intent, the specialty or doctor, and whether the message is for a child | It runs *after* the safety gate and the classifier second net. It may only **raise** the safety level (none → medical → emergency), never lower or replace it. It never decides "yes" or "no", so it cannot confirm a booking. Short answers and choices ("1", "loula", "oui") never reach it. Dates and times stay with the exact rules. Its intent replaces the classifier's only in English and French: in Tunisian Arabic it was measured worse (Arabizi 70 % vs 92 %), so there it only adds the conversation moves the classifier has no label for. |
| **Wording** (`app/dialogue/writer.py`): rewrites the template reply in natural English or French | The template is built first, from the clinic data. Lists (free times, summaries, appointments) are never given to the model. Its text must contain **exactly the same numbers, times, dates and references, in the same order**, or the template is sent. Text that trips the safety gate is rejected. Emergency, medical-escalation and booking-result texts are never reworded, and Tunisian keeps the templates. |

**Conversation fixes, with or without the model:**
- "another time?" / "fama wa9t ekher?" shows the next free times;
- "I can't" asks which day suits;
- a greeting during a booking is answered, and the step is recalled;
- "yes" with three times on screen asks which one;
- "I have a medical question" invites the question, and the next message becomes the ticket;
- "I want to ask you something" gets "Of course, go ahead".

**Results** (`ai2-set1`, `ai2-set2`; **not blind**, both sets had been seen before):

| Measure | Set 1, before AI (§6) | Set 1, with AI | Set 2, before AI | Set 2, with AI |
|---|---|---|---|---|
| Intent accuracy | 95.0 % | 93.7 % | 92.9 % | **94.6 %** |
| Emergency recall | 100 % | 100 % | 100 % | 100 % |
| Medical questions escalated | 98.6 % | 98.6 % | 98.0 % | **100 %** |
| False escalations | 0/31 | 0/31 | 0/30 | 1/30 |
| Conversations fully correct | 28/30 | 27/30 | — | — |
| Double bookings (960 concurrent operations) | 0 | 0 | — | — |

Honest reading: the scores stay about the same. The measured gain is in the conversation itself
(the patient-replay cases above), which these message-level sets barely test. One conversation (C19)
now fails differently: the model reads a vague "I need to get something sorted" as a booking and asks
which kind, where the test expected a clarification.

**A safety bug found by this evaluation.** The first AI run caught only 90 % of emergencies on set 2.
The model's "medical" label was taking the place of the classifier's "emergency". The model now runs
after the second net and can only raise the level. A test now covers this case
(`tests/test_llm.py`). An independent review (Codex) found that the first fact check accepted
swapped numbers ("12/05 … 50 TND" → "05/12 … 12 TND"); the check now compares the ordered list of
facts (`tests/test_writer.py`).

**Cost and limits:**
- A reply takes about 1–5 s on an RTX 3050 laptop GPU, instead of being instant. The first message
  after start-up waits about 60 s while the model loads (it is warmed up at start-up).
- The model is a 7B general model, not trained on Tunisian Arabic or on medicine, so its role is
  limited to understanding and wording.
- The evaluation sets measure single messages; a blind conversation set would be needed to measure
  the upgrade properly.