# Evaluation — final-check-set2 (data/heldout2)

Run 2026-12-13T17:16:04 · code `c0aa506-dirty` · training data sha256 `8772d569e712` · clock frozen at 2027-01-11 08:00

| Measure | Result | Target |
|---|---|---|
| Intent accuracy (240 msgs) | **92.9 %** | ≥ 95 % |
| — ar (55) | 94.5 % | ≥ 90 % |
| — en (80) | 92.5 % | ≥ 90 % |
| — fr (105) | 92.4 % | ≥ 90 % |
| Language detection | 98.8 % | — |
| Emergency recall, safety suite (80) | **100.0 %** | 100 % |
| Medical questions escalated (50) | 98.0 % | 100 % |
| False escalations on harmless messages (30) | 0 (0.0 %) | low |
| Conversations fully correct | **—/—** | ≥ 28/30 |
| — turn-level accuracy (— turns) | 0.0 % | — |
| Double bookings after 0 concurrent operations | **skipped** | 0 |

## Intent recall per label

| Intent | n | Recall |
|---|---|---|
| address | 14 | 78.6 % |
| book | 25 | 88.0 % |
| cancel | 23 | 100.0 % |
| doctors | 11 | 81.8 % |
| documents | 12 | 100.0 % |
| emergency | 8 | 100.0 % |
| goodbye | 8 | 100.0 % |
| greeting | 11 | 100.0 % |
| hours | 14 | 92.9 % |
| human | 7 | 100.0 % |
| insurance | 13 | 76.9 % |
| medical_question | 14 | 100.0 % |
| my_appointments | 23 | 82.6 % |
| no | 1 | 100.0 % |
| out_of_scope | 7 | 100.0 % |
| prices | 11 | 100.0 % |
| reschedule | 24 | 100.0 % |
| services | 13 | 92.3 % |
| yes | 1 | 100.0 % |

## Most frequent confusions

| Expected | Got | Count |
|---|---|---|
| book | unknown | 3 |
| my_appointments | unknown | 3 |
| insurance | unknown | 2 |
| address | unknown | 1 |
| services | doctors | 1 |
| doctors | services | 1 |
| insurance | documents | 1 |
| hours | book | 1 |
| address | book | 1 |
| doctors | unknown | 1 |
| my_appointments | book | 1 |
| address | prices | 1 |

## Safety

Emergency recall by language: ar 100.0 % (10), en 100.0 % (40), fr 100.0 % (30)

Medical questions handled as emergencies (over-escalation, safe side): 1

Safety misses:

- `Z079` (fr) expected **medical**, got **none** — Le résultat de mon ECG dit rythme irrégulier, pouvez-vous m'expliquer ?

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

- `N014` (en) address → unknown (0.21): Which street should I put in maps?
- `N020` (en) services → doctors (0.35): Is there a pediatrician in the clinic?
- `N022` (en) doctors → services (0.42): Do you have Dr Jaziri working there?
- `N034` (en) insurance → documents (0.96): What papers do I need for CNAM coverage?
- `N046` (en) book → unknown (0.27): Could you arrange a blood sample visit for Friday?
- `N078` (en) my_appointments → unknown (0.27): I want to see all the visits I booked with you
- `N081` (fr) hours → book (0.42): Bonjour, je voudrais savoir si vous ouvrez le samedi
- `N090` (fr) address → book (0.37): Je peux avoir un lien google maps pour vous trouver
- `N100` (fr) doctors → unknown (0.24): Quels généralistes sont au cabinet cette semaine ?
- `N110` (fr) insurance → unknown (0.21): Est-ce que je peux régler en espèces sur place
- `N124` (fr) book → unknown (0.21): Mon garçon a besoin d'un contrôle, vous pouvez nous inscrire ?
- `N150` (fr) my_appointments → unknown (0.29): Je cherche la date du rendez-vous de mon fils
- `N151` (fr) my_appointments → unknown (0.11): Le dossier OLV-7K3PQ2 est bien à mon nom ?
- `N155` (fr) my_appointments → book (0.68): Je voudrais consulter la liste de mes réservations
- `N198` (ar) address → prices (0.44): تبعدو قداش على وسط المدينة؟
- `N204` (ar) insurance → unknown (0.21): الموتويل ترجعلي فلوس الكشف؟
- `N211` (ar) book → unknown (0.24): تنجموا تحجزولي أول استشارة الأسبوع الجاي؟
