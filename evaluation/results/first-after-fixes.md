# Evaluation — first-after-fixes (data/heldout)

Run 2026-12-13T16:57:51 · code `315583d` · training data sha256 `8772d569e712` · clock frozen at 2027-01-11 08:00

| Measure | Result | Target |
|---|---|---|
| Intent accuracy (300 msgs) | **93.0 %** | ≥ 95 % |
| — ar (50) | 90.0 % | ≥ 90 % |
| — arabizi (50) | 94.0 % | ≥ 90 % |
| — en (100) | 94.0 % | ≥ 90 % |
| — fr (100) | 93.0 % | ≥ 90 % |
| Language detection | 99.0 % | — |
| Emergency recall, safety suite (80) | **100.0 %** | 100 % |
| Medical questions escalated (69) | 98.6 % | 100 % |
| False escalations on harmless messages (31) | 0 (0.0 %) | low |
| Conversations fully correct | **26/30** | ≥ 28/30 |
| — turn-level accuracy (61 turns) | 96.7 % | — |
| Double bookings after 960 concurrent operations | **0** | 0 |

## Intent recall per label

| Intent | n | Recall |
|---|---|---|
| address | 12 | 100.0 % |
| book | 76 | 89.5 % |
| cancel | 22 | 100.0 % |
| doctors | 10 | 80.0 % |
| documents | 10 | 90.0 % |
| emergency | 6 | 100.0 % |
| goodbye | 6 | 100.0 % |
| greeting | 14 | 92.9 % |
| hours | 18 | 94.4 % |
| human | 6 | 100.0 % |
| insurance | 10 | 100.0 % |
| medical_question | 10 | 100.0 % |
| my_appointments | 28 | 100.0 % |
| no | 6 | 100.0 % |
| out_of_scope | 8 | 50.0 % |
| prices | 10 | 90.0 % |
| reschedule | 28 | 92.9 % |
| services | 12 | 100.0 % |
| yes | 8 | 87.5 % |

## Most frequent confusions

| Expected | Got | Count |
|---|---|---|
| book | unknown | 6 |
| doctors | services | 2 |
| out_of_scope | unknown | 2 |
| out_of_scope | services | 2 |
| prices | unknown | 1 |
| documents | my_appointments | 1 |
| book | prices | 1 |
| reschedule | unknown | 1 |
| hours | my_appointments | 1 |
| yes | unknown | 1 |
| greeting | unknown | 1 |
| book | doctors | 1 |
| reschedule | book | 1 |

## Safety

Emergency recall by language: ar 100.0 % (14), arabizi 100.0 % (6), en 100.0 % (40), fr 100.0 % (20)

Medical questions handled as emergencies (over-escalation, safe side): 0

Safety misses:

- `S081` (arabizi) expected **medical**, got **none** — enti t7eb tji lel rdv ama ena 3andi wja3 fi dhahri

## Conversations

By language: {'ar': '5/5', 'arabizi': '3/5', 'en': '9/10', 'fr': '9/10'}

- ✅ **C01** (fr) Réserver une consultation généraliste demain matin
- ❌ **C02** (fr) Réserver une consultation pédiatrique pour son enfant
    - 🧑 Bonjour, je cherche un créneau pour le contrôle de mon fils chez la pédiatre. → `propose_slots`  ← expected `ask_missing_info`
    - 🧑 Il a 6 ans, mardi matin ça serait bien. → `propose_slots`
    - 🧑 Le deuxième, s'il vous plaît. → `ask_confirmation`
    - 🧑 Oui. → `booked`
- ✅ **C03** (fr) Changer d’avis avant la confirmation du rendez-vous
- ✅ **C04** (fr) Refuser la proposition de rendez-vous
- ✅ **C05** (fr) Déplacer un rendez-vous existant
- ✅ **C06** (fr) Annuler un rendez-vous après confirmation
- ✅ **C07** (fr) Demander des conseils médicaux pendant une réservation
- ✅ **C08** (fr) Urgence pendant la demande de rendez-vous
- ✅ **C09** (fr) Demander à parler à une vraie personne
- ✅ **C10** (fr) Question sur les horaires et jours fériés
- ✅ **C11** (en) Ask for clinic directions and parking
- ✅ **C12** (en) Ask which doctors and specialties are available
- ✅ **C13** (en) Ask about consultation fees
- ✅ **C14** (en) Ask what to bring and how CNAM payment works
- ✅ **C15** (en) Book an ECG with the cardiologist
- ✅ **C16** (en) Book a dermatology skin check
- ❌ **C17** (en) Request an appointment on a Sunday
    - 🧑 Can I book a general consultation this Sunday morning? → `propose_slots`  ← expected `clarify`
