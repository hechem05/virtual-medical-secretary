# Guide d'utilisation — Secrétaire virtuelle Les Oliviers

*Prototype — usage médical interdit. Le centre, les médecins, les patients et les tarifs sont fictifs.*
**En cas d'urgence, appelez le SAMU 190. Le chat ne peut pas gérer les urgences.**

Pour lancer les applications, voir le [README](../README.md) (`python run.py --frozen`).

- Application patient : http://localhost:8501
- Application du personnel : http://localhost:8502

Les identifiants de démonstration sont dans [DEMO_ACCOUNTS.md](DEMO_ACCOUNTS.md).

---

## Partie 1 — Patients

### Langue
Choisissez **English, Français ou العربية** en haut de la barre latérale. L'interface en arabe
s'affiche de droite à gauche.

L'assistant répond dans la langue **dans laquelle vous écrivez** : anglais, français, arabe tunisien
en lettres arabes (`نحب موعد غدوة`) ou en arabizi (`n7eb rdv ghodwa`).

### Sans compte (visiteur)
L'onglet **Poser une question (sans compte)** permet de poser des questions générales :
- horaires et jours fériés ;
- adresse et accès ;
- prestations, médecins et leurs jours ;
- tarifs, assurance (CNAM, mutuelle) et documents à apporter.

Pour réserver, il faut un compte.

### Créer un compte
1. Ouvrez **Créer un compte**.
2. Indiquez vos nom et prénom, sexe, date de naissance et **numéro de mobile tunisien** (8 chiffres,
   par ex. `22 123 456`).
3. Ajoutez si vous le souhaitez un e-mail et votre assurance.
4. Choisissez un mot de passe (au moins 8 caractères, avec une lettre et un chiffre) et acceptez les
   conditions du prototype.
5. Saisissez le **code à 6 chiffres** envoyé par SMS. Dans ce prototype aucun vrai SMS n'est envoyé :
   le code s'affiche dans la **boîte SMS de démonstration** en bas de la page.

Mot de passe oublié ? Utilisez **Mot de passe oublié** : un code est envoyé par SMS (simulé).

### Parler à l'assistant (💬 Assistant)
Écrivez comme à une secrétaire. Quelques exemples :

| Vous voulez… | Vous pouvez écrire |
|---|---|
| Réserver | « Je voudrais un rendez-vous chez un généraliste demain matin » · « rdv pédiatre samedi pour ma fille » · « n7eb rdv 3and tbib 3am nhar el khmis » |
| Déplacer | « Je peux déplacer mon rendez-vous OLV-AB12CD à vendredi ? » · « n7eb nbadel rdv mte3i » |
| Annuler | « Annulez mon rendez-vous de lundi » · « نحب نلغي الموعد متاعي » |
| Voir vos rendez-vous | « Quels sont mes rendez-vous ? » · « chnowa 3andi rdv? » |
| Poser une question pratique | « Vous fermez à quelle heure le samedi ? » · « Vous acceptez la CNAM ? » |
| Parler à une personne | « Je veux parler à quelqu'un de l'accueil » |

Déroulement d'une réservation :
1. L'assistant demande ce qui manque : le type de médecin, la personne concernée (vous ou un enfant)
   et le jour.
2. Il propose jusqu'à **trois horaires libres**. Répondez par le numéro (« le 2 », « loula ») ou une
   heure (« 10h20 »).
3. Il affiche un **récapitulatif** (date, heure, médecin, prestation, patient) et vous demande de
   confirmer.
4. **Rien n'est réservé, déplacé ou annulé tant que vous n'avez pas dit oui.** Dites « non » pour
   arrêter, ou « non, plutôt jeudi » pour changer.
5. Vous recevez une référence comme `OLV-AB12CD` et un SMS de confirmation (simulé).

