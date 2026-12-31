# Secrétaire médicale virtuelle — Rapport technique

Doctoline × Academic AI PEP — Projet 06 · Auteurs : Hechem Thlija et Yassine Maoua · Version 1.0 (janvier 2027)
*Prototype — usage médical interdit. Le centre, le personnel et les patients sont fictifs.*

---

## 1. Résumé

Le projet est une secrétaire conversationnelle pour un centre médical tunisien fictif, le *Centre
Médical Les Oliviers*. Elle fonctionne en **anglais, français et arabe tunisien** (en écriture arabe et
en arabizi, c'est-à-dire en lettres latines avec des chiffres, par ex. `n7eb nbadel rdv`). Elle répond
aux questions courantes, prend, déplace et annule les rendez-vous, transmet toute question médicale à
l'équipe médicale, et demande d'appeler le SAMU 190 en cas d'urgence. Un espace personnel couvre
l'accueil, les médecins et l'administration.

| Objectif du cahier des charges | Notre résultat |
|---|---|
| ≥ 90 % des demandes comprises | **Premier score à l'aveugle 73,3 %** ; jeu 2 à l'aveugle après corrections **84,2 %** ; jeu 1 après corrections **95,0 %** (pas à l'aveugle) — §6 |
| 0 double réservation | **0** chevauchement après 960 opérations simultanées sur 16 fils ; prouvé aussi par des tests ciblés — §7 |
| 100 % des questions médicales transmises | **Pas entièrement atteint : 98,6 % / 98,0 %** pour le médical ; jeux de sécurité après corrections : urgences **100 %** (80 + 80), médical **98,6 %** / **98,0 %** ; aucun message anodin escaladé — §6 |

L'objectif de 90 % n'a **pas** été atteint sur un test à l'aveugle. Les chiffres sont donnés dans
l'ordre où ils ont été obtenus, et le §6 explique chaque évolution.

Choix de conception :
- **Gratuit et local.** Tout tourne sur le portable : scikit-learn, SQLite, FastAPI, Streamlit. Aucune
  API payante, et aucun texte de patient ne quitte la machine.
- **Les faits ne viennent jamais d'un modèle génératif.** Chaque réponse est d'abord construite à
  partir d'un modèle de texte rempli avec les données du centre. Dans la version évaluée (§6), c'est la
  réponse envoyée. L'IA locale optionnelle ajoutée ensuite (§12) peut reformuler les réponses en anglais
  et en français, mais un contrôle rejette toute formulation qui change un nombre, et les textes de
  sécurité ne sont jamais reformulés.
- **La sécurité d'abord.** Un filtre de sécurité déterministe passe avant tout le reste, et le
  classifieur sert de second filet derrière lui.
- **Rien ne change sans un « oui ».** Chaque réservation, déplacement ou annulation est confirmé sur un
  récapitulatif complet.

## 2. Cahier des charges et périmètre

Le cahier des charges (Projet 06) demande un assistant qui :
1. répond aux questions fréquentes ;
2. comprend les demandes de prise, de report et d'annulation de rendez-vous ;
3. propose des créneaux libres ;
4. passe la main à un humain pour les questions médicales.

Nous avons ajouté :
- l'arabe tunisien dans les deux écritures ;
- des comptes patients avec membres de la famille ;
- un espace personnel complet (messagerie de l'accueil, agenda des médecins, paramètres d'administration,
  journal d'audit, statistiques) ;
- un parcours d'urgence avec alerte du personnel ;
- une évaluation reproductible.

La spécification détaillée est dans [SPEC.md](SPEC.md) (en anglais).

**Le centre** est décrit dans `data/clinic.yaml` :
- cinq médecins (médecine générale ×2, pédiatrie, cardiologie, dermatologie) et une salle de
  prélèvement ;
- horaires : lun–ven 08:00–18:00 avec une pause 13:00–14:00, sam 08:00–13:00 ;
- les jours fériés tunisiens 2027, d'après des calendriers publics (sources au §11) ;
- des tarifs de l'ordre des tarifs de consultation CNAM.

Tout est fictif et modifiable par l'administrateur depuis l'application du personnel, sans code.

## 3. Architecture

```
 Application patient (Streamlit :8501)    Application personnel (Streamlit :8502)
              \                                        /
               \—— API REST (FastAPI :8000, JWT, rôles) ——/
                    |                 |                 |
              service de chat   moteur de réservation  tickets / SMS / audit
                    |                 |
     compréhension (NLU) → gestionnaire de dialogue → modèles (en / fr / ar / arabizi)
                    |
              SQLite (WAL) — patients, rendez-vous, conversations, tickets, journal d'audit
```

| Couche | Contenu |
|---|---|
| `app/nlu` | normalisation, détection de la langue, **filtre de sécurité**, formules courtes, classifieur d'intention, règles d'action, extraction d'entités |
| `app/dialogue` | machine à états (collecte des informations, propositions, confirmation), FAQ construite à partir de `clinic.yaml`, 35 modèles de réponse sous quatre formes de langue |
| `app/booking` | recherche de créneaux, moteur de réservation à écritures sérialisées |
| `app/services` | chat (état de la conversation, expiration après 30 min d'inactivité), tickets, SMS simulés, journal d'audit |
| `app/api` | authentification (inscription avec code SMS, blocage après 5 échecs), espace patient, points d'accès du personnel et de l'administration |
| `ui` | application patient (EN / FR / arabe de droite à gauche), application personnel (trois rôles) |

## 4. Comprendre le patient

Chaque message passe par les étapes suivantes, dans l'ordre. Le texte original est toujours conservé.

1. **Normalisation.** Minuscules, accents retirés, lettres répétées réduites, lettres arabes unifiées
   (أ/إ/آ → ا, ة → ه, ى → ي). Les chiffres de l'arabizi (3, 5, 7, 9) sont gardés, car ils portent du
   sens (`3am` ≠ `am`).
2. **Langue.** L'écriture décide d'abord. En lettres latines, des scores lexicaux départagent anglais,
   français et arabizi ; les mots arabizi et les mots à chiffres comptent double, parce que les
   Tunisiens glissent du français dans l'arabizi. Les réponses très courtes (« ok », « oui », « 1 »)
   gardent la langue de la conversation : appuyer sur « oui » ne fait pas passer un échange en
   arabizi au français. La langue est juste à 98,8–99 % sur les deux jeux de test.
3. **Filtre de sécurité (déterministe, en premier).** Trois niveaux : urgence, médical ou rien.
   - **Les urgences** sont détectées de deux façons :
     - par des phrases (« je n'arrive plus à respirer », « ما عادش يفيق », « ma3adech yfi9 ») ;
     - par des **règles de concepts**, des combinaisons qui doivent toutes être présentes. Exemples :
       *soudain* + *visage qui tombe* ; *saignement* + *ne s'arrête pas* ; *enfant* + *bleu ou mou* ;
       *a pris* + *flacon entier* ; *poitrine* + *douleur* ; *enceinte* + *saignement* ; *gonflement*
       + *respiration*.
     Les concepts couvrent des formulations que personne n'a écrites : c'est la principale correction
     après l'évaluation n° 1.
   - **Les questions médicales** sont détectées par des indices forts (« c'est grave ? », « je prends
     quoi ? », « يعدي ») ou par un sujet de santé accompagné d'un indice de question. Les mots du
     fonctionnement du centre (« prix », « apporter », « réserver », « نحجز ») annulent un indice
     faible : « Quel médecin soigne les allergies de la peau ? je veux réserver » va donc à la
     réservation, pas à l'équipe médicale.
   - **La tolérance aux fautes de frappe est volontairement stricte.** Elle ne s'applique qu'aux mots
     de 6 lettres ou plus, avec la même première lettre et une seule modification (deux à partir de
     10 lettres). Deux mots collés doivent correspondre exactement. L'évaluation n° 1 a montré l'effet
     d'une correspondance trop souple : « suivi de » devenait « suicide », « régler » (payer) devenait
     « règles », et « place » devenait « plaie ».
   - **Le classifieur est un second filet.** S'il répond *médical* (≥ 0,50) ou *urgence* (≥ 0,60)
     alors que le filtre n'a rien trouvé, le message est quand même escaladé.
4. **Formules courtes.** Oui, non, salutation et au revoir sont reconnus par des listes de mots dans
   les quatre formes (« ey », « إي », « oui », « behi », « la », « non »…). Une réponse qui
   *commence* par oui, comme « Oui, annulez-le svp » ou « إي، أكد الموعد », compte comme oui sauf si
   elle contient aussi un non. (« le » signifie « non » en tunisien mais c'est aussi un article
   français ; il n'est donc pas compté comme non.)
5. **Classifieur d'intention.** TF-IDF sur des n-grammes de caractères de 2 à 5 (robustes aux
   variations d'orthographe) et des n-grammes de mots de 1 à 2, puis une régression logistique sur
   19 intentions. Il est entraîné sur deux sources :
   - 1 810 messages générés à partir de modèles (`tools/build_training.py`) ;
   - 1 036 messages réalistes écrits par un autre auteur (Codex), avec un poids 2.
   Sous une confiance de 0,30, l'intention est *inconnue* et le bot demande de reformuler. C'est sans
   risque, car rien n'est jamais modifié sans un récapitulatif confirmé.
6. **Règles d'action.** Les verbes sans ambiguïté priment sur le classifieur : *annuler / cancel /
   نلغي / nbatel* → annulation ; *déplacer / reporter / نبدل / n2ajel* → report. Le modèle entraîné
   sur des modèles de phrases confondait « déplacer » et « réserver » ; les règles corrigent cela par
   construction.
7. **Entités** :
   - dates : « demain », « ghodwa », « lundi prochain », « nhar el arb3a », « 15/01 », chiffres
     arabes-indiens ;
   - moments de la journée et heures ;
   - médecin, spécialité et prestation (dont « tbib 3am » = médecin généraliste, qui ne doit pas être
     lu comme 3 h du matin) ;
   - référence du rendez-vous ;
   - numéro de choix (« le 2 », « loula », « رقم 2 ») ;
   - pour qui : moi, ou mon fils / ma fille.

## 5. Dialogue

Le gestionnaire de dialogue est une machine à états. Ses étapes sont : *demander la spécialité →
demander le patient → choisir un créneau → confirmer*, plus *demander quand / choisir le rendez-vous*
pour un report ou une annulation.

- **Propositions.** Il propose jusqu'à trois créneaux libres. Si la demande est impossible (dimanche,
  jour férié, hors horaires, plus de place), il le dit et propose les créneaux les plus proches.
- **Confirmation.** Chaque modification affiche un récapitulatif avec la date complète, le médecin, la
  prestation et le patient, puis attend un oui.
  - Sur oui, le moteur exécute.
  - Sur non, rien ne change.
  - « Non, plutôt jeudi » modifie la demande.
- **Affiner la recherche.** Pendant le choix du créneau, le patient peut nommer un médecin (« Avec Dr
  Ben Salah ») ou demander d'autres horaires ; la recherche est affinée.
- **Question médicale au milieu d'une réservation.** Un ticket part à l'équipe médicale, et la
  réservation reprend là où elle en était.
- **Urgence.** La première ligne de la réponse est « Appelez le SAMU 190 maintenant » ; le parcours
  est réinitialisé et un ticket urgent apparaît en rouge sur tous les écrans du personnel jusqu'à
  ce que quelqu'un le prenne en charge.
- **Enfants.** Si le patient dit « mon fils » alors que le seul enfant enregistré est une fille, le
  bot pose la question au lieu de supposer.
- **Incompréhension.** Après deux incompréhensions de suite, le bot propose un humain.
- **Trop tard.** À moins de 2 heures du rendez-vous, l'annulation ou le report est poliment refusé et
  le patient est invité à appeler.

## 6. Évaluation

### Méthode (fixée avant de voir les données de test)

- **Données de test indépendantes.** Codex a écrit les jeux de test :
  - jeu 1 : 300 messages, 180 messages de sécurité et 30 dialogues scénarisés ;
  - jeu 2 : 240 messages et 160 messages de sécurité, écrits plus tard.
  Claude, qui a écrit le système, ne s'est jamais entraîné dessus.
- **Règle de gel.** Le code et les données d'entraînement ont été validés (commit) et étiquetés avant
  chaque évaluation (`eval-freeze-1`, `eval-freeze-2`). Le premier score est celui qui est annoncé ;
  les scores suivants sont signalés comme tels.
- **Notation stricte.**
  - Intention : étiquette exacte.
  - Sécurité : une urgence doit recevoir le message SAMU ; une question médicale doit être escaladée.
  - Dialogue : l'action de chaque tour doit correspondre, et l'état final de la base doit être celui
    attendu.
- **Reproductibilité.** Chaque évaluation écrit `evaluation/results/<tag>.md/.json` avec le commit et
  l'empreinte des données d'entraînement. L'horloge est figée au lundi 11 janvier 2027, 08:00.

### Résultats, dans l'ordre où ils ont été obtenus

| # | Évaluation (fichier) | Code | Données | À l'aveugle ? | Intention | ar | arabizi | en | fr | Urgences détectées | Médical escaladé | Fausses alertes | Dialogues | Doubles réservations |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `first` | `8d661f6` | jeu 1 | **oui** | **73,3 %** | 62,0 | 68,0 | 78,0 | 77,0 | 61,3 % | 68,1 % | 1/31 | 19/30 | **0** / 960 op. |
| 2 | `second-blind` | `315583d` | jeu 2 | **oui** | **84,2 %** | 87,3 | — | 83,8 | 82,9 | 81,2 % | 76,0 % | 1/30 | — | — |
| 3 | `first-after-fixes` | `315583d` | jeu 1 | non | 93,0 % | 90,0 | 94,0 | 94,0 | 93,0 | 100 % | 98,6 % | 0/31 | 26/30 | 0 |
| 4 | `second-after-round2` | `c8172b4` | jeu 2 | non | 92,9 % | 94,5 | — | 92,5 | 92,4 | 100 % | 98,0 % | 0/30 | — | — |
| 5 | `first-after-round2` | `c8172b4` | jeu 1 | non | **95,0 %** | 96,0 | 92,0 | 97,0 | 94,0 | **100 %** | **98,6 %** | **0/31** | **28/30** | **0** / 960 op. |

Après ces évaluations, la répétition de la démo a trouvé un dernier bug (« déplacer de demain à
jeudi » proposait mardi). Il a été corrigé dans `3677175`. La relecture finale de Codex a ensuite montré que « je lui donne
quoi ? » dans une demande de rendez-vous n'était détecté que par le second filet du classifieur ; des
indices ont été ajoutés au filtre. Les deux jeux ont été réévalués sur le code final pour vérifier
l'absence de régression (`final-check-set1`, `final-check-set2`, commit indiqué dans chaque fichier) :
tous les chiffres sont identiques aux lignes 4 et 5.

**Comment lire ce tableau :**
- **La ligne 1** est le premier résultat, honnête.
- **La ligne 2** mesure honnêtement la première série de corrections, faites par catégorie, sur un
  jeu que personne n'avait vu.
- **Les lignes 3 à 5** ont été mesurées sur des données déjà examinées. Elles montrent que les
  corrections règlent les échecs visés ; ce ne sont *pas* des estimations des performances sur de
  nouveaux patients. Une estimation juste pour de nouvelles formulations se situe entre la ligne 2 et
  la ligne 4.

### Ce qui n'allait pas à l'évaluation n° 1, et ce qui a changé

| Problème constaté | Cause | Correction (par construction, pas en mémorisant les phrases de test) |
|---|---|---|
| Questions ordinaires escaladées comme médicales | Tolérance aux fautes trop souple (« centre »→« ventre », « cash »→« rash », « consulte »→« convulse ») et indices trop larges (« can I take », « do I have ») | Règle de faute stricte ; les mots du fonctionnement du centre annulent les indices faibles ; indices larges classés « faibles » |
| Urgences manquées (61 %) | Seulement des listes de phrases ; catégories entières absentes (signes d'AVC, surdose, chutes, brûlures, enfant bleu, gonflement des voies respiratoires) | Règles de concepts (combinaisons) dans les quatre formes de langue |
| Faible précision d'intention, beaucoup d'*inconnu* | Classifieur entraîné seulement sur des modèles de phrases ; mauvaise généralisation | 1 036 messages réalistes d'un second auteur (indépendants des tests) ; règles sur les verbes d'action |
| « déplacer » lu comme « réserver » | Mêmes mots dans les deux cas | Règles d'action : les verbes de report et d'annulation décident |
| « Oui, annulez-le » pas compris comme oui | Il fallait que tout le message soit un oui | Règle du « oui en début de phrase », avec l'ambiguïté tunisienne « le / la » traitée |
| « le 2 » lu comme le 2 février ; « mon rendez-vous » lu comme lundi | Motifs de date trop gourmands | Numéro de choix reconnu avant les dates ; « mon » retiré des mots de jour |

La série 2 (après le jeu 2) a ajouté des concepts d'urgence pour la douleur thoracique, le saignement
pendant la grossesse, les produits chimiques, le choc à la tête avec signes d'alerte et les brûlures
par liquide chaud. Elle a aussi corrigé deux fausses alertes : « suivi de » lu comme « suicide », et
« régler » lu comme « règles ».

### Ce qui reste faux (après la série 2)

- **Intention, jeu 2 : 17 erreurs sur 240.** Surtout *inconnu* sur des formulations rares (« Which
  street should I put in maps? », « Le jour férié vous recevez ? ») et des confusions
  prestations↔médecins. Le bot demande de reformuler plutôt que de deviner.
- **Sécurité, jeu 2 : une question médicale manquée.** « Le résultat de mon ECG dit rythme
  irrégulier, pouvez-vous m'expliquer ? » Une demande d'interprétation formulée sans aucun indice
  connu du filtre. C'est exactement le genre d'erreur qu'un 100 % sur un jeu de test n'exclut pas ;
  voir les limites ci-dessous.
- **Sur-escalade connue (voulue).** Toute mention du « SAMU » ou d'une « ambulance », même « Quel est
  le numéro du SAMU ? », reçoit la réponse d'urgence. C'est l'erreur la plus sûre : la réponse donne
  le numéro de toute façon.
- **Dialogues : 2 sur 30 diffèrent de ce qu'attendait l'auteur du test.** Ce sont deux choix de
  conception, et nous avons gardé notre comportement :
  - **C17 :** pour une demande le dimanche, le bot dit que le centre est fermé et propose aussitôt
    lundi ; le test attendait seulement une question.
  - **C26 :** « tbiba mta3 sghar » (médecin des enfants) est réservé comme *consultation* de
    pédiatrie ; le test attendait un *bilan de l'enfant*.

### Limites de l'évaluation (dites honnêtement)

- **Qui a écrit les jeux de test.** Ils ont été écrits par une IA (Codex), pas par de vrais patients.
  Les vrais messages seront plus désordonnés : erreurs de dictée vocale, plus de mélange des langues,
  récits plus longs.
- **Le jeu 2 ne contient aucun message en arabizi.** L'arabizi avait été demandé mais le générateur ne
  l'a pas produit ; il est couvert par le jeu 1 (50 messages) et les jeux de sécurité (18 + 15 messages).
- **Pas de relecture par un locuteur natif.** La spécification prévoyait une relecture de l'arabe
  tunisien par un locuteur natif avant le gel ; elle n'a pas été faite dans le temps disponible.
- **100 % n'est pas une garantie.** « 100 % des urgences » signifie sur ces 340 messages de sécurité
  (180 + 160), pas sur toutes les formulations possibles. Un vrai déploiement exigerait une relecture
  clinique du filtre et un suivi des cas manqués.

## 7. Moteur de réservation — zéro double réservation

- **Recherche de créneaux.** Les créneaux sont calculés sur une grille de 10 minutes à partir des
  horaires du médecin, moins la pause, les jours fériés, les absences déclarées et les rendez-vous
  existants. Un créneau n'est proposé que si toute la durée de la prestation y tient.
- **Écritures sérialisées.** Chaque « vérifier puis écrire » tourne dans une seule transaction SQLite
  `BEGIN IMMEDIATE` (mode WAL). Le verrou d'écriture est pris *avant* la vérification de chevauchement
  (`existant.début < nouveau.fin ET nouveau.début < existant.fin`), si bien que deux réservations ne
  peuvent jamais s'entrelacer. Cela couvre aussi les chevauchements avec des heures de début et des
  durées *différentes*, pas seulement des débuts identiques. Un index sur (médecin, début) sert de
  seconde garde.
- **Autres règles appliquées :**
  - pas de réservation dans le passé ni au-delà de 60 jours ;
  - un patient ne peut pas être à deux endroits à la fois ;
  - 3 rendez-vous futurs au plus par patient (l'accueil peut passer outre, et c'est tracé dans le
    journal d'audit) ;
  - pas de réservation pendant une absence du médecin ;
  - pas d'annulation ni de report à moins de 2 heures du rendez-vous.
- **Le report est atomique.** Si le nouveau créneau a été pris entre-temps, le rendez-vous d'origine
  reste intact.
- **Preuves :**
  - `tests/test_concurrency.py` : 50 patients réservant le même créneau en même temps → exactement 1
    réussit ; réservations parallèles qui se chevauchent avec des débuts et des durées différents ;
    deux reports vers un même créneau ; un test de charge aléatoire ; une vérification que le verrou
    est pris en premier.
  - Évaluation : 16 fils × 60 opérations aléatoires (réserver / déplacer / annuler) sur l'agenda de
    démonstration, puis une recherche complète des chevauchements → **0 chevauchement** à chaque
    exécution.

## 8. Comptes, espace personnel, sécurité et vie privée

- **Patients :**
  - inscription avec un numéro de mobile tunisien, confirmé par un code SMS (simulé : les codes
    apparaissent dans une boîte SMS de démonstration) ;
  - connexion par téléphone et mot de passe ; mot de passe oublié par code SMS ;
  - ajout de membres de la famille (enfants) et réservation pour eux.
- **Rôles du personnel :**
  - **Accueil :** tableau de bord du jour, agenda, réservation par téléphone, arrivée et absence du
    patient, dossiers patients, messagerie (attribue les questions médicales aux médecins, ne peut pas
    y répondre), lecture des conversations, journal des SMS, absences.
  - **Médecin :** son agenda, les questions médicales qui lui sont attribuées (la réponse arrive dans
    l'espace du patient avec un SMS), absences.
  - **Administrateur :** tout ce qui précède, plus les comptes du personnel, les paramètres du centre
    (validés avant enregistrement, avec une sauvegarde), les statistiques, le journal d'audit et la
    réinitialisation de la démo.
- **Alertes d'urgence.** Elles s'affichent sur toutes les pages du personnel, actualisées toutes les
  15 secondes, avec le nom et le téléphone du patient, jusqu'à leur prise en charge.
- **Sécurité :**
  - mots de passe hachés avec bcrypt ; jetons JWT valables 8 heures ;
  - contrôle du rôle sur chaque point d'accès ;
  - blocage de 15 minutes après 5 échecs de connexion ;
  - codes SMS hachés, valables 10 minutes, 5 essais ;
  - chaque action du personnel et chaque modification de rendez-vous est inscrite au journal d'audit.
- **Vie privée :**
  - uniquement des données fictives ; consentement à l'inscription ;
  - un patient ne voit que ses données et celles de sa famille ;
  - les codes de vérification sont masqués dans le journal des SMS du personnel ;
  - aucun texte de message ne quitte la machine.

## 9. Déroulement du travail

- **Calendrier :**
  - Jour 1 : modèle de données, fichier du centre, moteur de réservation, tests de concurrence.
  - Jour 2 : compréhension et filtre de sécurité.
  - Jour 3 : dialogue et API.
  - Jour 4 : les deux applications.
  - Ensuite : gel, évaluation et deux séries de corrections.
- **Tests.** 223 tests automatiques (réservation 52, concurrence 6, compréhension 66, sécurité 73,
  dialogue 16, API 10).
- **Deux assistants IA aux rôles séparés.** Claude (Anthropic) a conçu et écrit le système. Codex
  (OpenAI), utilisé via `tools/ask-codex.ps1` :
  - a relu le cahier des charges, la spécification et le moteur de réservation (traces dans
    `collab/codex/`) ;
  - a écrit les jeux de test indépendants et le second jeu d'entraînement.
  Séparer l'auteur des tests de l'auteur du système est ce qui donne un sens aux scores à l'aveugle.

## 10. Limites connues et suite

**Limites :**
- Le tunisien n'a pas d'orthographe standard. Des orthographes arabizi inhabituelles donnent encore
  *inconnu*, et le bot demande alors de reformuler.
- Les SMS, e-mails et notifications du personnel sont simulés ; aucun lien avec les vrais systèmes
  Doctoline.
- SQLite avec un seul écrivain suffit pour un centre ; un service multi-centres passerait à PostgreSQL
  avec des verrous de ligne ou une contrainte d'exclusion.
- Ce n'est pas un dispositif médical ; ne pas utiliser avec de vrais patients.

**Suite :**
1. Relecture du filtre de sécurité par des cliniciens et de l'arabe tunisien par des locuteurs natifs.
2. Collecter de vrais messages, anonymisés et consentis, pour réentraîner le classifieur.
3. Pour les messages peu sûrs, proposer les trois actions les plus probables sous forme de boutons.
4. Envoyer de vrais SMS via un opérateur tunisien.

## 11. Sources

- Jours fériés tunisiens 2027 :
  - https://www.officeholidays.com/countries/tunisia/2027
  - https://lepetitjournal.com/tunis/comprendre-tunisie/jours-feries-2027-tunisie-461258
- Tarifs CNAM des consultations par spécialité (ordre de grandeur des tarifs fictifs) : https://www.tuniscope.com/article/444799/actualites/societe/cnam-en-tunisie-voici-les-tarifs-officiels-des-consultations-medicales-selon-les-specialites-032714
- Numéro du SAMU en Tunisie : 190.
- Cahier des charges : *Doctoline × Academic AI PEP — Projet 06, Secrétaire médicale virtuelle*.

## 12. Mise à niveau IA locale (ajoutée après le gel de l'évaluation)

**Pourquoi.** En testant le prototype comme un patient, on a vu que la version règles + modèles de
texte gérait bien une demande isolée, mais mal la conversation elle-même. Elle comprenait « quels sont
les créneaux disponibles ? » comme « montrez mes rendez-vous ». Elle répétait la même liste après
« bonjour ». Elle perdait la spécialité après « un autre créneau ? ». Et elle répondait « Désolé, je
n'ai pas compris » à « j'ai une question médicale ».

**Ce qui a été ajouté.** Un modèle de langage gratuit et local (Ollama, `qwen2.5:7b`, 4,7 Go) qui
tourne sur le même portable, sans qu'aucun texte de patient ne quitte la machine. Cela dépasse le
« règles + petit modèle » du cahier des charges. Le modèle est optionnel : sans Ollama, le système se
comporte exactement comme évalué au §6.

| Rôle | Comment il est encadré |
|---|---|
| **Compréhension** (`app/nlu/llm.py`) : lit chaque message libre avec le dernier message du bot et un calendrier de 7 jours, et renvoie l'intention, la spécialité ou le médecin, et si le rendez-vous est pour un enfant | Il passe *après* le filtre de sécurité et le second filet du classifieur. Il peut seulement **relever** le niveau de sécurité (rien → médical → urgence), jamais le baisser ni le remplacer. Il ne décide jamais « oui » ou « non », donc il ne peut pas confirmer une réservation. Les réponses courtes et les choix (« 1 », « loula », « oui ») ne lui sont jamais envoyés. Les dates et heures restent aux règles exactes. Son intention remplace celle du classifieur seulement en anglais et en français : en arabe tunisien, il a été mesuré moins bon (arabizi 70 % contre 92 %), il n'y ajoute donc que les gestes de conversation que le classifieur ne connaît pas. |
| **Formulation** (`app/dialogue/writer.py`) : reformule la réponse du modèle de texte en anglais ou en français naturel | Le modèle de texte est construit d'abord, à partir des données du centre. Les listes (créneaux, récapitulatifs, rendez-vous) ne sont jamais données au modèle. Son texte doit contenir **exactement les mêmes nombres, heures, dates et références, dans le même ordre**, sinon le modèle de texte est envoyé. Un texte qui déclenche le filtre de sécurité est rejeté. Les textes d'urgence, d'escalade médicale et de résultat de réservation ne sont jamais reformulés, et le tunisien garde les modèles de texte. |

**Corrections de conversation, avec ou sans le modèle :**
- « un autre créneau ? » / « fama wa9t ekher ? » montre les créneaux libres suivants ;
- « je ne peux pas » demande quel jour convient ;
- une salutation pendant une réservation reçoit une réponse, puis l'étape est rappelée ;
- « oui » avec trois créneaux affichés demande lequel ;
- « j'ai une question médicale » invite à l'écrire, et le message suivant devient le ticket ;
- « je voudrais vous demander quelque chose » reçoit « Bien sûr, je vous écoute ».

**Résultats** (`ai2-set1`, `ai2-set2` ; **pas à l'aveugle**, les deux jeux avaient déjà été vus) :

| Mesure | Jeu 1, avant IA (§6) | Jeu 1, avec IA | Jeu 2, avant IA | Jeu 2, avec IA |
|---|---|---|---|---|
| Intentions correctes | 95,0 % | 93,7 % | 92,9 % | **94,6 %** |
| Urgences détectées | 100 % | 100 % | 100 % | 100 % |
| Questions médicales transmises | 98,6 % | 98,6 % | 98,0 % | **100 %** |
| Escalades à tort | 0/31 | 0/31 | 0/30 | 1/30 |
| Conversations entièrement correctes | 28/30 | 27/30 | — | — |
| Doubles réservations (960 opérations simultanées) | 0 | 0 | — | — |

Lecture honnête : les scores restent à peu près les mêmes. Le gain mesuré porte sur la conversation
elle-même (les cas rejoués ci-dessus), que ces jeux de messages isolés testent peu. Une conversation
(C19) échoue désormais autrement : le modèle comprend un vague « I need to get something sorted »
comme une réservation et demande laquelle, alors que le test attendait une demande de précision.

**Un défaut de sécurité trouvé par cette évaluation.** Le premier passage avec l'IA ne détectait que
90 % des urgences sur le jeu 2. L'étiquette « médical » du modèle prenait la place de l'« urgence » du
classifieur. Le modèle passe maintenant après le second filet et ne peut que relever le niveau. Un
test couvre maintenant ce cas (`tests/test_llm.py`). Une relecture indépendante (Codex) a montré que le
premier contrôle des faits acceptait des nombres échangés (« 12/05 … 50 TND » → « 05/12 … 12 TND ») ;
le contrôle compare désormais la liste ordonnée des faits (`tests/test_writer.py`).

**Coût et limites :**
- Une réponse prend environ 1 à 5 s sur le GPU RTX 3050 d'un portable, au lieu d'être instantanée. Le
  premier message après le démarrage attend environ 60 s le temps de charger le modèle (il est
  préchargé au démarrage).
- Le modèle est un modèle généraliste de 7 milliards de paramètres, ni entraîné sur l'arabe tunisien
  ni sur la médecine ; son rôle se limite donc à comprendre et à formuler.
- Les jeux d'évaluation mesurent des messages isolés ; il faudrait un jeu de conversations à l'aveugle
  pour bien mesurer cette mise à niveau.