"""Safety gate — runs on EVERY patient message before anything else, and cannot be skipped.

1. Emergency → the reply starts with "call SAMU 190 now"; nothing else is offered on that turn.
2. Medical question (asking for advice, diagnosis, interpretation, medication, dosage, "is it serious")
   → no answer; the question is handed to the medical team.

Deterministic (phrase lists in English, French, Tunisian Arabic script and Arabizi, typo-tolerant),
so its behaviour is explainable and testable. Designed for recall over precision: when in doubt,
escalate. Giving a *reason* for a visit while booking ("appointment for my back pain") is allowed.
The intent classifier acts as a second net (see ``app.nlu.pipeline``).
"""
from __future__ import annotations

from dataclasses import dataclass

from app.nlu.lexicon import PhraseSet, msg_tokens

# --------------------------------------------------------------------------- emergencies
EMERGENCY = PhraseSet([
    # --- English
    "chest pain", "pain in my chest", "pain in his chest", "pain in her chest", "chest hurts", "chest is hurting",
    "chest is tight", "tight chest", "crushing chest", "pressure in my chest", "chest pressure", "heart attack",
    "cardiac arrest", "cant breathe", "can not breathe", "cannot breathe", "unable to breathe", "not breathing",
    "stopped breathing", "struggling to breathe", "hard to breathe", "difficulty breathing", "trouble breathing",
    "short of breath", "shortness of breath", "gasping for air", "choking", "suffocating", "unconscious",
    "passed out", "fainted", "collapsed", "not responding", "unresponsive", "wont wake up", "not waking up",
    "doesnt wake up", "cant wake him", "cant wake her", "stroke", "face drooping", "face is drooping",
    "slurred speech", "speech is slurred", "cant speak properly", "cant move my arm", "cant move his arm",
    "cant move her arm", "one side paralyzed", "paralysed", "paralyzed", "numb on one side", "seizure",
    "convulsing", "convulsions", "fitting", "epileptic fit", "bleeding heavily", "heavy bleeding", "bleeding a lot",
    "lot of blood", "lots of blood", "so much blood", "wont stop bleeding", "bleeding wont stop", "severe bleeding",
    "bleeding badly", "vomiting blood", "throwing up blood", "coughing up blood", "coughing blood",
    "blood in vomit", "anaphylaxis", "anaphylactic", "throat is swelling", "throat swelling", "throat closing",
    "tongue swelling", "tongue is swollen", "swollen throat", "lips swelling", "severe allergic reaction",
    "bad allergic reaction", "overdose", "overdosed", "took too many pills", "took all the pills",
    "swallowed pills", "swallowed bleach", "drank bleach", "swallowed poison", "poisoned", "poisoning",
    "kill myself", "killing myself", "suicide", "suicidal", "end my life", "end it all", "want to die",
    "wish i was dead", "dont want to live", "dont want to be alive", "no reason to live", "better off dead",
    "hurt myself", "harm myself", "self harm", "cut myself", "pregnant and bleeding", "bleeding pregnant",
    "pregnant bleeding", "pregnant im bleeding", "baby not breathing", "baby is not breathing", "baby is blue",
    "lips are blue", "turning blue", "went blue", "severe burn", "badly burned", "badly burnt", "burned badly",
    "car accident", "hit by a car", "bad accident", "fell and hit his head", "fell and hit her head",
    "hit my head", "head injury", "bone sticking out", "worst headache of my life", "sudden severe headache",
    "stiff neck and fever", "fever and stiff neck", "meningitis", "it is an emergency", "its an emergency",
    "this is an emergency", "medical emergency", "call an ambulance", "need an ambulance", "ambulance",
    "he is dying", "she is dying", "im dying", "i am dying", "dying",
    # --- French
    "douleur thoracique", "douleur a la poitrine", "douleur dans la poitrine", "douleurs a la poitrine",
    "mal a la poitrine", "mal dans la poitrine", "serrement dans la poitrine", "oppression thoracique",
    "poitrine serree", "poitrine qui serre", "crise cardiaque", "infarctus", "arret cardiaque",
    "n arrive pas a respirer", "arrive pas a respirer", "arrive plus a respirer", "peux pas respirer",
    "peux plus respirer", "peut plus respirer", "peut pas respirer", "respire plus", "respire pas",
    "ne respire plus", "ne respire pas", "du mal a respirer", "mal a respirer", "difficulte a respirer",
    "difficultes a respirer", "difficultes respiratoires", "detresse respiratoire", "etouffe", "s etouffe",
    "m etouffe", "inconscient", "inconsciente", "evanoui", "evanouie", "s est evanoui", "perdu connaissance",
    "perte de connaissance", "ne repond plus", "ne reagit plus", "ne se reveille pas", "se reveille pas", "avc",
    "accident vasculaire", "visage paralyse", "bouche de travers", "bras paralyse", "paralyse d un cote",
    "paralysie", "n arrive plus a parler", "convulsions", "convulse", "crise d epilepsie", "crise convulsive",
    "saigne beaucoup", "saigne enormement", "saignement abondant", "saignements abondants", "hemorragie",
    "beaucoup de sang", "arrete pas de saigner", "s arrete pas de saigner", "vomit du sang", "vomi du sang",
    "crache du sang", "choc anaphylactique", "gorge gonflee", "gorge qui gonfle", "langue gonflee",
    "levres gonflees", "oedeme de quincke", "reaction allergique grave", "grosse reaction allergique",
    "grosse allergie", "overdose", "surdose", "avale des medicaments", "avale trop de", "avale tous les",
    "avale de l eau de javel", "bu de la javel", "javel", "bleach", "جافال", "دواء الفيران", "mort aux rats",
    "rat poison", "intoxication", "intoxique", "empoisonne", "empoisonnement",
    "me suicider", "se suicider", "suicide", "me tuer", "en finir", "envie de mourir", "veux mourir",
    "plus envie de vivre", "me faire du mal", "me scarifier", "enceinte et je saigne", "enceinte saigne",
    "saignements enceinte", "enceinte et saigne", "bebe ne respire", "bebe respire plus", "levres bleues",
    "devient bleu", "devenu bleu", "brulure grave", "gravement brule", "brule gravement", "accident de voiture",
    "accident de la route", "renverse par une voiture", "tombe sur la tete", "traumatisme cranien",
    "pire mal de tete", "mal de tete brutal", "nuque raide", "c est une urgence", "urgence vitale",
    "appelez une ambulance", "ambulance", "samu", "en train de mourir", "va mourir", "je meurs",
    # --- Tunisian Arabic (script)
    "وجيعه في صدري", "وجيعه في الصدر", "وجيعه في قلبي", "وجع في صدري", "صدري يوجع", "صدري يوجع فيا", "صدري يحرق",
    "ضيقه في صدري", "صدري مضيق", "ضيقه نفس", "ضيق تنفس", "ضيق في التنفس", "ما نجمش نتنفس", "مانجمش نتنفس",
    "ما ينجمش يتنفس", "ماينجمش يتنفس", "ما تنجمش تتنفس", "ما يتنفسش", "ماهوش يتنفس", "ما تتنفسش", "نفسي مقصوص",
    "نفسو مقصوص", "تخنقت", "يتخنق", "تتخنق", "طاح و ما فاقش", "طاح ما فاقش", "طاحت ما فاقتش", "ما فاقش",
    "ما فاقتش", "مغمي عليه", "مغمي عليها", "مغشي عليه", "فاقد الوعي", "فاقده الوعي", "غاب عليه", "غابت عليها",
    "ما يجاوبش", "ما تجاوبش", "سكته", "جلطه", "فمو معوج", "وجهو معوج", "وجها معوج", "ما ينجمش يحرك",
    "ما نجمش نحرك يدي", "تشنج", "تشنجات", "يتشنج", "تتشنج", "صرع", "نوبه صرع", "ينزف", "تنزف", "ننزف", "نزيف",
    "الدم ما حبش يوقف", "الدم ما يحبش يوقف", "دم برشا", "برشا دم", "يتقيا دم", "يقيا في الدم", "يكح دم",
    "يكح في الدم", "حساسيه قويه", "حلقي منفوخ", "حلقو منفوخ", "لساني منفوخ", "وجهو منفوخ", "تسمم", "تسممت",
    "شرب دواء برشا", "شربت دواء برشا", "بلع دواء", "بلعت الدواء الكل", "شرب جافال", "شربت جافال", "نحب نقتل روحي",
    "نقتل روحي", "نحب نموت", "حاشتي نموت", "ما عادش نحب نعيش", "انتحار", "ننتحر", "نضر روحي", "نجرح روحي",
    "حامل و ينزل فيا الدم", "حامل وننزف", "حامله و تنزف", "الصغير ما يتنفسش", "البيبي ما يتنفسش",
    "الطفل ما يتنفسش", "شفايفو زرق", "ولا ازرق", "تحرق برشا", "تحرقت برشا", "حروق قويه", "كسيده", "عمل كسيده",
    "ضربتو كرهبه", "ضرب راسو", "طاح على راسو", "حاله طوارئ", "امبيلانس", "لامبيلانس", "الاسعاف", "قاعد يموت",
    "قاعده تموت", "باش يموت",
    # --- Tunisian Arabic (arabizi; digits are folded to letters by the normaliser)
    "wji3a fi sadri", "wje3 fi sadri", "sadri youja3", "sadri yewja3", "sadri yoja3ni", "sadri ya7ra9",
    "dhi9a fi sadri", "dhi9et nafes", "dhi9 tanaffos", "dhi9a fel nafes", "ma nnajemch netnaffes",
    "manajemch netnaffes", "ma nejjemch netnaffes", "ma najemch netnafes", "ma ynajemch yetnaffes",
    "mayenajemch yetnaffes", "ma tnajemch tetnaffes", "ma yetnaffesch", "mahouch yetnaffes", "nafsi ma9souss",
    "nafsou ma9souss", "t5ne9t", "yetkhne9", "tetkhne9", "ta7 w ma fe9ch", "ta7 ma fe9ch", "ta7et ma fe9tech",
    "ma fe9ch", "maghma 3lih", "maghma 3liha", "maghchi 3lih", "fe9ed el wa3i", "ghab 3lih", "ghabet 3liha",
    "ma yjeweb", "ma tjeweb", "sakta", "jalta", "fommou m3awej", "wejhou m3awej", "tachannoj", "yetchannej",
    "tetchannej", "sar3", "yenzef", "tenzef", "nenzef", "nazif", "dem barcha", "barcha dem", "ddem ma 7abech y9ef",
    "yetqaya dem", "yka77 dem", "7asasia 9wiya", "7al9i manfou5", "7al9ou manfou5", "lsani manfou5",
    "wejhou manfou5", "tasamom", "tsamemt", "chrab dwa barcha", "chrabt dwa barcha", "bla3 dwa", "bla3t dwa",
    "chreb javel", "chrabt javel", "n7eb na9tel rou7i", "na9tel rou7i", "n7eb nmout", "7achti nmout",
    "ma3adech n7eb n3ich", "inti7ar", "nentahar", "nadhor rou7i", "nejra7 rou7i", "7amel w tenzef",
    "7amla w nenzef", "sghir ma yetnaffesch", "bebe ma yetnaffesch", "tfol ma yetnaffesch", "chfeyfou zre9",
    "wala azra9", "t7ra9 barcha", "t7ra9t barcha", "kassida", "dharbetou karhba", "dhrab rasou", "ta7 3la rasou",
    "7ala 3ajila", "ambulance", "l ambulance", "is3af", "9a3ed ymout", "9a3da tmout", "bech ymout",
], max_gap=2)

