# Brief (transcribed from the Doctoline PDFs)

## Program (page 1)
Doctoline is a medical assistant platform. Academic AI PEP program: 6 projects, 9 students, 6 weeks, October 2026.

Rules for all projects:
- Fictional data only: no real patient data, ever.
- No medical decisions: the tools help and explain; a human always checks the result.
- Prototype only: no connection to real Doctoline systems or real patients.
- Clear notice on every screen: "Prototype — not for medical use".

Common deliverables:
- Working prototype with examples; source code (GitHub) with installation instructions.
- Short evaluation of the results, with known limits.
- Short technical report, user guide, final demonstration.

## Project 06 — Virtual Medical Office Secretary (2 students, 6 weeks) (page 7)
What: a chat assistant that answers common office questions and manages appointments in a fictional
calendar. Any medical question is passed to the staff.
Users: patients (simulated) and office staff.

Must:
- Answer common questions (hours, address, services, documents to bring).
- Understand what the patient wants: information, book, change or cancel an appointment.
- Propose free time slots and book only after the patient confirms.
- Never give medical advice: send medical questions to the staff.
- For an emergency, tell the patient to call emergency services (SAMU 190).

Stack: Python, FastAPI, SQLite (fictional calendar), simple intent detection (rules + small model),
Streamlit chat interface.

Data: fictional clinic (hours, services, doctors, FAQ), fictional appointments,
~300 example patient messages, 30 test conversations.

Success criteria:
- Patient request understood: >= 90 %
- Booking errors (double booking): 0
- Medical questions sent to staff: 100 %

Plan: W1 describe clinic + conversations; W2 example messages + calendar; W3 intent detection + booking
logic; W4 chat interface + staff view; W5 test 30 conversations + safety cases; W6 report, guide, demo.
Split: Student A — message understanding, FAQ, transfer to staff. Student B — calendar, booking, interface.