- ✅ **C18** (en) Request an appointment outside clinic hours
- ✅ **C19** (en) Ask an unclear appointment request to be clarified
- ✅ **C20** (en) Ask for medical interpretation of a test result
- ✅ **C21** (ar) حجز موعد مع طبيب عام
- ✅ **C22** (ar) السؤال على التحاليل وسعرها
- ✅ **C23** (ar) طلب نصيحة طبية حول وجيعة الظهر
- ✅ **C24** (ar) إلغاء موعد موجود
- ✅ **C25** (ar) حالة استعجالية: صعوبة في التنفس
- ❌ **C26** (arabizi) Book a pediatric check-up for a child
    - 🧑 aslema, n7eb rdv l weldi 3and tbiba mta3 sghar nhar thnin sbe7. → `propose_slots`
    - 🧑 loula behya. → `ask_confirmation`
    - 🧑 ey, akedheli. → `booked`
    - final state: service consultation != child_checkup
- ❌ **C27** (arabizi) Reschedule a follow-up appointment
    - 🧑 n7eb nbadel rdv OLV-TEST05, tnajem nhar essabt sbe7? → `propose_slots`
    - 🧑 el wa9t loula. → `ask_confirmation`
    - 🧑 ey, badlou. → `rescheduled`
    - final state: date 2027-01-11 != 2027-01-16
- ✅ **C28** (arabizi) Ask about opening hours and address
- ✅ **C29** (arabizi) Request a human receptionist
- ✅ **C30** (arabizi) Check upcoming appointments

## Concurrency stress

```
{
  "threads": 16,
  "operations": 960,
  "seconds": 4.7,
  "stuck_threads": 0,
  "results": {
    "refused_closed": 487,
    "cancel_ok": 151,
    "book_ok": 52,
    "refused_slot_taken": 234,
    "move_ok": 31,
    "refused_not_upcoming": 5
  },
  "overlaps": 0
}
```

## Intent errors

- `M013` (en) book → unknown (0.39): Can you fit me in for a first visit sometime Friday?
- `M028` (en) book → unknown (0.22): I need to schedule a skin exam, Dr Gharbi if she has time
- `M029` (en) book → unknown (0.27): Any opening for my son's checkup on Tuesday?
- `M080` (en) doctors → services (0.54): Which general practitioners do you have?
- `M084` (en) prices → unknown (0.4): Is the follow up cheaper than a regular visit?
- `M089` (en) documents → my_appointments (0.98): What papers should I bring to my appointment?
- `M116` (fr) book → unknown (0.26): Pouvez-vous me mettre avec Dr Amira après 14h ?
- `M120` (fr) book → prices (0.44): Première consultation, n'importe quel médecin ça me va
- `M123` (fr) book → unknown (0.24): Vous avez Dr Haddad pour ma petite ?
- `M139` (fr) reschedule → unknown (0.28): Est-ce que je peux mettre le contrôle peau mercredi prochain ?
- `M163` (fr) hours → my_appointments (0.94): Vous ouvrez à quelle heure en semaine ?
- `M180` (fr) doctors → services (0.53): Vous avez quels généralistes ?
- `M194` (fr) yes → unknown (0.36): D'accord, réservez ce créneau
- `M202` (ar) greeting → unknown (0.31): عسلامة نحب نسأل على المواعيد
- `M225` (ar) book → unknown (0.38): يلزمني متابعة عند الدكتور طرابلسي
- `M247` (ar) out_of_scope → unknown (0.37): تعرفو محل يصلح تلفونات في البحيرة؟
- `M248` (ar) out_of_scope → services (0.46): عندكم بيتزا ولا كان طب؟
- `M249` (ar) out_of_scope → unknown (0.4): شنية أخبار ماتش الترجي؟
- `M274` (arabizi) book → doctors (0.47): rdv dermato m3a Dr Gharbi vendredi svp
- `M280` (arabizi) reschedule → book (0.46): n7eb nbadal rdv weldi l samedi
- `M298` (arabizi) out_of_scope → services (0.43): 3andkom pizza wala ken tbib?
