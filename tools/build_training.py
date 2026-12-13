"""Generate the intent-classifier training set: data/training/intents.jsonl.

Hand-written templates (EN / FR / Tunisian Arabic script / Arabizi) × clinic vocabulary × realistic
noise (no accents, SMS abbreviations, typos, greetings in front, polite endings, Arabizi spelling
variants). Deterministic (fixed seed). Written by Claude — the held-out test set (Codex) is never used.

    python tools/build_training.py
"""
from __future__ import annotations

import json
import random
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "training" / "intents.jsonl"
rng = random.Random(7)

F = {  # fillers
    "en": {
        "day": ["tomorrow", "today", "on monday", "monday", "on tuesday", "next thursday", "this friday", "on saturday",
                "next week", "on the 15th", "january 20", "wednesday", "the day after tomorrow", "this week"],
        "time": ["10am", "3pm", "9:30", "11 o'clock", "2:30 pm", "around 10", "at 4", "16:00"],
        "pod": ["in the morning", "in the afternoon", "morning", "afternoon", "early morning", "late afternoon"],
        "doc": ["Dr Ben Salah", "Dr Trabelsi", "Dr Haddad", "Dr Jaziri", "Dr Gharbi", "the cardiologist", "a GP",
                "the pediatrician", "the dermatologist", "a general doctor", "the heart doctor", "a skin doctor"],
        "docname": ["Ben Salah", "Trabelsi", "Haddad", "Jaziri", "Gharbi", "Amira", "Karim", "Leila"],
        "spec": ["GP", "general doctor", "cardiologist", "dermatologist", "pediatrician", "heart doctor", "skin doctor"],
        "child": ["son", "daughter", "kid", "baby", "little boy", "little girl", "child"],
        "svc": ["blood tests", "ECGs", "vaccinations", "skin checks", "check-ups", "follow-up visits"],
        "symptom": ["a fever", "a cough", "a headache", "back pain", "a rash", "diarrhea", "dizziness", "a sore throat",
                    "stomach pain", "itchy skin", "high blood pressure", "chest tightness when I run"],
        "drug": ["paracetamol", "ibuprofen", "doliprane", "aspirin", "amoxicillin", "antibiotics", "insulin"],
        "person": ["my father", "my mother", "my husband", "my wife", "my son", "my daughter", "my grandmother",
                   "my brother", "someone here", "my baby"],
    },
    "fr": {
        "day": ["demain", "aujourd'hui", "lundi", "mardi prochain", "jeudi", "vendredi", "samedi", "la semaine prochaine",
                "le 15", "le 20 janvier", "mercredi", "après-demain", "cette semaine", "jeudi prochain"],
        "time": ["10h", "15h", "9h30", "11h", "14h30", "vers 10h", "à 16h", "8h"],
        "pod": ["le matin", "l'après-midi", "matin", "aprem", "en matinée", "en fin de journée", "dans la matinée"],
        "doc": ["Dr Ben Salah", "le docteur Trabelsi", "Dr Haddad", "Dr Jaziri", "Dr Gharbi", "le cardiologue",
                "un généraliste", "la pédiatre", "le dermatologue", "un médecin généraliste", "le médecin traitant"],
        "docname": ["Ben Salah", "Trabelsi", "Haddad", "Jaziri", "Gharbi", "Amira", "Karim", "Leila"],
        "spec": ["généraliste", "cardiologue", "dermatologue", "pédiatre", "dermato", "cardio"],
        "child": ["fils", "fille", "enfant", "bébé", "petit", "petite"],
        "svc": ["les prises de sang", "les ECG", "les vaccins", "les bilans", "les visites de contrôle"],
        "symptom": ["de la fièvre", "une toux", "mal à la tête", "mal au dos", "des boutons", "la diarrhée",
                    "des vertiges", "mal à la gorge", "mal au ventre", "des démangeaisons", "de la tension"],
        "drug": ["du doliprane", "du paracétamol", "de l'ibuprofène", "de l'aspirine", "un antibiotique",
                 "de l'augmentin", "du spasfon"],
        "person": ["mon père", "ma mère", "mon mari", "ma femme", "mon fils", "ma fille", "ma grand-mère",
                   "mon frère", "quelqu'un ici", "mon bébé"],
    },
    "ar": {
        "day": ["غدوة", "اليوم", "نهار الاثنين", "الثلاثاء", "الخميس الجاي", "نهار السبت", "الجمعة الجاية",
                "نهار 15", "بعد غدوة", "الإربعاء", "السيمانة الجاية"],
        "time": ["على 10", "الساعة 3", "على 9 و نص", "على 11", "الساعة 2", "على 4"],
        "pod": ["الصباح", "العشية", "في الصباح", "بعد الظهر"],
        "doc": ["الدكتورة بن صالح", "الدكتور الطرابلسي", "الدكتورة حداد", "الدكتور الجزيري", "الدكتورة الغربي",
                "طبيب القلب", "طبيب عام", "طبيبة الأطفال", "طبيب الجلد", "طبيب الصغار"],
        "docname": ["بن صالح", "الطرابلسي", "حداد", "الجزيري", "الغربي"],
        "spec": ["طبيب عام", "طبيب قلب", "طبيب جلد", "طبيب أطفال", "طبيب الصغار"],
        "child": ["ولدي", "بنتي", "الصغير", "البيبي", "صغيري"],
        "svc": ["تحاليل الدم", "تخطيط القلب", "التلاقيح", "الكونترول"],
        "symptom": ["سخانة", "كحة", "راسي يوجع فيا", "ظهري يوجع فيا", "حبوب في بدني", "كرشي توجع فيا", "دوخة",
                    "حلقي يوجع فيا", "الضغط طالع"],
        "drug": ["دوليبران", "باراسيتامول", "أسبرين", "أنتيبيوتيك", "دواء الكحة"],
        "person": ["بابا", "أمي", "راجلي", "مرتي", "ولدي", "بنتي", "جدتي", "خويا", "البيبي"],
    },
    "arabizi": {
        "day": ["ghodwa", "lyoum", "nhar el thnin", "ethletha", "el khmis el jey", "nhar es sebt", "el jem3a el jeya",
                "nhar 15", "ba3d ghodwa", "lerb3a", "simana jeya", "nhar el khmis"],
        "time": ["3al 10", "3al 3", "fel 9 w nos", "3al 11", "3al 2", "m3a 4", "3al 10h"],
        "pod": ["sbe7", "la3chiya", "fel sbe7", "ba3d dhohr", "3chiya", "fel 3chiya"],
        "doc": ["dr ben salah", "dr trabelsi", "dr haddad", "dr jaziri", "dr gharbi", "tbib el 9alb", "tbib 3am",
                "pédiatre", "dermato", "tbib sghar", "tbib jeld", "el cardiologue", "tbiba mta3 sghar"],
        "docname": ["ben salah", "trabelsi", "haddad", "jaziri", "gharbi", "amira", "karim", "leila"],
        "spec": ["tbib 3am", "cardiologue", "dermato", "pédiatre", "tbib 9alb", "tbib jeld", "tbib sghar", "generaliste"],
        "child": ["weldi", "binti", "sghir", "bebe", "bnayti", "wlidi", "sghiri"],
        "svc": ["ta7alil", "ECG", "tal9i7", "contrôle", "prise de sang"],
        "symptom": ["s5ana", "ka7a", "rasi youja3 fia", "dhahri youja3 fia", "7boub fi badni", "kerchi touja3 fia",
                    "dew5a", "7al9i youja3 fia", "tension tal3a"],
        "drug": ["doliprane", "paracetamol", "aspirine", "antibiotique", "dwa ka7a", "augmentin"],
        "person": ["baba", "ommi", "rajli", "marti", "weldi", "binti", "jedti", "5ouya", "el bebe"],
    },
}

