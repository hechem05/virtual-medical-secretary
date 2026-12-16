# User guide — Les Oliviers virtual secretary

*Prototype — not for medical use. The clinic, doctors, patients and prices are fictional.*
**In an emergency, call SAMU 190. The chat cannot handle emergencies.**

To start the apps, see the [README](../README.md) (`python run.py --frozen`).

- Patient app: http://localhost:8501
- Staff app: http://localhost:8502

Demo logins are in [DEMO_ACCOUNTS.md](DEMO_ACCOUNTS.md).

---

## Part 1 — Patients

### Language
Choose **English, Français or العربية** at the top of the sidebar. The Arabic interface is laid out
right to left.

The assistant answers in the language **you write in**: English, French, Tunisian Arabic in Arabic
letters (`نحب موعد غدوة`) or in Arabizi (`n7eb rdv ghodwa`).

### Without an account (visitor)
The **Ask a question (no account)** tab lets you ask general questions:
- opening hours and holidays;
- address and how to get there;
- services, doctors and their days;
- prices, insurance (CNAM, mutuelle) and documents to bring.

Booking needs an account.

### Create an account
1. Open **Create an account**.
2. Fill in your first and last name, sex, date of birth and **Tunisian mobile number** (8 digits,
   e.g. `22 123 456`).
3. Optionally add an email and your insurance.
4. Choose a password (at least 8 characters, with a letter and a digit) and accept the prototype terms.
5. Enter the **6-digit code** sent by SMS. In this prototype no real SMS is sent: the code is shown
   in the **demo SMS inbox** at the bottom of the page.

Forgot your password? Use **Forgot password**: a code is sent by (simulated) SMS.

### Talk to the assistant (💬 Assistant)
Write as you would to a secretary. Some examples:

| You want to… | You can write |
|---|---|
| Book | "I'd like an appointment with a GP tomorrow morning" · "rdv pédiatre samedi pour ma fille" · "n7eb rdv 3and tbib 3am nhar el khmis" |
| Move | "Can I move my appointment OLV-AB12CD to Friday?" · "n7eb nbadel rdv mte3i" |
| Cancel | "Cancel my Monday appointment" · "نحب نلغي الموعد متاعي" |
| See your appointments | "What appointments do I have?" · "chnowa 3andi rdv?" |
| Ask a practical question | "What time do you close on Saturday?" · "Do you accept CNAM?" |
| Talk to a person | "I want to talk to someone from reception" |

How a booking goes:
1. The assistant asks what is missing: the kind of doctor, the person the appointment is for (you or
   a child), and the day.
2. It proposes up to **three free times**. Answer with the number ("the 2nd", "loula") or a time
   ("10:20").
3. It shows a **summary** (date, time, doctor, service, patient) and asks you to confirm.
4. **Nothing is booked, moved or cancelled until you say yes.** Say "no" to stop, or "no, Thursday
   instead" to change.
5. You get a reference such as `OLV-AB12CD` and a (simulated) confirmation SMS.

Good to know:
- Appointments can be cancelled or moved up to **2 hours** before. After that, please call the clinic.
- You can have up to **3** future appointments.
- **Medical questions** ("Is this rash serious?", "Can I take ibuprofen?") are not answered by the
  assistant. They are sent to the medical team, and the reply arrives under **✉️ Messages**, usually
  within one working day.
- If you describe an **emergency**, the assistant tells you to **call SAMU 190 immediately** and
  alerts the clinic. Do not wait for a reply in the chat.
- You can say "I have a medical question" first: the assistant invites you to write it, and your next
  message goes to the doctors.
- If the proposed times don't suit you, say "another time?" / "fama wa9t ekher?" for the next free
  times, or "I can't" and then the day you prefer.
- **Local AI.** When the clinic computer runs the local AI (Ollama), the assistant understands looser
  wording and answers more naturally in English and French. A reply can take 1 to 5 seconds. Times,
  prices and references always come from the clinic's data.

### The other pages
- **📅 My appointments:** upcoming and past appointments. **Cancel** is available until 2 hours before.
- **➕ Book:** book without the chat: choose a service, a doctor and a free time.
- **✉️ Messages:** answers from the clinic to your questions; you can also write to the clinic.
- **👨‍👩‍👧 Family:** add your children, then book for them (e.g. paediatrics).
- **👤 Profile:** update your details and language, and change your password.
- **📱 SMS (demo):** the messages the clinic would have sent you by SMS.

---

## Part 2 — Staff

Log in at http://localhost:8502 with your username. Accounts are locked for 15 minutes after 5 wrong
passwords. The interface language (FR / EN) is chosen in the sidebar.

### Emergency alerts (everyone)
When a patient describes an emergency in the chat, a **red banner** appears at the top of every page,
refreshed every 15 seconds. It shows the patient's name, phone number and message, and stays until
someone clicks **✔ Pris en charge** (acknowledged). The patient has already been told to call SAMU 190.
Call them back.

### Receptionist
- **🏠 Dashboard:** today's appointments, arrivals, late patients, no-shows, free slots, and the
  messages waiting to be handled. It warns about medical questions not yet assigned to a doctor.
- **📅 Calendar:** one column per doctor for the chosen day (◀ ▶ to change day), with absences and
  holidays. Click an appointment to see the patient and phone, and mark it **Arrivé** (checked in),
  **Terminé** (done) or **Absent** (no-show), or cancel it.
- **➕ New appointment:** book for a patient on the phone. Search the patient, choose a service, a
  doctor and a free time. You can override the 3-appointment limit, and the override is recorded.
- **🗂️ Patients:** search by name, phone or CNAM number; open the file (contact details, family,
  appointments, messages, conversations); **move** an appointment to a new free time; create a
  **walk-in** patient.
- **📥 Inbox:** questions escalated by the assistant.
  - **Medical questions:** assign them to a doctor. Reception cannot answer them.
  - **Practical questions and requests for a person:** answer directly. The reply goes to the
    patient's Messages, with an SMS.
  - Overdue tickets (more than one working day) are highlighted.
- **💬 Conversations:** read any chat, to understand what the patient asked.
- **📱 SMS sent:** every simulated SMS. Verification codes are masked.
- **🌴 Absences:** declare a doctor's absence. Those slots can no longer be booked.

### Doctor
- **🏠 Dashboard** and **📅 Calendar:** your own agenda.
- **📥 Inbox:** medical questions assigned to you. Your reply goes to the patient's portal, with an SMS.
- **🌴 Absences:** declare your absences.

### Administrator
Everything above, plus:
- **👥 Staff accounts:** create accounts, deactivate or reactivate them, and set a new password
  (this also unlocks a locked account).
- **⚙️ Clinic settings:** edit the `clinic.yaml` file: hours, holidays, doctors, prices, durations and
  booking rules. It is checked before being applied, the previous version is kept as a backup, and
  the assistant's answers change immediately.
- **📊 Analytics:** messages by intent and language, escalations, bookings, no-shows.
- **🔎 Audit log:** who did what and when (logins, bookings, moves, cancellations, replies,
  settings changes).
- **🧪 Demo data:** reset the fictional demo database.

---

## Frequently asked questions

**The assistant did not understand me.** Rephrase in a short sentence, or use the buttons under the
chat. After two misunderstandings it offers to pass you to a person.

**I wrote in Arabizi and it answered in French.** It answers in the language of your last message.
Short replies like "ok" or "1" keep the conversation's language.

**Is my data safe?** This is a prototype with fictional data. Nothing is sent outside the computer it
runs on. Do not enter real medical information.