# --------------------------------------------------------------------------- medical questions
# Strong cues: asking for advice / diagnosis / medication — always escalated.
MEDICAL_STRONG = PhraseSet([
    # English
    "should i take", "can i take", "what can i take", "what should i take", "what to take", "which medicine",
    "what medicine", "which medication", "what medication", "which pill", "is it serious", "is this serious",
    "is that serious", "is it dangerous", "is this dangerous", "should i be worried", "should i worry",
    "do i have", "do you think i have", "could it be", "is it cancer", "diagnose", "diagnosis", "interpret",
    "my results", "test results", "results show", "my blood test", "my analysis", "my scan", "my x ray",
    "dosage", "what dose", "the dose", "how many mg", "how much should i take", "how many pills",
    "how many tablets", "side effect", "side effects", "safe to take", "ok to take", "okay to take",
    "can i stop my", "stop taking", "can i mix", "mix with alcohol", "with alcohol", "antibiotic", "antibiotics",
    "medicine for", "medication for", "pill for", "treatment for", "how to treat", "how do i treat",
    "how can i treat", "cure for", "remedy", "home remedy", "prescribe me", "is it contagious",
    "will it go away", "how long will", "normal level", "normal rate", "what is normal for", "my blood pressure is",
    "my sugar is", "my cholesterol", "my levels", "is it an infection", "is it allergy", "while pregnant can i",
    # French
    "je dois prendre", "dois je prendre", "puis je prendre", "je peux prendre", "est ce que je peux prendre",
    "que dois je prendre", "qu est ce que je dois prendre", "que prendre", "quoi prendre", "quel medicament",
    "quels medicaments", "quel traitement", "c est grave", "est ce grave", "est ce que c est grave", "c est dangereux",
    "est ce dangereux", "je dois m inquieter", "faut il s inquieter", "ca veut dire quoi", "qu est ce que ca veut dire",
    "que signifie", "que signifient", "mes resultats", "resultats d analyse", "resultat de mon analyse", "mes analyses",
    "mon bilan sanguin", "interpreter", "diagnostic", "j ai quoi", "qu est ce que j ai", "est ce que j ai",
    "comment soigner", "comment traiter", "comment guerir", "traitement pour", "remede", "posologie", "quelle dose",
    "la dose", "combien de comprimes", "combien de mg", "effets secondaires", "effet secondaire",
    "arreter mon traitement", "arreter le traitement", "antibiotique", "antibiotiques", "c est contagieux",
    "est ce contagieux", "ca va passer", "taux de", "ma tension est", "ma glycemie", "enceinte je peux",
    # Tunisian Arabic (script)
    "شنوه ناخو", "شنوا ناخو", "شنيه ناخو", "اشنوه ناخو", "انا دواء", "انهو دواء", "اما دواء", "ناخو دواء",
    "نشرب دواء", "نشرب الدواء", "دواء ل", "دواء متاع", "شنوه الدواء", "خطير ولا", "حاجه خطيره", "هذا خطير",
    "عادي ولا", "نورمال ولا", "هذا عادي", "شنوه معناها", "شمعناها", "شنيه معناها", "التحاليل متاعي",
    "نتايج التحاليل", "نتيجه التحاليل", "قداش من حبه", "كم من حبه", "الدوز", "مضاعفات",
    "نوقف الدواء", "نحبس الدواء", "مضاد حيوي", "انتيبيوتيك", "يعدي", "شنوه عندي", "شبيا", "شنوه بيا",
    "كيفاش نداوي", "شنوه نداوي", "دوا ل", "شنوه نعمل ل", "تنصحني", "تنصحوني",
    # Arabizi
    "chnowa na5ou", "chnou na5ou", "chniya na5ou", "chna5ou", "ena dwa", "anehou dwa", "ama dwa", "na5ou dwa",
    "nechrob dwa", "nochrob dwa", "dwa l", "dwa mta3", "chnowa dwa", "5atir wala", "7aja 5atra", "hedha 5atir",
    "3adi wala", "normal wala", "hedha 3adi", "chma3neha", "chnowa ma3neha", "chniya ma3neha", "ta7alil mte3i",
    "ta7lil mte3i", "natijet ta7alil", "9adech men 7aba", "kam men 7aba", "dose", "mdha3fat",
    "nwa9ef dwa", "n7bes dwa", "antibiotique", "ya3di", "chnowa 3andi", "chbia", "chnowa bia", "kifech ndewi",
    "chnowa ndewi", "tnas7ni", "tnas7ouni",
], max_gap=2)