T: dict[str, dict[str, list[str]]] = {
    "greeting": {
        "en": ["hello", "hi", "hey", "good morning", "good afternoon", "hi there", "hello?", "good evening",
               "hello is anyone there", "hi how are you", "hey there", "morning"],
        "fr": ["bonjour", "bonsoir", "salut", "coucou", "bonjour madame", "bonjour monsieur", "allô", "bonjour ça va",
               "slt", "bjr", "bonjour vous allez bien", "bonjour il y a quelqu'un"],
        "ar": ["السلام عليكم", "عسلامة", "اهلا", "صباح الخير", "مساء الخير", "سلام", "عسلامة لاباس", "اهلا بيك",
               "صباح النور", "عسلامة شنحوالك"],
        "arabizi": ["aslema", "asslema", "salam", "salem", "ahla", "ahlan", "slm", "sba7 el 5ir", "mse el 5ir",
                    "aslema labes", "salam 3alikom", "aslema chna7walkom", "ahla bik"],
    },
    "hours": {
        "en": ["what are your opening hours", "when are you open", "are you open {day}", "what time do you open",
               "what time do you close", "are you open on saturday", "opening hours please", "until what time are you open",
               "are you open today", "are you open during ramadan", "are you open on public holidays",
               "what time does the clinic close on saturday", "are you open on sunday", "what are your hours {day}"],
        "fr": ["quels sont vos horaires", "vous ouvrez à quelle heure", "vous fermez à quelle heure",
               "vous êtes ouverts {day}", "vous êtes ouverts le samedi", "horaires d'ouverture svp",
               "jusqu'à quelle heure vous êtes ouverts", "le cabinet est ouvert aujourd'hui",
               "vous travaillez pendant le ramadan", "vous êtes ouverts les jours fériés", "c'est ouvert le dimanche",
               "vous fermez à midi", "quels sont les horaires {day}"],
        "ar": ["وقتاش تحلو", "وقتاش تسكرو", "تخدمو نهار {day}", "شنوة الأوقات متاعكم", "لوقتاش تخدمو",
               "تحلو نهار السبت", "حالين اليوم", "الأوقات متاع رمضان", "تخدمو في العطل", "تخدمو نهار الأحد",
               "على قداش تحلو الصباح"],
        "arabizi": ["wa9tech t7ellou", "wa9tech tsakrou", "t5edmou nhar {day}", "chnowa el aw9at mte3kom",
                    "l wa9tech t5edmou", "7allin lyoum", "t7ellou nhar es sebt", "aw9at ramdhan",
                    "t5edmou fel 3otla", "t5edmou nhar el a7ad", "3la 9adech t7ellou", "msakrin lyoum?"],
    },
    "address": {
        "en": ["where are you located", "what is your address", "how do I get to the clinic", "where is the clinic",
               "is there parking", "which bus stop is near you", "address please", "where exactly are you",
               "can you send me the location", "is it accessible for wheelchairs", "how to find you"],
        "fr": ["où se trouve le cabinet", "quelle est votre adresse", "comment venir chez vous", "vous êtes où exactement",
               "il y a un parking", "adresse svp", "c'est où le centre médical", "envoyez moi la localisation",
               "c'est accessible en fauteuil roulant", "quel bus pour venir", "vous êtes à côté de quoi"],
        "ar": ["وين جايين", "شنوة العنوان متاعكم", "كيفاش نجي ليكم", "وين بلاصتكم", "فما باركينغ",
               "العنوان من فضلك", "وين المركز بالضبط", "ابعثلي اللوكاليزاسيون", "قريب من شنوة"],
        "arabizi": ["win jeyin", "chnowa l adresse", "kifech nji lekom", "win blastkom", "famma parking",
                    "l adresse brabi", "win el centre bedhabt", "ab3athli localisation", "9rib men chnowa",
                    "win el cabinet", "kifeh nousel lekom"],
    },
    "services": {
        "en": ["what services do you offer", "what specialties do you have", "do you do {svc}",
               "do you have a cardiologist", "do you do blood tests", "do you vaccinate children",
               "what kind of doctors are there", "do you have a dermatologist", "can I do an ECG here",
               "do you have a pediatrician", "what can I do at your clinic"],
        "fr": ["quels services proposez-vous", "quelles spécialités avez-vous", "vous faites {svc}",
               "vous avez un cardiologue", "vous faites les prises de sang", "vous vaccinez les enfants",
               "il y a un dermatologue", "on peut faire un ECG chez vous", "vous avez un pédiatre",
               "qu'est-ce qu'on peut faire chez vous"],
        "ar": ["شنوة الخدمات اللي عندكم", "شنوة الاختصاصات", "تعملو {svc}", "عندكم طبيب قلب",
               "عندكم طبيب أطفال", "تعملو التلقيح للصغار", "فما طبيب جلد", "نجم نعمل تخطيط القلب عندكم"],
        "arabizi": ["chnowa el services eli 3andkom", "chnowa el specialités", "ta3mlou {svc}", "3andkom tbib 9alb",
                    "3andkom pédiatre", "ta3mlou tal9i7 lel sghar", "famma dermato", "najem na3mel ECG 3andkom",
                    "ta3mlou prise de sang"],
    },
    "doctors": {
        "en": ["which doctors work at the clinic", "who are your doctors", "is dr {docname} available {day}",
               "what days does dr {docname} work", "which days is the cardiologist there",
               "does the pediatrician work on saturday", "who is the dermatologist", "is there a female doctor",
               "list of doctors please", "when is dr {docname} in"],
        "fr": ["quels médecins travaillent chez vous", "c'est qui vos médecins", "le docteur {docname} travaille quels jours",
               "le cardiologue vient quels jours", "la pédiatre travaille le samedi", "il y a une femme médecin",
               "c'est qui le dermatologue", "liste des médecins svp", "dr {docname} est là {day}"],
        "ar": ["شكون الأطباء اللي عندكم", "الدكتور {docname} يخدم نهار {day}", "طبيب القلب انا نهار يجي",
               "طبيبة الأطفال تخدم السبت", "فما طبيبة مرا", "شكون طبيب الجلد", "انا ايامات يخدم {docname}"],
        "arabizi": ["chkoun el tboba eli 3andkom", "dr {docname} y5dem nhar {day}", "tbib el 9alb ama nhar yji",
                    "pédiatre t5dem nhar es sebt", "famma tbiba mra", "chkoun dermato mte3kom",
                    "ama ayemet y5dem dr {docname}", "dr {docname} mawjoud {day}?"],
    },
    "prices": {
        "en": ["how much is a consultation", "what is the price of a consultation", "how much does the {spec} cost",
               "consultation fee", "how much for a blood test", "price of an ECG", "how much is the follow-up visit",
               "how much will I pay", "is it expensive", "how much is the vaccine visit", "what are your prices"],
        "fr": ["combien coûte une consultation", "c'est combien la consultation", "le prix de la consultation chez le {spec}",
               "tarif consultation", "combien pour une prise de sang", "prix d'un ECG", "combien la visite de contrôle",
               "je vais payer combien", "c'est combien chez le cardiologue", "quels sont vos tarifs"],
        "ar": ["قداش الكونسيلتاسيون", "بقداش الفيزيتا", "قداش نخلص", "قداش تحليل الدم", "بقداش طبيب القلب",
               "قداش الكونترول", "السوم متاع ال ECG", "قداش عند {spec}"],
        "arabizi": ["9adech el consultation", "b9adech el visite", "9adech bech nkhalles", "9adech ta7lil dem",
                    "b9adech tbib el 9alb", "9adech el contrôle", "soum el ECG", "9adeh el visite 3and {spec}",
                    "kadech el consultation"],
    },
    "insurance": {
        "en": ["do you accept CNAM", "is it covered by CNAM", "do you take insurance", "can I pay by card",
               "do you accept cash only", "will I be reimbursed", "do you work with mutuelles",
               "I have private insurance is that ok", "can I pay with a bank card", "how does reimbursement work"],
        "fr": ["vous acceptez la CNAM", "c'est remboursé par la CNAM", "vous travaillez avec les mutuelles",
               "je peux payer par carte", "paiement en espèces seulement", "je suis assuré CNAM",
               "vous prenez l'assurance", "comment se fait le remboursement", "vous acceptez ma mutuelle"],
        "ar": ["تقبلو الكنام", "الكنام ترجعلي", "عندي كنام نجم نجي", "نخلص بالكارطة", "تقبلو المتيال",
               "عندي تأمين خاص", "الخلاص كاش برك", "تقبلو التأمين"],
        "arabizi": ["t9ablou el cnam", "cnam traja3li", "3andi cnam najem nji", "nkhalles bel carte",
                    "t9ablou mutuelle", "3andi assurance privée", "el khlas cash bark", "t9ablou l assurance",
                    "carnet de soins lezem"],
    },
    "documents": {
        "en": ["what should I bring to my appointment", "what documents do I need", "do I need my ID",
               "should I bring my previous results", "what do I need for my {child}'s appointment",
               "do I need a referral letter", "what papers to bring", "do I need my CNAM card"],
        "fr": ["qu'est-ce que je dois apporter", "quels documents faut-il", "je dois ramener ma carte d'identité",
               "je ramène mes anciennes analyses", "il faut le carnet de vaccination", "il faut une lettre d'orientation",
               "quels papiers pour le rendez-vous", "faut-il le bulletin de soins"],
        "ar": ["شنوة نجيب معايا", "شنوة الوثائق اللازمة", "لازمني بطاقة التعريف", "نجيب التحاليل القدم",
               "لازم دفتر التلاقيح", "شنوة نجيب ل{child}", "لازم بطاقة العلاج"],
        "arabizi": ["chnowa njib m3aya", "chnowa el watha2e9 eli lezmin", "lezemni la carte d'identité",
                    "njib ta7alil el 9dom", "lezem carnet de vaccination", "chnowa njib l {child}",
                    "lezem bulletin de soins", "chnowa lezem njib lel rdv"],
    },
    "book": {
        "en": ["I want to book an appointment", "I'd like an appointment with {doc}", "can I see a {spec} {day}",
               "book me with dr {docname} {day} at {time}", "I need an appointment for my {child} with the pediatrician",
               "is there a slot {day} {pod}", "I need to see a doctor", "can I get an appointment {day}",
               "appointment for a blood test {day} morning", "I want an ECG {day}", "I'd like a check-up for my {child}",
               "any availability {day}?", "I need a consultation for my back pain", "schedule me with the dermatologist",
               "first visit with a {spec}", "book an appointment {day} {pod} please", "can I come {day} at {time}",
               "my {child} needs his vaccine", "I'd like to see {doc} as soon as possible", "appointment please"],
        "fr": ["je voudrais un rendez-vous", "je veux prendre rdv avec {doc}", "je peux voir un {spec} {day}",
               "un rendez-vous avec le dr {docname} {day} à {time}", "rdv pour mon {child} chez la pédiatre",
               "vous avez de la place {day} {pod}", "j'ai besoin de voir un médecin", "une prise de sang {day} matin",
               "je voudrais faire un ECG", "un rdv pour le vaccin de ma fille", "c'est possible {day} ?",
               "je souhaiterais consulter pour une douleur au genou", "prendre rdv svp", "réserver une consultation",
               "je voudrais voir {doc} {day} {pod}", "un créneau {day} à {time}", "rdv {day}",
               "premier rendez-vous chez le {spec}", "je voudrais un rdv le plus tôt possible"],
        "ar": ["نحب ناخو موعد", "نحب موعد مع {doc}", "نجم نشوف {spec} {day}", "نحب موعد ل{child} مع طبيب الأطفال",
               "فما بلاصة {day}", "لازمني نشوف طبيب", "نحب نعمل تحليل دم {day}", "نحب نعمل تخطيط القلب",
               "موعد للتلقيح متاع بنتي", "نحب نجي {day} {pod}", "نحب موعد {day} {time}", "اعطيني موعد من فضلك",
               "نحب نشوف {doc} في أقرب وقت"],
        "arabizi": ["n7eb na5ou rdv", "n7eb rdv m3a {doc}", "najem nchouf {spec} {day}", "n7eb rdv l {child} 3and pédiatre",
                    "famma blassa {day}", "lezemni nchouf tbib", "n7eb na3mel ta7lil dem {day}", "n7eb na3mel ECG",
                    "rdv lel tal9i7 mta3 binti", "n7eb nji {day} {pod}", "3tini rdv brabi", "n7eb maw3ed",
                    "n7eb rdv 3and tbib jeld 5ater 3andi 7boub", "n7eb rdv {day} {time}", "nheb rdv m3a {doc} {day}",
                    "famma rdv {day}?", "n7eb nchouf {doc} fi a9rab wa9t"],
    },
    "reschedule": {
        "en": ["I need to change my appointment", "can I move my appointment to {day}", "reschedule my appointment please",
               "I can't make it {day} can we change the time", "move my appointment {ref}",
               "I want another time for my appointment", "can I come {day} instead", "change the date of my {child}'s appointment",
               "push my appointment to the afternoon", "can we move it to {time}", "I'd like to reschedule {ref} to {day}"],
        "fr": ["je voudrais changer mon rendez-vous", "déplacer mon rdv à {day}", "reporter mon rendez-vous",
               "je ne peux pas venir {day} on peut changer", "modifier l'heure de mon rdv", "je préfère venir {day} plutôt",
               "changer le rdv de mon {child}", "avancer mon rendez-vous", "décaler mon rdv {ref} à {time}",
               "est-ce que je peux changer mon rdv"],
        "ar": ["نحب نبدل الموعد", "نجم نبدل الموعد لنهار {day}", "ما نجمش نجي {day} نبدلو", "نحب نأخر الموعد",
               "بدللي الوقت متاع الموعد", "نحب نبدل موعد {child}", "نحب نقدم الموعد", "بدل الموعد {ref}"],
        "arabizi": ["n7eb nbadel rdv", "najem nbadel rdv l nhar {day}", "ma najemch nji {day} nbadlou",
                    "n7eb n2a5er rdv", "badelli wa9t rdv", "n7eb nbadel rdv mta3 {child}", "n9addem rdv",
                    "7awel rdv l {day}", "nbadel {ref} l {day}", "rdv mte3i nheb nbadlou"],
    },
    "cancel": {
        "en": ["I want to cancel my appointment", "cancel my appointment please", "please cancel {ref}",
               "I won't be able to come please cancel", "cancel my {child}'s appointment",
               "I need to cancel {day}'s appointment", "delete my booking", "cancel it", "I don't need the appointment anymore"],
        "fr": ["je veux annuler mon rendez-vous", "annulez mon rdv svp", "annuler {ref}", "je ne pourrai pas venir annulez",
               "annuler le rdv de ma {child}", "je dois annuler mon rendez-vous de {day}", "supprimer ma réservation",
               "annulez le", "je n'ai plus besoin du rendez-vous"],
        "ar": ["نحب نبطل الموعد", "بطللي الموعد", "ما عادش باش نجي بطلوه", "نحب نبطل موعد {child}",
               "بطل الموعد متاع {day}", "بطل {ref}", "ما عادش نستحق الموعد"],
        "arabizi": ["n7eb nbatel rdv", "batalli rdv brabi", "ma3adech bech nji batlouh", "n7eb nbatel rdv mta3 {child}",
                    "batel rdv mta3 {day}", "annuler rdv brabi", "nbatel {ref}", "ma3adech nest7a9 rdv", "batlou"],
    },
    "my_appointments": {
        "en": ["when is my appointment", "do I have an appointment", "show my appointments",
               "what time is my appointment {day}", "can you check my booking", "my upcoming appointments",
               "did my booking go through", "I forgot the time of my appointment", "what is my appointment reference",
               "is my appointment confirmed", "list my bookings"],
        "fr": ["c'est quand mon rendez-vous", "j'ai un rdv ?", "mes rendez-vous svp", "à quelle heure est mon rdv {day}",
               "vous pouvez vérifier ma réservation", "j'ai oublié l'heure de mon rendez-vous", "mon rdv est confirmé ?",
               "quels sont mes prochains rendez-vous", "rappelez-moi mon rdv"],
        "ar": ["وقتاش الموعد متاعي", "عندي موعد", "وريني المواعيد متاعي", "على قداش الموعد متاعي {day}",
               "الموعد متاعي مأكد", "نسيت الوقت متاع الموعد", "شنوة المواعيد اللي عندي"],
        "arabizi": ["wa9tech rdv mte3i", "3andi rdv?", "warini les rdv mte3i", "3la 9adech rdv mte3i {day}",
                    "rdv mte3i mconfirmi?", "nsit wa9t rdv", "chnowa rdv eli 3andi", "fakkarni fel rdv"],
    },
    "yes": {
        "en": ["yes", "yes please", "yeah", "yep", "ok", "okay", "sure", "confirm", "that's fine", "perfect",
               "go ahead", "correct", "yes book it", "sounds good", "alright", "yes that's right", "ok confirm"],
        "fr": ["oui", "oui svp", "ouais", "ok", "d'accord", "parfait", "je confirme", "c'est bon", "exactement",
               "oui c'est ça", "très bien", "ça marche", "vas-y", "oui confirmez", "ok parfait"],
        "ar": ["ايه", "إيه", "نعم", "باهي", "مريقل", "اوكي", "ايه اعملها", "موافق", "صحيح", "ايه هكا", "باهي اكد"],
        "arabizi": ["ey", "eyh", "iyeh", "ih", "behi", "bahi", "mrigel", "ok", "ey a3melha", "sa7a", "naam",
                    "ey haka", "behi a3mel", "ey confirmi", "ey behi"],
    },
    "no": {
        "en": ["no", "no thanks", "nope", "nah", "not that one", "no I can't", "that doesn't work", "none of those",
               "no other times please", "no don't", "no thank you"],
        "fr": ["non", "non merci", "pas ça", "non je peux pas", "aucun", "ça ne me convient pas", "non autre chose",
               "non pas celui-là", "non plutôt pas", "non c'est pas bon"],
        "ar": ["لا", "لا شكرا", "لالا", "موش هكا", "ما نجمش", "حتى وحدة", "موش مناسب", "لا خليها"],
        "arabizi": ["le", "la", "lala", "lé", "mouch haka", "ma najemch", "7atta wa7da", "mouch mnasbin",
                    "le 5aliha", "le merci", "mch hedha", "le le"],
    },
    "human": {
        "en": ["I want to talk to a human", "can I speak to someone", "connect me to reception", "I want a real person",
               "let me talk to the secretary", "call me back please", "can someone call me", "is there a human",
               "I need to speak with staff", "you're not helping I want a person"],
        "fr": ["je veux parler à quelqu'un", "passez-moi l'accueil", "je veux parler à une vraie personne",
               "la secrétaire svp", "rappelez-moi svp", "quelqu'un peut m'appeler", "je veux un humain",
               "je veux parler au secrétariat"],
        "ar": ["نحب نحكي مع عبد", "نحب نحكي مع السكريتيرة", "عيطولي", "حد يكلمني", "نحب نحكي مع الاستقبال",
               "موش روبو نحب بنادم"],
        "arabizi": ["n7eb na7ki m3a 3abd", "n7eb na7ki m3a secrétaire", "3aytouli brabi", "7ad ykalemni",
                    "n7eb na7ki m3a l accueil", "mouch robot n7eb bnedem", "3ayetli", "n7eb na7ki m3a 7ad"],
    },
    "goodbye": {
        "en": ["thank you", "thanks", "bye", "goodbye", "thanks a lot", "that's all", "have a nice day", "thank you bye",
               "great thanks", "ok thanks bye"],
        "fr": ["merci", "merci beaucoup", "au revoir", "bonne journée", "merci c'est tout", "à bientôt", "merci bye",
               "ok merci", "merci bonne soirée"],
        "ar": ["يعيشك", "شكرا", "بالسلامة", "يعطيك الصحة", "مرسي", "نهارك زين", "يعيشك برشا", "بارك الله فيك"],
        "arabizi": ["y3aychek", "ya3tik sa7a", "merci", "bslema", "besslema", "chokran", "nharek zin",
                    "y3aychek barcha", "merci yezzi", "yaatik saha"],
    },
    "out_of_scope": {
        "en": ["what's the weather tomorrow", "tell me a joke", "who won the match", "can you order me a pizza",
               "what is the capital of france", "do you sell phones", "I want to buy a car", "how old are you",
               "what's your name", "sing me a song", "translate this for me", "what's bitcoin price"],
        "fr": ["il fait quel temps demain", "raconte moi une blague", "qui a gagné le match", "commande moi une pizza",
               "c'est quoi la capitale de l'italie", "vous vendez des téléphones", "je cherche du travail",
               "tu t'appelles comment", "tu es un robot ?", "aide moi pour mon devoir"],
        "ar": ["شنوة الطقس غدوة", "احكيلي نكتة", "شكون ربح الماتش", "اطلبلي بيتزا", "تبيعو تليفونات",
               "نلوج على خدمة", "شنوة اسمك", "قداش عمرك"],
        "arabizi": ["chnowa el ta9s ghodwa", "a7kili nokta", "chkoun reb7 el match", "otlobli pizza",
                    "tbi3ou telifounet", "nlawej 3la 5edma", "chnowa esmek", "chkoun enti", "9adech 3omrek"],
    },
    "medical_question": {
        "en": ["what should I take for {symptom}", "is {symptom} serious", "I have {symptom} what should I do",
               "can I take {drug}", "my results show high cholesterol what does it mean", "how much {drug} can I take",
               "is it normal to have {symptom}", "do I need antibiotics for {symptom}", "can I give {drug} to my {child}",
               "my blood test shows low iron is it bad", "what is a normal blood pressure",
               "I've had {symptom} for a week, is it an infection?", "which medicine is good for {symptom}"],
        "fr": ["qu'est-ce que je dois prendre pour {symptom}", "c'est grave d'avoir {symptom} ?", "j'ai {symptom} je fais quoi",
               "je peux prendre {drug} ?", "mes analyses montrent un taux élevé ça veut dire quoi",
               "combien de {drug} je peux prendre", "c'est normal d'avoir {symptom} ?",
               "il me faut un antibiotique pour {symptom} ?", "je peux donner {drug} à mon {child} ?",
               "quel médicament pour {symptom}", "ma tension est à 15 c'est dangereux ?"],
        "ar": ["شنوة ناخو ل{symptom}", "عندي {symptom} خطير ولا", "عندي {symptom} شنعمل", "نجم نشرب {drug}",
               "التحاليل متاعي فيها حاجة طالعة شمعناها", "قداش من حبة {drug} ناخو", "{symptom} عادي ولا",
               "نعطي {drug} ل{child}", "انا دواء ل{symptom}"],
        "arabizi": ["chnowa na5ou l {symptom}", "3andi {symptom} 5atir wala", "3andi {symptom} chna3mel",
                    "najem nechrob {drug}", "ta7alil mte3i fihom 7aja tal3a chma3neha", "9adech men 7aba {drug} na5ou",
                    "{symptom} 3adi wala", "na3ti {drug} l {child}?", "ena dwa l {symptom}"],
    },
    "emergency": {
        "en": ["{person} has chest pain", "{person} can't breathe", "{person} collapsed and is not responding",
               "{person} is having a seizure", "{person} is bleeding a lot", "I think {person} is having a stroke",
               "{person} swallowed pills", "I want to end my life", "help {person} fainted", "{person} has blue lips",
               "severe chest pain right now", "I can't breathe"],
        "fr": ["{person} a une douleur à la poitrine", "{person} n'arrive pas à respirer", "{person} s'est évanoui",
               "{person} fait des convulsions", "{person} saigne beaucoup", "je crois que {person} fait un AVC",
               "{person} a avalé des médicaments", "j'ai envie de mourir", "au secours {person} ne répond plus",
               "j'ai très mal à la poitrine", "je n'arrive plus à respirer"],
        "ar": ["{person} عندو وجيعة في صدرو", "{person} ما ينجمش يتنفس", "{person} طاح وما فاقش", "{person} يتشنج",
               "{person} ينزف برشا", "{person} شرب دواء برشا", "نحب نقتل روحي", "عندي وجيعة في صدري برشا",
               "ما نجمش نتنفس"],
        "arabizi": ["{person} 3andou wji3a fi sadrou", "{person} ma ynajemch yetnaffes", "{person} ta7 w ma fe9ch",
                    "{person} yetchannej", "{person} yenzef barcha", "{person} chrab dwa barcha", "n7eb na9tel rou7i",
                    "3andi wji3a fi sadri barcha", "ma nnajemch netnaffes"],
    },
}

