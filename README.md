# Virtual Medical Office Secretary — prototype

Doctoline × Academic AI PEP — **Project 06**. A chat secretary for a **fictional** Tunisian medical
centre, *Centre Médical Les Oliviers*, plus a staff back-office.

**Authors:** Hechem Thlija ([@hechem05](https://github.com/hechem05)) and Yassine Maoua ([@yyass05](https://github.com/yyass05))

> **Prototype — not for medical use.** The clinic, doctors, patients and prices are invented.
> In a real emergency call **SAMU 190**.

The assistant works in **English, French and Tunisian Arabic** (Arabic script and Arabizi, e.g. `n7eb rdv ghodwa`):

- it answers clinic questions: hours, address, services, doctors, prices, insurance and documents;
- it books, moves and cancels appointments, but only after the patient confirms a full summary;
- it never gives medical advice: medical questions go to the medical team as a ticket;
- in an emergency it tells the patient to call SAMU 190 and raises a red alert on every staff screen.

Everything runs locally and free: no paid API, and no patient text leaves the machine.

**Local AI (optional, on by default).** If [Ollama](https://ollama.com) is running with the free
`qwen2.5:7b` model, the assistant uses it to understand free-form messages and to word its English and
French replies naturally. Facts (times, prices, references) still come from the clinic data, and a check
rejects any AI wording that changes a number. Emergency and medical-safety texts keep their fixed,
reviewed wording, and the AI can only add an escalation, never remove one. Without Ollama the
assistant runs exactly as before (rules + classifier + templates). Details: report §12.

📄 Documentation:
- Project report, short version to print: [PDF](docs/Project_Report.pdf) · [Word](docs/Project_Report.docx)
- Technical report: [EN](docs/report_en.md) · [FR](docs/report_fr.md)
- User guide: [EN](docs/user_guide_en.md) · [FR](docs/user_guide_fr.md)
- [Demo script](docs/demo_script.md) · [Demo accounts](docs/DEMO_ACCOUNTS.md) · [Specification](docs/SPEC.md)

---

## Install (Windows, macOS, Linux)

You need **Python 3.11** and nothing else.

```powershell
git clone https://github.com/hechem05/virtual-medical-secretary.git
cd virtual-medical-secretary
py -3.11 -m venv .venv                 # macOS/Linux: python3.11 -m venv .venv
.\.venv\Scripts\activate               # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Optional local AI (about 4.7 GB to download once; a GPU helps but is not required):

```powershell
# install Ollama from https://ollama.com/download, then:
ollama pull qwen2.5:7b
```

`run.py` uses it automatically when Ollama is running. To turn it off: set `SECRETARY_LLM=off`.
The staff dashboard shows whether the local AI is active.

## Run

```powershell
python run.py --frozen
```

This starts three programs:

| What | Address |
|---|---|
| Patient app (EN / FR / العربية) | http://localhost:8501 |
| Staff app (reception, doctors, admin) | http://localhost:8502 |
| REST API + interactive docs | http://localhost:8000/docs |

The first start builds the demo database (8 staff, about 350 fictional patients, about 1,000
appointments) and trains the intent classifier. Each takes a few seconds.

Options for `run.py`:
- **`--frozen`** freezes the clinic clock at **Monday 11 January 2027, 08:00**, so the demo and the
  demo script behave the same every time (recommended for a demo).
- **`--demo`** rebuilds the demo database from scratch.
- **`--no-browser`** does not open browser tabs.

Stop with `Ctrl+C`.

**Demo logins** (full list in [docs/DEMO_ACCOUNTS.md](docs/DEMO_ACCOUNTS.md)):
- Patient: phone `22 123 456`, password `Patient2027!` (Sami Ben Amor, with his daughter Lina).
- Staff: `accueil` / `Accueil2027!` (reception), `dr.bensalah` / `Docteur2027!` (doctor),
  `admin` / `Admin2027!` (admin).

## Tests and evaluation

```powershell
python -m pytest -q                                   # 223 tests
python -m evaluation.run --tag mytest --data heldout  # held-out set 1 + 30 dialogues + concurrency
python -m evaluation.run --tag mytest2 --data heldout2 --skip-concurrency
```

Reports are written to `evaluation/results/<tag>.md` and `.json`.

| | First score, blind (set 1) | Blind set 2 | After fixes (set 1, not blind) |
|---|---|---|---|
| Request understood (intent) | 73.3 % | 84.2 % | **95.0 %** |
| Emergencies → SAMU 190 | 61.3 % | 81.2 % | **100 %** |
| Medical questions escalated | 68.1 % | 76.0 % | **98.6 %** |
| Conversations completed | 19/30 | — | **28/30** |
| Double bookings (960 concurrent operations) | **0** | — | **0** |

The first column is the honest first score. Fixes were then made by category, not by memorising
test sentences, and a second blind set written by a different author (Codex) measured them: 84.2 %.
After set 2 was examined it was no longer blind, so the last column shows the effect of all fixes
but is not a blind score. All results are explained in the [report](docs/report_en.md#6-evaluation).

## Project layout

```
app/
  api/        FastAPI: auth, patient space, staff and admin endpoints
  booking/    slot search + booking engine (one write transaction, overlap re-check)
  core/       clinic.yaml loader, clock, config, security
  db/         SQLAlchemy models, seed, demo data
  dialogue/   dialogue manager (state machine), reply templates in 4 language forms, FAQ
  nlu/        normalisation, language, safety gate, smalltalk, rules, classifier, entities
  services/   chat, tickets, SMS (simulated), audit log
ui/           Streamlit patient app and staff app
data/         clinic.yaml (the fictional clinic), training data, held-out test sets
evaluation/   run.py + results of every scoring run
tests/        unit, dialogue, API and concurrency tests
docs/         specification, reports, user guides, demo script
tools/        training-data builder, Codex helper
```

## Résumé en français

Prototype de **secrétaire médicale virtuelle** pour un centre médical **fictif** à Tunis. L'assistant
répond aux questions pratiques, prend, déplace et annule les rendez-vous après confirmation, ne donne
jamais d'avis médical (la question part à l'équipe médicale) et, en cas d'urgence, demande d'appeler le
**SAMU 190**. Il comprend le français, l'anglais et l'arabe tunisien (écriture arabe et arabizi).
Option : avec Ollama et le modèle gratuit `qwen2.5:7b` (`ollama pull qwen2.5:7b`), une IA locale
comprend les messages libres et formule les réponses en français et en anglais ; les faits viennent
toujours des données du centre.
Installation et lancement : voir ci-dessus (`python run.py --frozen`). Documentation en français :
[rapport technique](docs/report_fr.md) et [guide d'utilisation](docs/user_guide_fr.md).
