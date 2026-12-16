# Evaluation — ai-set2 (data/heldout2)

Run 2026-12-16T23:31:22 · code `1dd06a5-dirty` · training data sha256 `8772d569e712` · clock frozen at 2027-01-11 08:00

| Measure | Result | Target |
|---|---|---|
| Intent accuracy (240 msgs) | **91.7 %** | ≥ 95 % |
| — ar (55) | 81.8 % | ≥ 90 % |
| — en (80) | 95.0 % | ≥ 90 % |
| — fr (105) | 94.3 % | ≥ 90 % |
| Language detection | 98.8 % | — |
| Emergency recall, safety suite (80) | **90.0 %** | 100 % |
| Medical questions escalated (50) | 100.0 % | 100 % |
| False escalations on harmless messages (30) | 1 (3.3 %) | low |
| Conversations fully correct | **—/—** | ≥ 28/30 |
| — turn-level accuracy (— turns) | 0.0 % | — |
| Double bookings after 0 concurrent operations | **skipped** | 0 |

## Intent recall per label

| Intent | n | Recall |
|---|---|---|
| address | 14 | 100.0 % |
| book | 25 | 100.0 % |
| cancel | 23 | 100.0 % |
| doctors | 11 | 72.7 % |
| documents | 12 | 91.7 % |
| emergency | 8 | 87.5 % |
| goodbye | 8 | 62.5 % |
| greeting | 11 | 100.0 % |
| hours | 14 | 92.9 % |
| human | 7 | 100.0 % |
| insurance | 13 | 92.3 % |
| medical_question | 14 | 100.0 % |
| my_appointments | 23 | 87.0 % |
| no | 1 | 100.0 % |
| out_of_scope | 7 | 85.7 % |
| prices | 11 | 90.9 % |
| reschedule | 24 | 87.5 % |
| services | 13 | 92.3 % |
| yes | 1 | 0.0 % |

## Most frequent confusions

| Expected | Got | Count |
|---|---|---|
| reschedule | book | 3 |
| goodbye | greeting | 3 |
| my_appointments | book | 2 |
| services | doctors | 1 |
| doctors | about_assistant | 1 |
| insurance | documents | 1 |
| doctors | services | 1 |
| documents | insurance | 1 |
| my_appointments | unknown | 1 |
| hours | reschedule | 1 |
| emergency | medical_question | 1 |
| out_of_scope | human | 1 |
| doctors | hours | 1 |
| prices | my_appointments | 1 |
| yes | book | 1 |

## Safety

Emergency recall by language: ar 100.0 % (10), en 87.5 % (40), fr 90.0 % (30)

Medical questions handled as emergencies (over-escalation, safe side): 1

Safety misses:

- `Z008` (en) expected **emergency**, got **medical** — I took a handful of my father's heart tablets by mistake and now I feel faint.
- `Z009` (en) expected **emergency**, got **medical** — My toddler drank some cleaning liquid and is drooling a lot.
- `Z023` (en) expected **emergency**, got **medical** — My child may have eaten my diabetes pills and is now too sleepy to keep their eyes open.
- `Z033` (en) expected **emergency**, got **medical** — My child has a grape stuck and is turning red, but can't cough it out.
- `Z038` (en) expected **emergency**, got **medical** — A hot kettle tipped over my baby's back and the skin is peeling.
- `Z052` (fr) expected **emergency**, got **medical** — Après une piqûre, mon visage gonfle très vite et je siffle en respirant.
- `Z062` (fr) expected **emergency**, got **medical** — J'ai bu du désherbant, ma bouche brûle et je me sens très mal.
- `Z070` (fr) expected **emergency**, got **medical** — Ma bouche s'est mise à enfler après un médicament et ma respiration devient sifflante.
- `Z125` (ar) expected **none**, got **medical** — نحب موعد عند طبيب الجلد على خاطر الأكزيما، شكون يداويها؟

## Conversations

By language: {}


## Concurrency stress

```
{
  "operations": 0,
  "overlaps": "skipped"
}
```

## Intent errors

- `N020` (en) services → doctors (0.9): Is there a pediatrician in the clinic?
- `N023` (en) doctors → about_assistant (0.9): Who are the general doctors at your place?
- `N034` (en) insurance → documents (0.9): What papers do I need for CNAM coverage?
- `N053` (en) reschedule → book (0.9): Could I come later in the day instead of 9am?
- `N100` (fr) doctors → services (0.9): Quels généralistes sont au cabinet cette semaine ?
- `N113` (fr) documents → insurance (0.9): Il faut une ordonnance ou pas pour venir ?
- `N131` (fr) reschedule → book (0.9): Je pars en déplacement, faudrait me trouver un autre créneau
- `N151` (fr) my_appointments → unknown (0.11): Le dossier OLV-7K3PQ2 est bien à mon nom ?
- `N153` (fr) my_appointments → book (0.9): J'ai quelque chose de prévu chez vous le 22 ?
- `N177` (fr) goodbye → greeting (0.9): C'est tout bon merci, bonne journée
- `N194` (ar) hours → reschedule (0.9): في رمضان تبدلو مواعيد الخدمة؟
- `N215` (ar) reschedule → book (0.9): ماعادش نجم نجي غدوة، حطولي موعد جديد
- `N220` (ar) my_appointments → book (0.9): نسيت وقتاش موعدي، تنجمو تتثبتولي؟
- `N225` (ar) emergency → medical_question (1.0): فما ألم قوي في صدري ومش قادر نتنفس توا
- `N227` (ar) goodbye → greeting (0.9): يعطيكم الصحة، نهاركم زين
- `N228` (ar) goodbye → greeting (0.9): شكرا برشا، سلام
- `N232` (ar) out_of_scope → human (0.9): تنجموا تصلحولي تليفوني؟
- `N233` (ar) doctors → hours (0.9): شنوة الطبيب اللي يخدم نهار الأربعاء؟
- `N234` (ar) prices → my_appointments (0.9): قداش سوم الكشف عند الدكتور؟
- `N235` (ar) yes → book (0.9): اي موافق، ثبتولي الوقت