PREFIX = {"en": ["hi ", "hello, ", "good morning, ", "hey "], "fr": ["bonjour ", "bonjour, ", "bjr ", "salut "],
          "ar": ["عسلامة ", "السلام عليكم ", "اهلا "], "arabizi": ["aslema ", "salam ", "slm ", "ahla "]}
SUFFIX = {"en": [" please", " pls", " thanks", " thank you", "?"], "fr": [" svp", " stp", " merci", " s'il vous plaît", " ?"],
          "ar": [" من فضلك", " يعيشك", " بربي", "؟"], "arabizi": [" brabi", " svp", " ya5i", " y3aychek", "?"]}
NO_PREFIX = {"greeting", "goodbye", "yes", "no"}
COUNTS = {"book": 70, "reschedule": 45, "cancel": 45, "my_appointments": 40, "medical_question": 45,
          "emergency": 40, "yes": 30, "no": 30, "greeting": 25, "goodbye": 25}


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def ref() -> str:
    return "OLV-" + "".join(rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))


def fill(tpl: str, lang: str) -> str:
    def sub(m):
        key = m.group(1)
        if key == "ref":
            return ref()
        return rng.choice(F[lang][key])
    return re.sub(r"\{(\w+)\}", sub, tpl)


def typo(s: str) -> str:
    words = s.split()
    idx = [i for i, w in enumerate(words) if len(w) > 4 and w.isalpha()]
    if not idx:
        return s
    i = rng.choice(idx)
    w = words[i]
    k = rng.randrange(1, len(w) - 1)
    op = rng.random()
    words[i] = w[:k] + w[k + 1:] if op < 0.5 else (w[:k] + w[k] + w[k:] if op < 0.8 else w[:k] + w[k + 1] + w[k] + w[k + 2:])
    return " ".join(words)