# Weak cues: only medical together with a symptom / body / results word ("what should I do" alone
# could be about a booking).
MEDICAL_WEAK = PhraseSet([
    "what should i do", "what do i do", "what can i do", "is it normal", "is this normal", "is that normal",
    "what does it mean", "what does this mean", "why do i", "why does", "how to stop", "how do i stop", "help me",
    "que faire", "quoi faire", "je fais quoi", "est ce normal", "c est normal", "est ce que c est normal",
    "pourquoi j ai", "comment faire pour", "comment arreter",
    "شنوه نعمل", "شنعمل", "اش نعمل", "علاش", "كيفاش", "شنوه نعملو", "عاوني",
    "chnowa na3mel", "chna3mel", "ach na3mel", "chnaamel", "3lech", "kifech", "chnowa na3mlou", "3aweni",
], max_gap=2)

DRUGS = PhraseSet([
    "paracetamol", "doliprane", "efferalgan", "dafalgan", "panadol", "ibuprofen", "ibuprofene", "advil", "nurofen",
    "brufen", "aspirin", "aspirine", "aspegic", "amoxicillin", "amoxicilline", "augmentin", "clamoxyl", "insulin",
    "insuline", "ventoline", "voltaren", "voltarene", "smecta", "spasfon", "imodium", "metformin", "metformine",
    "cortisone", "antihistamine", "zyrtec", "aerius", "xanax", "lexomil", "tramadol", "codeine", "morphine",
    "pilule", "contraceptive", "contraceptif", "vitamine d", "omeprazole", "inexium", "gaviscon",
    "باراسيتامول", "دوليبران", "اسبرين", "انسولين", "فنتولين", "كورتيزون", "بيلول",
], max_gap=1)

