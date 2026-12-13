# Build plan — 5 working days (deadline in 2 weeks, buffer kept)

Each phase ends with tests passing and a commit. **Codex** works on the test data in parallel
(it never sees the training data, so the scores are honest) and reviews each phase.

| Day | Claude builds | Codex in parallel | You |
|---|---|---|---|
| **1 — Foundations** | Repo skeleton, `clinic.yaml`, database models, seed data (clinic, 5 doctors, ~40 fictional patients, 2 weeks of appointments), **booking engine** + unit tests + 50-thread concurrency test | Writes the **300 held-out test messages** and the **30 test conversations** | Review clinic details |
| **2 — Understanding** | Normaliser (incl. Arabizi), language detection, **safety layer** (emergency + medical), training set (≥ 1 500 msgs), classifier, date/time & entity extraction (EN/FR/Darija) | Writes the **safety suite**; reviews the safety layer | **Review Darija / Arabizi** wording (the critical step for quality) |
| **3 — Conversation + API** | Dialogue manager (slot filling, confirmation, change of mind, handoff), reply templates ×4, FastAPI (auth, chat, booking, staff, admin), audit log, simulated SMS | Reviews API security and dialogue edge cases | — |
| **4 — Interfaces** | Patient app (sign-up + SMS code, chat, appointments, messages, family) · Staff app (reception dashboard, calendar, escalation inbox, patient directory, doctor view, admin, analytics, audit) | UI review against the spec | Click through and give feedback |
| **5 — Evaluation + docs** | Run the evaluation, fix failures, metrics report; README, technical report and user guide (EN + FR), demo script, Dockerfile; push to private GitHub | Final full review | Rehearse the demo |

**Order of priority** (if time gets short, everything above the line is still complete and demoable):
1. Booking engine with overlap-proof transactions · 2. Safety gate · 3. Chat flow book / move / cancel /
FAQ in 4 language forms · 4. Patient + staff login, reception inbox and calendar · 5. Evaluation +
docs — *line* — 6. Doctor and admin screens, analytics, family members, simulated SMS polish.

Day 1 starts with the minimal booking transaction and its overlap tests **before** the full clinic
and portal model is built on top of it.

**Quality gates before calling it done**
- `pytest` all green; 0 overlaps in every booking test (non-negotiable).
- Evaluation run under the freeze rule (SPEC §6); targets met, or each miss reported honestly in the
  known limits — never hidden by re-tuning on the test set.
- Every screen shows the prototype notice; no paid service; no real data.
- A fresh clone installs and runs from the README alone (tested).