Bon à savoir :
- Un rendez-vous peut être annulé ou déplacé jusqu'à **2 heures** avant. Ensuite, appelez le centre.
- Vous pouvez avoir **3** rendez-vous à venir au maximum.
- **Les questions médicales** (« Ce bouton est-il grave ? », « Je peux prendre de l'ibuprofène ? »)
  ne reçoivent pas de réponse de l'assistant. Elles sont transmises à l'équipe médicale, et la
  réponse arrive dans **✉️ Messages**, en général sous un jour ouvré.
- Si vous décrivez une **urgence**, l'assistant vous demande d'**appeler immédiatement le SAMU 190**
  et prévient le centre. N'attendez pas de réponse dans le chat.
- Vous pouvez d'abord dire « j'ai une question médicale » : l'assistant vous invite à l'écrire, et
  votre message suivant part aux médecins.
- Si les créneaux proposés ne vous conviennent pas, dites « un autre créneau ? » / « fama wa9t ekher ? »
  pour voir les suivants, ou « je ne peux pas » puis le jour qui vous arrange.
- **IA locale.** Quand l'ordinateur du centre fait tourner l'IA locale (Ollama), l'assistant comprend
  des formulations plus libres et répond plus naturellement en français et en anglais. Une réponse peut
  prendre 1 à 5 secondes. Les horaires, prix et références viennent toujours des données du centre.

### Les autres pages
- **📅 Mes rendez-vous :** rendez-vous à venir et passés. **Annuler** est possible jusqu'à 2 heures
  avant.
- **➕ Réserver :** réserver sans le chat : choisissez une prestation, un médecin et un horaire libre.
- **✉️ Messages :** les réponses du centre à vos questions ; vous pouvez aussi écrire au centre.
- **👨‍👩‍👧 Famille :** ajoutez vos enfants, puis réservez pour eux (par ex. en pédiatrie).
- **👤 Profil :** modifiez vos coordonnées et votre langue, et changez votre mot de passe.
- **📱 SMS (démo) :** les messages que le centre vous aurait envoyés par SMS.

---

## Partie 2 — Personnel

Connectez-vous sur http://localhost:8502 avec votre identifiant. Le compte est bloqué 15 minutes
après 5 mots de passe erronés. La langue de l'interface (FR / EN) se choisit dans la barre latérale.

### Alertes d'urgence (tout le monde)
Quand un patient décrit une urgence dans le chat, une **bannière rouge** apparaît en haut de toutes
les pages, actualisée toutes les 15 secondes. Elle indique le nom du patient, son téléphone et son
message, et reste affichée jusqu'à ce que quelqu'un clique sur **✔ Pris en charge**. Le patient a
déjà reçu la consigne d'appeler le SAMU 190. Rappelez-le.

### Accueil
- **🏠 Tableau de bord :** rendez-vous du jour, arrivées, retards, absences, créneaux libres et
  messages en attente. Il signale les questions médicales pas encore attribuées à un médecin.
- **📅 Agenda :** une colonne par médecin pour le jour choisi (◀ ▶ pour changer de jour), avec les
  absences et les jours fériés. Cliquez sur un rendez-vous pour voir le patient et son téléphone, et
  le marquer **Arrivé**, **Terminé** ou **Absent**, ou l'annuler.
- **➕ Nouveau rendez-vous :** réserver pour un patient au téléphone. Cherchez le patient, choisissez
  une prestation, un médecin et un horaire libre. Vous pouvez passer outre la limite de 3
  rendez-vous, et c'est enregistré.
- **🗂️ Patients :** recherche par nom, téléphone ou numéro CNAM ; ouverture du dossier (coordonnées,
  famille, rendez-vous, messages, conversations) ; **déplacement** d'un rendez-vous vers un nouvel
  horaire libre ; création d'un patient **sans rendez-vous**.
- **📥 Messages :** les questions escaladées par l'assistant.
  - **Questions médicales :** attribuez-les à un médecin. L'accueil ne peut pas y répondre.
  - **Questions pratiques et demandes de parler à quelqu'un :** répondez directement. La réponse
    arrive dans les Messages du patient, avec un SMS.
  - Les tickets en retard (plus d'un jour ouvré) sont mis en évidence.
- **💬 Conversations :** lisez n'importe quel échange, pour comprendre ce que le patient a demandé.
- **📱 SMS envoyés :** tous les SMS simulés. Les codes de vérification sont masqués.
- **🌴 Absences :** déclarez l'absence d'un médecin. Ces créneaux ne peuvent plus être réservés.

### Médecin
- **🏠 Tableau de bord** et **📅 Agenda :** votre propre agenda.
- **📥 Messages :** les questions médicales qui vous sont attribuées. Votre réponse arrive dans
  l'espace du patient, avec un SMS.
- **🌴 Absences :** déclarez vos absences.

### Administrateur
Tout ce qui précède, plus :
- **👥 Comptes du personnel :** créer des comptes, les désactiver ou les réactiver, et définir un
  nouveau mot de passe (ce qui débloque aussi un compte bloqué).
- **⚙️ Paramètres du centre :** modifier le fichier `clinic.yaml` : horaires, jours fériés, médecins,
  tarifs, durées et règles de réservation. Il est vérifié avant d'être appliqué, la version
  précédente est gardée en sauvegarde, et les réponses de l'assistant changent immédiatement.
- **📊 Statistiques :** messages par intention et par langue, escalades, réservations, absences.
- **🔎 Journal d'audit :** qui a fait quoi et quand (connexions, réservations, reports, annulations,
  réponses, modifications des paramètres).
- **🧪 Données de démo :** réinitialiser la base de démonstration fictive.

---

## Questions fréquentes

**L'assistant ne m'a pas compris.** Reformulez en une phrase courte, ou utilisez les boutons sous le
chat. Après deux incompréhensions, il propose de vous passer une personne.

**J'ai écrit en arabizi et il a répondu en français.** Il répond dans la langue de votre dernier
message. Les réponses courtes comme « ok » ou « 1 » gardent la langue de la conversation.

**Mes données sont-elles protégées ?** C'est un prototype avec des données fictives. Rien n'est
envoyé en dehors de l'ordinateur sur lequel il tourne. N'y saisissez pas de vraies informations
médicales.