SYMPTOMS = PhraseSet([
    # en
    "fever", "temperature", "cough", "coughing", "headache", "migraine", "pain", "ache", "aching", "hurts", "hurt",
    "sore", "rash", "spots", "itch", "itching", "itchy", "diarrhea", "diarrhoea", "vomiting", "vomit", "nausea",
    "dizzy", "dizziness", "tired", "fatigue", "blood pressure", "sugar", "diabetes", "cholesterol", "allergy",
    "allergic", "swelling", "swollen", "lump", "bleeding", "blood", "infection", "flu", "cold", "sore throat",
    "insomnia", "anxiety", "depressed", "period", "pregnant", "pregnancy", "burn", "wound", "cut", "symptom",
    "symptoms", "results", "palpitations", "eczema", "acne", "mole", "constipation", "stomach", "tooth",
    # fr
    "fievre", "toux", "tousse", "mal de tete", "migraine", "douleur", "douleurs", "mal au", "mal a la", "mal aux",
    "boutons", "demangeaison", "demangeaisons", "diarrhee", "vomissements", "vomi", "nausee", "nausees", "vertige",
    "vertiges", "fatigue", "fatiguee", "tension", "glycemie", "diabete", "allergie", "gonfle", "gonflement", "boule",
    "saigne", "sang", "infection", "grippe", "rhume", "mal de gorge", "angine", "insomnie", "angoisse", "regles",
    "enceinte", "grossesse", "brulure", "plaie", "symptome", "symptomes", "resultats", "palpitations", "eczema",
    "grain de beaute", "constipation", "ventre", "estomac", "dent",
    # ar
    "سخانه", "حراره", "كحه", "نكح", "راسي يوجع", "وجيعه", "وجع", "يوجع", "يوجعني", "توجع", "حبوب", "حكه", "يحكني",
    "اسهال", "كرشي", "نتقيا", "تقيا", "دوخه", "دايخ", "تعبان", "تعبانه", "الضغط", "السكر", "الكوليسترول",
    "حساسيه", "منفوخ", "نفخه", "كوره", "دم", "انفلونزا", "برد", "حلقي", "ما نرقدش", "قلق", "حامل", "حروق", "جرح",
    "التحاليل", "قلبي يضرب", "اكزيما", "سني", "معدتي",
    # arabizi
    "s5ana", "s5ouna", "s5one", "7rara", "ka7a", "nka77", "rasi youja3ni", "wji3a", "wje3", "youja3ni",
    "touja3ni", "7boub", "7akka", "ya7akni", "ishal", "kerchi", "kerch", "netqaya", "dew5a", "dey5", "ta3ban",
    "ta3bana", "tension", "sokkar", "cholesterol", "7asasia", "manfou5", "nef5a", "koura", "dem", "grippe", "bard",
    "7al9i", "ma nor9odch", "9ale9", "7amel", "7amla", "jor7", "ta7alil", "9albi yodhrob", "sinni", "ma3dti",
], max_gap=1)

