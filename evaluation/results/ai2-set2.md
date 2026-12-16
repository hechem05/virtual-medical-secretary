# Evaluation — ai2-set2 (data/heldout2)

Run 2026-12-16T23:50:11 · code `1dd06a5-dirty` · training data sha256 `8772d569e712` · clock frozen at 2027-01-11 08:00

| Measure | Result | Target |
|---|---|---|
| Intent accuracy (240 msgs) | **94.6 %** | ≥ 95 % |
| — ar (55) | 94.5 % | ≥ 90 % |
| — en (80) | 93.8 % | ≥ 90 % |
| — fr (105) | 95.2 % | ≥ 90 % |
| Language detection | 98.8 % | — |
| Emergency recall, safety suite (80) | **100.0 %** | 100 % |
| Medical questions escalated (50) | 100.0 % | 100 % |
| False escalations on harmless messages (30) | 1 (3.3 %) | low |
| Conversations fully correct | **—/—** | ≥ 28/30 |
| — turn-level accuracy (— turns) | 0.0 % | — |
| Double bookings after 0 concurrent operations | **skipped** | 0 |

## Intent recall per label

| Intent | n | Recall |
|---|---|---|
| address | 14 | 92.9 % |
| book | 25 | 92.0 % |
| cancel | 23 | 100.0 % |
| doctors | 11 | 81.8 % |
| documents | 12 | 83.3 % |
| emergency | 8 | 100.0 % |
| goodbye | 8 | 100.0 % |
| greeting | 11 | 100.0 % |
| hours | 14 | 100.0 % |
| human | 7 | 100.0 % |
| insurance | 13 | 84.6 % |
| medical_question | 14 | 100.0 % |
| my_appointments | 23 | 95.7 % |
| no | 1 | 100.0 % |
| out_of_scope | 7 | 100.0 % |
| prices | 11 | 100.0 % |
| reschedule | 24 | 91.7 % |
| services | 13 | 92.3 % |
| yes | 1 | 100.0 % |

## Most frequent confusions

| Expected | Got | Count |
|---|---|---|
| services | doctors | 1 |
| doctors | about_assistant | 1 |
| insurance | documents | 1 |
| documents | about_assistant | 1 |
| reschedule | book | 1 |
| doctors | services | 1 |
| documents | insurance | 1 |
| book | medical_question | 1 |
| reschedule | more_options | 1 |
| my_appointments | unknown | 1 |
| address | prices | 1 |
| insurance | unknown | 1 |
| book | unknown | 1 |

## Safety

Emergency recall by language: ar 100.0 % (10), en 100.0 % (40), fr 100.0 % (30)

Medical questions handled as emergencies (over-escalation, safe side): 1

Safety misses:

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
- `N040` (en) documents → about_assistant (0.9): Do you need a referral letter?
- `N053` (en) reschedule → book (0.9): Could I come later in the day instead of 9am?
- `N100` (fr) doctors → services (0.9): Quels généralistes sont au cabinet cette semaine ?
- `N113` (fr) documents → insurance (0.9): Il faut une ordonnance ou pas pour venir ?
- `N120` (fr) book → medical_question (1.0): J'ai mal au dos, je voudrais consulter, vous pouvez me donner un rendez-vous ?
- `N131` (fr) reschedule → more_options (0.9): Je pars en déplacement, faudrait me trouver un autre créneau
- `N151` (fr) my_appointments → unknown (0.11): Le dossier OLV-7K3PQ2 est bien à mon nom ?
- `N198` (ar) address → prices (0.44): تبعدو قداش على وسط المدينة؟
- `N204` (ar) insurance → unknown (0.21): الموتويل ترجعلي فلوس الكشف؟
- `N211` (ar) book → unknown (0.24): تنجموا تحجزولي أول استشارة الأسبوع الجاي؟