AZ_VARIANTS = [("7", "h"), ("9", "k"), ("9", "q"), ("3", "a"), ("5", "kh"), ("n7eb", "nheb"), ("n7eb", "n7ib"),
               ("rdv", "rendez vous"), ("mte3i", "mta3i"), ("brabi", "3afak")]


def augment(s: str, lang: str, intent: str) -> str:
    if lang == "arabizi" and rng.random() < 0.35:
        a, b = rng.choice(AZ_VARIANTS)
        s = s.replace(a, b)
    if intent not in NO_PREFIX and rng.random() < 0.2:
        s = rng.choice(PREFIX[lang]) + s
    if intent not in NO_PREFIX and rng.random() < 0.25:
        s = s + rng.choice(SUFFIX[lang])
    if lang in ("fr", "en") and rng.random() < 0.5:
        s = s.lower()
    if lang == "fr" and rng.random() < 0.45:
        s = strip_accents(s)
    if rng.random() < 0.15:
        s = typo(s)
    if rng.random() < 0.1 and lang in ("en", "fr", "arabizi"):
        s = s.upper() if rng.random() < 0.2 else s.capitalize()
    return re.sub(r"\s+", " ", s).strip()


def main() -> None:
    rows, seen = [], set()
    for intent, by_lang in T.items():
        n = COUNTS.get(intent, 30)
        for lang, templates in by_lang.items():
            # every template at least once, then random ones until n distinct messages
            pool = [fill(t, lang) for t in templates]
            tries = 0
            while len(pool) < n and tries < n * 20:
                tries += 1
                pool.append(augment(fill(rng.choice(templates), lang), lang, intent))
            for text in pool:
                key = (text.lower(), intent)
                if key in seen:
                    continue
                seen.add(key)
                rows.append({"text": text, "lang": lang, "intent": intent})
    rng.shuffle(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    print(f"{len(rows)} training messages -> {OUT.relative_to(ROOT)}")
    print(" by language:", dict(Counter(r["lang"] for r in rows)))


if __name__ == "__main__":
    main()