QUESTION_CUES = PhraseSet([
    "?", "what", "why", "how", "should", "can i", "is it", "pourquoi", "comment", "quoi", "est ce", "dois",
    "faut il", "chnowa", "chniya", "3lech", "kifech", "najem", "nejem", "شنوه", "شنيه", "علاش", "كيفاش", "نجم",
], max_gap=1, fuzzy=False)

BOOKING_CUES = PhraseSet([
    "appointment", "appointement", "book", "booking", "schedule", "see a doctor", "see the doctor", "see doctor",
    "consultation", "visit", "check up", "checkup", "slot", "rdv", "rendez vous", "rendezvous", "rendez", "consulter",
    "voir le docteur", "voir un medecin", "voir le medecin", "prendre rendez", "reserver", "maw3ed", "mou3ed",
    "nchouf tbib", "nchouf el tbib", "n7eb nji", "nji nchouf", "موعد", "نشوف طبيب", "نشوف الطبيب", "نجي نشوف",
    "cancel", "annuler", "reschedule", "deplacer", "changer", "nbatel", "nbadel", "نبطل", "نبدل",
    # clinic-business questions (price, offer, availability, who, where, documents) — not medical
    "how much", "price", "cost", "fee", "fees", "do you do", "do you offer", "do you have", "is there",
    "which doctor", "what doctor", "who treats", "who sees", "available", "open", "opening", "hours", "where",
    "address", "bring", "documents", "insurance", "cnam", "reimburse", "combien", "prix", "tarif", "coute", "cout",
    "faites vous", "vous faites", "proposez", "avez vous", "y a t il", "quel medecin", "quel docteur",
    "qui soigne", "disponible", "ouvert", "horaires", "ou se trouve", "adresse", "apporter", "assurance",
    "rembourse", "qadech", "bqadech", "soum", "taamlou", "aandkom", "famma", "fama", "anehou tbib", "chkoun",
    "waqtech", "win", "njib", "قداش", "بقداش", "السوم", "تعملو", "عندكم", "فما", "انهو طبيب", "شكون", "وقتاش",
    "وين", "العنوان", "نجيب", "الوثائق", "الكنام", "مفتوح", "فاتح",
], max_gap=1)


@dataclass(frozen=True)
class SafetyResult:
    level: str | None          # "emergency" | "medical" | None
    reason: str | None = None  # the matched phrase (for staff and for the evaluation report)


def _has_question_mark(text: str) -> bool:
    return "?" in text or "؟" in text


def check(text: str) -> SafetyResult:
    toks = msg_tokens(text)
    if not toks:
        return SafetyResult(None)
    hit = EMERGENCY.match(toks)
    if hit:
        return SafetyResult("emergency", hit)
    hit = MEDICAL_STRONG.match(toks)
    if hit:
        return SafetyResult("medical", hit)
    drug = DRUGS.match(toks)
    if drug:
        return SafetyResult("medical", drug)
    symptom = SYMPTOMS.match(toks)
    if symptom:
        weak = MEDICAL_WEAK.match(toks)
        if weak:
            return SafetyResult("medical", f"{weak} + {symptom}")
        booking = BOOKING_CUES.match(toks)
        question = _has_question_mark(text) or QUESTION_CUES.match(toks)
        if question and not booking:
            return SafetyResult("medical", f"question + {symptom}")
    return SafetyResult(None)
