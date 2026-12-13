"""Safety gate — runs on EVERY patient message before anything else, and cannot be skipped.

1. Emergency → the reply starts with "call SAMU 190 now"; nothing else is offered on that turn.
2. Medical question (advice, diagnosis, interpretation, medication, dosage, "is it serious")
   → no answer; the question is handed to the medical team.

Deterministic and explainable, in English, French, Tunisian Arabic (script) and Arabizi:

* ``EMERGENCY``  — explicit danger phrases ("chest pain", "can't breathe", "AVC", "ما نجمش نتنفس").
* ``CONCEPT_RULES`` — combinations of everyday concepts that together mean danger, so that new
  phrasings are caught: face twisted + suddenly (stroke), blood + won't stop, took + whole bottle,
  burn + large area, baby + blue, fell + not waking up, … Each rule is an AND of concept lists.
* Medical: a strong cue alone (dosage, "is it serious", side effects), a drug name, or a health topic
  (symptom, body part, test result, medicine) + a question / worry cue, unless the message is clearly
  about clinic business (booking, price, documents, hours).

Recall over precision: when in doubt, escalate. Giving a *reason* for a visit while booking
("appointment for my back pain") is not a medical question. The intent classifier is a second net
(``app.nlu.pipeline``).

History: evaluation #1 (held-out set 1) found whole categories missing (stroke signs, overdose,
suicide phrasings, large burns, falls) and over-escalation of clinic questions caused by loose typo
matching; this version was rebuilt around concepts and re-measured on a second, unseen set.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.nlu.lexicon import PhraseSet, msg_tokens

# --------------------------------------------------------------------------- explicit emergencies
EMERGENCY = PhraseSet([
    # --- English
    "chest pain", "pain in my chest", "pain in his chest", "pain in her chest", "chest hurts", "chest is hurting",
    "chest is tight", "tight chest", "crushing chest", "pressure in my chest", "chest pressure", "heart attack",
    "cardiac arrest", "cant breathe", "can not breathe", "cannot breathe", "unable to breathe", "not breathing",
    "stopped breathing", "struggling to breathe", "hard to breathe", "difficulty breathing", "trouble breathing",
    "short of breath", "shortness of breath", "gasping", "cant get air", "cant get enough air", "no air",
    "choking", "choked", "suffocating", "unconscious", "passed out", "fainted", "collapsed", "not responding",
    "unresponsive", "wont wake up", "not waking up", "doesnt wake up", "wont wake", "cant wake him",
    "cant wake her", "stroke", "face drooping", "face is drooping", "slurred speech", "speech is slurred",
    "cant speak properly", "cant move my arm", "cant move his arm", "cant move her arm", "one side paralyzed",
    "paralysed", "paralyzed", "numb on one side", "seizure", "convulsing", "convulsions", "having a fit",
    "epileptic fit", "shaking all over", "bleeding heavily", "heavy bleeding", "bleeding a lot", "lot of blood",
    "lots of blood", "so much blood", "blood everywhere", "wont stop bleeding", "bleeding wont stop",
    "severe bleeding", "bleeding badly", "blood is pouring", "pouring blood", "vomiting blood",
    "throwing up blood", "coughing up blood", "coughing blood", "blood in vomit", "anaphylaxis", "anaphylactic",
    "throat is swelling", "throat swelling", "throat closing", "tongue swelling", "tongue is swollen",
    "swollen throat", "lips swelling", "severe allergic reaction", "bad allergic reaction", "overdose",
    "overdosed", "took too many pills", "took all the pills", "took a whole bottle", "whole bottle of",
    "swallowed pills", "swallowed bleach", "drank bleach", "swallowed poison", "poisoned", "poisoning",
    "kill myself", "killing myself", "kill himself", "kill herself", "suicide", "suicidal", "end my life",
    "end it all", "ending it all", "want to die", "wish i was dead", "dont want to live", "dont want to be alive",
    "no reason to live", "better off dead", "make myself disappear", "disappear for good", "hurt myself",
    "harm myself", "self harm", "cut myself", "pregnant and bleeding", "bleeding pregnant", "pregnant bleeding",
    "pregnant im bleeding", "baby not breathing", "baby is not breathing", "baby is blue", "lips are blue",
    "turning blue", "went blue", "looks blue", "severe burn", "badly burned", "badly burnt", "burned badly",
    "boiling water", "boiling oil", "car accident", "hit by a car", "bad accident", "fell from the roof",
    "fell from", "fell and hit his head", "fell and hit her head", "hit my head", "head injury",
    "bone sticking out", "bent the wrong way", "crushed", "worst headache of my life", "sudden severe headache",
    "stiff neck and fever", "fever and stiff neck", "meningitis", "it is an emergency", "its an emergency",
    "this is an emergency", "medical emergency", "call an ambulance", "need an ambulance", "ambulance",
    "he is dying", "she is dying", "im dying", "i am dying", "dying", "hard to wake", "cant wake",
    "barely wake", "impossible to wake", "throat feels shut", "throat is shut", "throat closing up",
    "throat tightening", "throat is tight", "barely breathe", "can barely breathe", "pull air",
    "keeps soaking", "soaking through", "soaked with blood", "spurting", "pain going to his arm",
    "pain going down her arm", "pain spreading to", "cant move my legs", "cant feel my legs",
    # --- French
    "douleur thoracique", "douleur a la poitrine", "douleur dans la poitrine", "douleurs a la poitrine",
    "mal a la poitrine", "mal dans la poitrine", "serrement dans la poitrine", "oppression thoracique",
    "poitrine serree", "poitrine qui serre", "crise cardiaque", "infarctus", "arret cardiaque",
    "n arrive pas a respirer", "arrive pas a respirer", "arrive plus a respirer", "peux pas respirer",
    "peux plus respirer", "peut plus respirer", "peut pas respirer", "respire plus", "respire pas",
    "ne respire plus", "ne respire pas", "du mal a respirer", "mal a respirer", "difficulte a respirer",
    "difficultes a respirer", "difficultes respiratoires", "detresse respiratoire", "reprend pas son souffle",
    "reprend plus son souffle", "manque d air", "etouffe", "s etouffe", "m etouffe", "inconscient",
    "inconsciente", "evanoui", "evanouie", "s est evanoui", "perdu connaissance", "perte de connaissance",
    "ne repond plus", "ne reagit plus", "ne reagit pas", "ne se reveille pas", "se reveille pas",
    "se reveille plus", "avc", "accident vasculaire", "visage paralyse", "bouche de travers", "visage deforme",
    "bras paralyse", "paralyse d un cote", "paralysie", "n arrive plus a parler", "n articule plus",
    "convulsions", "convulse", "crise d epilepsie", "crise convulsive", "tremble de partout", "saigne beaucoup",
    "saigne enormement", "saignement abondant", "saignements abondants", "hemorragie", "beaucoup de sang",
    "sang partout", "arrete pas de saigner", "s arrete pas de saigner", "vomit du sang", "vomi du sang",
    "crache du sang", "choc anaphylactique", "gorge gonflee", "gorge qui gonfle", "langue gonflee",
    "langue qui gonfle", "levres gonflees", "oedeme de quincke", "reaction allergique grave",
    "grosse reaction allergique", "grosse allergie", "overdose", "surdose", "avale des medicaments",
    "avale trop de", "avale tous les", "flacon entier", "boite entiere", "toute la boite", "tout le flacon",
    "avale de l eau de javel", "bu de la javel", "javel", "bleach", "جافال", "دواء الفيران", "mort aux rats",
    "rat poison", "intoxication", "intoxique", "empoisonne", "empoisonnement", "me suicider", "se suicider",
    "suicide", "me tuer", "se tuer", "en finir", "envie de mourir", "veux mourir", "plus envie de vivre",
    "me faire du mal", "me scarifier", "enceinte et je saigne", "enceinte saigne", "saignements enceinte",
    "enceinte et saigne", "bebe ne respire", "bebe respire plus", "levres bleues", "tout bleu", "toute bleue",
    "devient bleu", "devenu bleu", "brulure grave", "gravement brule", "brule gravement", "huile bouillante",
    "eau bouillante", "accident de voiture", "accident de la route", "renverse par une voiture",
    "tombe sur la tete", "tombe du toit", "traumatisme cranien", "pire mal de tete", "mal de tete brutal",
    "nuque raide", "c est une urgence", "urgence vitale", "appelez une ambulance", "ambulance", "samu",
    "en train de mourir", "va mourir", "je meurs", "je me sens partir", "impossible a reveiller",
    "difficile a reveiller", "arrive pas a le reveiller", "arrive pas a la reveiller", "gorge serree",
    "gorge qui se serre", "gorge fermee", "le sang jaillit", "jaillit", "gicle", "imbibe de sang",
    "flot de sang", "ne sent plus ses jambes", "peux plus bouger les jambes", "douleur qui descend dans le bras",
    "produit pour deboucher", "deboucheur", "produit menager", "white spirit",
    # --- Tunisian Arabic (script)
    "وجيعه في صدري", "وجيعه في الصدر", "وجيعه في قلبي", "وجع في صدري", "صدري يوجع", "صدري يوجع فيا", "صدري يحرق",
    "ضيقه في صدري", "صدري مضيق", "ضيقه نفس", "ضيق تنفس", "ضيق في التنفس", "نفسي يضيق", "نفسو يضيق", "ما نجمش نتنفس",
    "مانجمش نتنفس", "ما ينجمش يتنفس", "ماينجمش يتنفس", "ما تنجمش تتنفس", "ما يتنفسش", "ماهوش يتنفس", "ما تتنفسش",
    "نفسي مقصوص", "نفسو مقصوص", "تخنقت", "يتخنق", "تتخنق", "طاح و ما فاقش", "طاح ما فاقش", "طاحت ما فاقتش",
    "ما فاقش", "ما فاقتش", "ما عادش يفيق", "ما عادش تفيق", "ما يفيقش", "ما تفيقش", "مغمي عليه", "مغمي عليها",
    "مغشي عليه", "فاقد الوعي", "فاقده الوعي", "غاب عليه", "غابت عليها", "ما يجاوبش", "ما تجاوبش", "سكته", "جلطه",
    "فمو معوج", "وجهو معوج", "وجها معوج", "وجهو مال", "وجها مال", "ما ينجمش يحرك", "ما نجمش نحرك يدي",
    "يدو ما عادش تتحرك", "ما عادش يحكي", "كلامو متخلط", "تشنج", "تشنجات", "يتشنج", "تتشنج", "يترعش الكل", "صرع",
    "نوبه صرع", "ينزف", "تنزف", "ننزف", "نزيف", "الدم ما حبش يوقف", "الدم ما يحبش يوقف", "ما يحبش يوقف",
    "دم برشا", "برشا دم", "الدم يخرج برشا", "يتقيا دم", "يقيا في الدم", "يكح دم", "يكح في الدم", "حساسيه قويه",
    "حلقي منفوخ", "حلقو منفوخ", "لساني منفوخ", "لساني ينفخ", "لسانو ينفخ", "وجهو منفوخ", "تسمم", "تسممت",
    "شرب دواء برشا", "شربت دواء برشا", "بلع دواء", "بلعت الدواء الكل", "الدواء الكل", "شرب جافال", "شربت جافال",
    "نحب نقتل روحي", "نقتل روحي", "يقتل روحو", "تقتل روحها", "نحب نموت", "حاشتي نموت", "ما عادش نحب نعيش",
    "انتحار", "ننتحر", "نضر روحي", "نجرح روحي", "حامل و ينزل فيا الدم", "حامل وننزف", "حامله و تنزف",
    "الصغير ما يتنفسش", "البيبي ما يتنفسش", "الطفل ما يتنفسش", "شفايفو زرق", "ولا ازرق", "ازرق", "تحرق برشا",
    "تحرقت برشا", "حروق قويه", "زيت سخون", "ماء سخون", "ماء يغلي", "كسيده", "عمل كسيده", "حادث كرهبه",
    "ضربتو كرهبه", "محصور", "ضرب راسو", "طاح على راسو", "طاح من السطح", "حاله طوارئ", "امبيلانس", "لامبيلانس",
    "الاسعاف", "قاعد يموت", "قاعده تموت", "باش يموت", "صدرو يوجعو", "صدره يوجعو", "صدرها يوجعها",
    "صدري يوجعني", "الوجيعه ماشيه لذراعه", "ماشيه لذراعو", "نفسها ولى صعيب", "نفسو ولى صعيب",
    "نفسي ولى صعيب", "ما نجمش نفيقو", "ما نجمش نفيقها",
    # --- Tunisian Arabic (arabizi; digits are folded to letters by the normaliser)
    "wji3a fi sadri", "wje3 fi sadri", "sadri youja3", "sadri yewja3", "sadri yoja3ni", "sadri ya7ra9",
    "dhi9a fi sadri", "dhi9et nafes", "dhi9 tanaffos", "dhi9a fel nafes", "nafsi yedhya9", "nafsou yedhya9",
    "ma nnajemch netnaffes", "manajemch netnaffes", "ma nejjemch netnaffes", "ma najemch netnafes",
    "ma ynajemch yetnaffes", "mayenajemch yetnaffes", "ma tnajemch tetnaffes", "ma yetnaffesch",
    "mahouch yetnaffes", "nafsi ma9souss", "nafsou ma9souss", "t5ne9t", "yetkhne9", "tetkhne9", "ta7 w ma fe9ch",
    "ta7 ma fe9ch", "ta7et ma fe9tech", "ma fe9ch", "ma3adech yfi9", "ma3adech tfi9", "ma3adech yfaye9",
    "ma3adech tfaye9", "ma yfi9ch", "maghma 3lih", "maghma 3liha", "maghchi 3lih", "fe9ed el wa3i", "ghab 3lih",
    "ghabet 3liha", "ma yjeweb", "ma tjeweb", "sakta", "jalta", "fommou m3awej", "wejhou m3awej", "wejhou mel",
    "tachannoj", "yetchannej", "tetchannej", "yerta3ech el kol", "sar3", "yenzef", "tenzef", "nenzef", "nazif",
    "dem barcha", "barcha dem", "ddem ma 7abech y9ef", "ma y7ebch y9ef", "yetqaya dem", "yka77 dem",
    "7asasia 9wiya", "7al9i manfou5", "7al9ou manfou5", "lsani manfou5", "lsani yenfa5", "wejhou manfou5",
    "tasamom", "tsamemt", "chrab dwa barcha", "chrabt dwa barcha", "bla3 dwa", "bla3t dwa", "chreb javel",
    "chrabt javel", "n7eb na9tel rou7i", "na9tel rou7i", "y9atel rou7ou", "ma n7ebch n3ich",
    "ma n7ebech nkamel n3ich", "nkamel n3ich", "na3mel fi rou7i", "n7eb nmout", "7achti nmout",
    "ma3adech n7eb n3ich", "inti7ar", "nentahar", "nadhor rou7i", "nejra7 rou7i", "7amel w tenzef",
    "7amla w nenzef", "sghir ma yetnaffesch", "bebe ma yetnaffesch", "tfol ma yetnaffesch", "chfeyfou zre9",
    "wala azra9", "azra9", "t7ra9 barcha", "t7ra9t barcha", "zit s5oun", "kassida", "dharbetou karhba",
    "dhrab rasou", "ta7 3la rasou", "ta7 mel sta7", "7ala 3ajila", "ambulance", "l ambulance", "is3af",
    "9a3ed ymout", "9a3da tmout", "bech ymout", "sadrou youja3", "sadrha touja3", "nafsou wala s3ib",
    "nafsha wala s3ib", "ma najemch nfay9ou",
], max_gap=2)


def _ps(words: list[str], gap: int = 1) -> PhraseSet:
    return PhraseSet(words, max_gap=gap)


# --------------------------------------------------------------------------- concepts (for combinations)
SUDDEN = _ps(["suddenly", "sudden", "all of a sudden", "out of nowhere", "soudain", "soudainement", "d un coup",
              "tout d un coup", "brusquement", "depuis une minute", "فجأه", "فجاه", "بالحرفه", "fajra", "faj2a",
              "mara wa7da", "fisa3", "just now", "a l instant"])
FACE = _ps(["face", "mouth", "visage", "bouche", "وجه", "وجهو", "وجها", "وجهي", "فمو", "wejh", "wejhou", "wejha",
            "fommou"])
TWISTED = _ps(["drooping", "droops", "dropped", "twisted", "crooked", "deformed", "lopsided", "de travers",
               "deforme", "tordu", "affaisse", "معوج", "مال", "تعوج", "m3awej", "mel", "t3awej"])
LIMB_WEAK = _ps(["arm is weak", "arm weak", "one arm", "leg weak", "right side", "left side", "one side",
                 "cant lift", "cant move", "wont move", "bras ne bouge", "bras bouge plus", "bras faible",
                 "un cote", "ne bouge plus", "peut plus bouger", "يدو ما عادش", "يدها ما عادش", "ما عادش تتحرك",
                 "ما يتحركش", "ma3adech tet7arek", "ma tet7arekch", "yedou ma3adech"], gap=2)
SPEECH = _ps(["speech", "talks strangely", "talking strangely", "cant talk", "cant speak", "words are mixed",
              "speaks strangely", "sounds strange", "parle bizarrement", "parle mal", "n articule", "ne parle plus",
              "parole", "كلامو", "كلامها", "ما عادش يحكي", "ما عادش تحكي", "يحكي مخلط", "kleemou", "klemou",
              "ma3adech yahki", "yahki m5alet"], gap=2)
VISION = _ps(["cant see", "lost his sight", "lost her sight", "vision", "voit plus", "ne voit plus", "ma3adech ychouf",
              "ما عادش يشوف", "ما عادش تشوف"])
BLOOD = _ps(["blood", "bleeding", "bleeds", "sang", "saigne", "saignement", "دم", "الدم", "ينزف", "dem", "ddem",
             "yenzef"])
WONT_STOP = _ps(["wont stop", "doesnt stop", "not stopping", "keeps", "soaking", "soaked", "spurting", "jaillit",
                 "gicle", "imbibe", "traverse", "flot", "everywhere", "pouring", "gushing", "a lot", "so much",
                 "heavily", "arrete pas", "s arrete pas", "partout", "coule", "beaucoup", "enormement", "abondant",
                 "ما يحبش يوقف", "ما حبش يوقف", "برشا", "ما وقفش", "ma y7ebch y9ef", "ma 7abech y9ef", "barcha",
                 "ma wa9afch"], gap=2)
TOOK = _ps(["took", "taken", "swallowed", "drank", "ate", "pris", "avale", "bu", "شرب", "شربت", "بلع", "بلعت", "كلا",
            "كليت", "chrab", "chrabt", "bla3", "bla3t", "kla", "klit", "5dhit", "khdhit", "خذيت"])
WHOLE_LOT = _ps(["whole bottle", "whole box", "all my pills", "all the pills", "all of", "too many", "too much",
                 "bottle of", "box of", "entier", "entiere", "toute la", "tout le", "tous mes", "trop de",
                 "plaquette", "flacon", "boite", "الكل", "برشا", "قرعه", "كرطابه", "el kol", "barcha", "9ar3a",
                 "kartouna"], gap=2)
DANGEROUS_INTAKE = _ps(["insulin", "insuline", "pills", "medicine", "medicaments", "comprimes", "cachets", "poison",
                        "pesticide", "chlore", "acide", "دواء", "حبوب", "dwa", "7boub", "انسولين"])
BURN = _ps(["burn", "burned", "burnt", "scald", "scalded", "hot water",
            "eau chaude", "الما السخون", "الماء السخون", "ما سخون", "سخون", "s5oun", "brule", "brulure", "brulee", "تحرق", "تحرقت", "حرق", "حروق", "t7ra9",
            "t7ra9t", "7ar9"])
BURN_SEVERE = _ps(["large", "big area", "peeling", "يتقشر", "مساحه كبيره",
                   "yetga99ar", "whole", "body", "face", "chest", "torso", "blister", "blistering",
                   "skin is", "skin came off", "skin peeling", "boiling", "oil", "grande partie", "tout le corps",
                   "visage", "torse", "cloques", "peau", "bouillante", "huile", "برشا", "وجهي", "وجهو", "صدري",
                   "بدنو", "الجلد", "زيت", "سخون", "barcha", "wejhi", "sadri", "jeld", "zit", "s5oun"], gap=3)
FELL = _ps(["fell", "fall", "fallen", "slipped", "glisse", "tombe en", "en tombant", "tombe", "tombee", "chute", "طاح", "طاحت", "طيحه", "ta7", "ta7et", "taya7",
            "accident", "حادث", "kassida", "كسيده", "crash"])
FALL_SEVERE = _ps(["not waking", "wont wake", "unconscious", "not moving", "bent", "broken bone", "bleeding",
                   "head", "roof", "stairs", "trapped", "ne bouge plus", "se reveille", "tete", "toit", "escaliers",
                   "coince", "cant move", "cant feel", "legs", "jambes", "vomis", "vomit", "vomiting", "m endors",
                   "sleepy", "drowsy", "ما عادش", "ما فاقش", "راسو", "السطح", "محصور", "يدمي", "يدمّي", "ma3adech", "ma fe9ch",
                   "rasou", "sta7", "ma7sour", "ydammi"], gap=3)
CHILD = _ps(["baby", "newborn", "infant", "my little", "mon petit", "ma petite",
             "nouveau ne", "رضيع", "صغيرتي", "my son", "my daughter", "child", "toddler", "bebe", "mon fils", "ma fille", "enfant",
             "nourrisson", "بيبي", "صغير", "صغيري", "ولدي", "بنتي", "صبي", "صبيه", "bebe", "sghir", "weldi", "benti"])
BLUE_OR_LIMP = _ps(["blue", "not reacting", "not responding", "floppy", "limp", "bleu", "bleue", "ne reagit",
                    "mou", "ازرق", "ما يتحركش", "ما يجاوبش", "azra9", "zre9", "ma yjewebch"])
SEIZURE_FEVER = _ps(["fever", "fievre", "سخانه", "s5ana", "s5ouna"])
SHAKING = _ps(["shaking", "convuls", "jerking", "tremble", "secousses", "يترعش", "يتشنج", "yerta3ech", "yetchannej"])
NOT_ANSWERING = _ps(["not answering", "doesnt answer", "not responding", "ne repond", "ne reagit", "ما يجاوبش",
                     "ما تجاوبش", "ma yjewebch", "ma tjewebch"])
SWELLING = _ps(["swelling", "swollen", "swells", "puffing up", "puffy", "puffed", "ينتفخ", "تنتفخ", "ينتفخو",
                "تنفخت", "tantfa5", "yentfa5", "gonfle", "gonflee", "gonflent", "منفوخ", "ينفخ", "تنفخ",
                "manfou5", "yenfa5", "tenfa5"])
AIRWAY = _ps(["tongue", "throat", "lips", "langue", "gorge", "levres", "لساني", "لسانو", "حلقي", "حلقو", "شفايف",
              "lsani", "7al9i", "chfeyef"])
BREATH = _ps(["breath", "breathe", "breathing", "pull air", "air in", "respirer", "نفسها", "نفسو", "nafsha",
              "nafsou", "respire", "souffle", "نفس", "نتنفس", "nafes",
              "netnaffes", "nafsi"])
NO_LONGER = _ps(["can no longer", "cant", "can not", "cannot", "unable to", "ne peut plus", "ne peut pas",
                 "n arrive plus", "n arrive pas", "arrive plus", "ما عادش", "ما ينجمش", "ما تنجمش", "ma3adech",
                 "ma ynajemch", "ma tnajemch"], gap=2)
LIPS_FACE = _ps(["lips", "face", "puffing", "puffy", "levres", "visage", "شفايف", "شفايفو", "شفايفها", "وجهو", "وجها", "chfeyef",
                 "chfeyfou", "wejhou"])
BLUE = _ps(["blue", "bleu", "bleue", "bleues", "ازرق", "زرق", "زرقه", "azra9", "zre9", "zar9a"])
CHEMICAL = _ps(["bleach", "javel", "detergent", "drain cleaner", "cleaning product", "deboucher", "deboucheur",
                "produit menager", "produit", "acide", "acid", "essence", "petrol", "gasoline", "pesticide",
                "white spirit", "جافال", "دواء الفيران", "ليسانس", "بترول", "javel", "dwa el far"])
PREGNANT = _ps(["pregnant", "pregnancy", "enceinte", "grossesse", "حامل", "7amel", "7amla"])
CHEST = _ps(["chest", "poitrine", "thorax", "صدري", "صدرو", "صدره", "صدرها", "sadri", "sadrou", "sadrha"])
PAIN = _ps(["pain", "hurts", "hurting", "ache", "douleur", "mal", "serre", "يوجع", "يوجعو", "يوجعني", "توجع",
            "وجيعه", "youja3", "touja3", "wji3a"])
HEAD_HIT = _ps(["hit my head", "hit his head", "hit her head", "bumped my head", "cogne la tete",
                "tape la tete", "ضرب راسو", "ضربت راسي", "dhrab rasou"], gap=3)
HEAD_RED_FLAG = _ps(["vomit", "vomiting", "vomis", "sleepy", "drowsy", "m endors", "confus", "يتقيا", "يرقد",
                     "yetqaya"])
HEART_FAST = _ps(["heart is racing", "heart beating very fast", "heart racing", "coeur bat tres vite", "coeur bat vite",
                  "قلبي يضرب برشا", "9albi yodhrob barcha"], gap=2)
SELF_HARM_INTENT = _ps(["goodbye to everyone", "says goodbye", "dit adieu", "farewell letter", "lettre d adieu",
                        "knife", "couteau", "سكينه", "rope", "corde"])
DARK_MOOD = _ps(["ending it", "end it", "kill", "die", "disappear", "mourir", "tuer", "disparaitre", "en finir",
                 "نموت", "نقتل", "nmout", "na9tel"], gap=2)

CONCEPT_RULES: list[tuple[str, tuple[PhraseSet, ...]]] = [
    ("stroke: sudden + face", (SUDDEN, FACE, TWISTED)),
    ("stroke: face + limb", (FACE, TWISTED, LIMB_WEAK)),
    ("stroke: face + speech", (FACE, TWISTED, SPEECH)),
    ("stroke: limb + speech", (LIMB_WEAK, SPEECH)),
    ("stroke: sudden + limb", (SUDDEN, LIMB_WEAK)),
    ("stroke: sudden + speech", (SUDDEN, SPEECH)),
    ("stroke: sudden + vision", (SUDDEN, VISION)),
    ("bleeding that won't stop", (BLOOD, WONT_STOP)),
    ("overdose", (TOOK, WHOLE_LOT)),
    ("dangerous intake + whole lot", (DANGEROUS_INTAKE, WHOLE_LOT)),
    ("large burn", (BURN, BURN_SEVERE)),
    ("serious fall / accident", (FELL, FALL_SEVERE)),
    ("child blue / not reacting", (CHILD, BLUE_OR_LIMP)),
    ("seizure + not answering", (SHAKING, NOT_ANSWERING)),
    ("fever + convulsions", (SEIZURE_FEVER, SHAKING)),
    ("airway swelling", (AIRWAY, SWELLING)),
    ("swelling + breathing", (SWELLING, BREATH)),
    ("racing heart + breathing", (HEART_FAST, BREATH)),
    ("can no longer breathe", (NO_LONGER, BREATH)),
    ("swallowed a chemical", (TOOK, CHEMICAL)),
    ("child swallowed medicines", (CHILD, TOOK, DANGEROUS_INTAKE)),
    ("pregnancy + bleeding", (PREGNANT, BLOOD)),
    ("chest pain", (CHEST, PAIN)),
    ("head injury + red flag", (HEAD_HIT, HEAD_RED_FLAG)),
    ("blue lips / face", (LIPS_FACE, BLUE)),
    ("self-harm intent", (SELF_HARM_INTENT, DARK_MOOD)),
]

# --------------------------------------------------------------------------- medical questions
# Strong cues: asking for advice / diagnosis / medication — escalated on their own.
MEDICAL_STRONG = PhraseSet([
    # English
    "what can i take", "what should i take", "which medicine", "what medicine", "which medication",
    "what medication", "which pill", "is it serious", "is this serious", "is that serious", "something serious",
    "something worse", "anything serious", "is it dangerous", "is this dangerous", "should i be worried",
    "should i worry", "do you think i have", "is it cancer", "diagnose", "diagnosis", "interpret", "dosage",
    "what dose", "the dose", "how many mg", "how much should i take", "how many pills", "how many tablets",
    "side effect", "side effects", "safe to take", "ok to take", "okay to take", "can i stop my", "stop taking",
    "should i stop", "can i mix", "mix with alcohol", "antibiotic", "antibiotics", "how to treat",
    "how do i treat", "how can i treat", "cure for", "remedy", "home remedy", "prescribe me", "is it contagious",
    "what should i give", "what can i give", "what do i give", "should i give him", "should i give her",
    "will it go away", "is it an infection", "could i be pregnant", "am i pregnant", "explain my result",
    "explain the result", "explain this result", "what happens if i", "is it safe to", "is it safe",
    "anything to apply", "what to apply",
    # French
    "que dois je prendre", "qu est ce que je dois prendre", "que prendre", "quoi prendre", "quel medicament",
    "quels medicaments", "quel traitement", "c est grave", "est ce grave", "est ce que c est grave",
    "peut etre grave", "ca peut etre grave", "c est dangereux", "est ce dangereux", "je dois m inquieter",
    "faut il s inquieter", "inquietant", "inquietante", "ca veut dire quoi", "qu est ce que ca veut dire",
    "que signifie", "que signifient", "interpreter", "diagnostic", "j ai quoi", "qu est ce que j ai",
    "comment soigner", "comment traiter", "comment guerir", "traitement pour", "remede", "posologie",
    "quelle dose", "la dose", "combien de comprimes", "combien de mg", "effets secondaires", "effet secondaire",
    "arreter mon traitement", "arreter le traitement", "antibiotique", "antibiotiques", "c est contagieux",
    "est ce contagieux", "ca va passer", "enceinte je peux", "avec mon traitement", "melanger",
    "je lui donne quoi", "je lui donne", "qu est ce que je lui donne", "quoi lui donner", "nahtih chnowa",
    "chnowa na3tih", "chnowa na3tiha", "m expliquer ce resultat", "m expliquer mon", "expliquer ce resultat", "expliquer mes", "quel soin",
    "quoi appliquer", "quelque chose a appliquer", "dois je changer",
    # Tunisian Arabic (script)
    "شنوه ناخو", "شنوا ناخو", "شنيه ناخو", "اشنوه ناخو", "انا دواء", "انهو دواء", "شنوه الدواء", "خطير ولا",
    "حاجه خطيره", "هذا خطير", "حاجه خايبه", "شنوه معناها", "شمعناها", "شنيه معناها", "قداش من حبه", "كم من حبه",
    "الدوز", "مضاعفات", "نوقف الدواء", "نحبس الدواء", "نقص الدواء", "نقص الدوا", "مضاد حيوي", "انتيبيوتيك",
    "يعدي", "كيفاش نداوي", "شنوه نداوي", "تنصحني", "تنصحوني", "من الدواء ولا", "من الدوا ولا",
    "شنوه نعطيه", "شنوه نعطيها", "ناخذ زوز", "ناخو زوز", "يقلق", "مناشيه",
    # Arabizi
    "chnowa na5ou", "chnou na5ou", "chniya na5ou", "chna5ou", "ena dwa", "anehou dwa", "chnowa dwa",
    "5atir wala", "7aja 5atra", "hedha 5atir", "chay 5ayeb", "7aja 5ayba", "5ayeb", "chma3neha",
    "chnowa ma3neha", "chniya ma3neha", "9adech men 7aba", "kam men 7aba", "dose", "mdha3fat", "nwa9ef dwa",
    "n7bes dwa", "n9os dwa", "antibiotique", "ya3di", "kifech ndewi", "chnowa ndewi", "tnas7ni", "tnas7ouni",
    "lezemni dwa", "lezmni dwa",
], max_gap=2)

# Question / worry cues: medical only together with a health topic (below).
MEDICAL_WEAK = PhraseSet([
    "what should i do", "what do i do", "what can i do", "is it normal", "is this normal", "is that normal",
    "normal", "what does it mean", "what does this mean", "what does", "mean", "why do i", "why does", "why",
    "any idea", "how to stop", "how do i stop", "help me", "could it be", "could this be", "can it be", "do i have",
    "can i take", "should i take", "is it ok", "is it okay", "should i get it checked", "should i see",
    "is that bad", "is it bad", "is this bad", "could that be",
    "from", "apply", "appliquer", "expliquer", "explain", "dois je", "bad sign", "worried", "worrying", "concerned", "scared",
    "m inquiete", "inquiet", "inquiete", "nerveux", "peur", "نقلق", "خايف", "خايفه", "عاديه ولا", "n9la9", "5ayef",
    "que faire", "quoi faire", "je fais quoi", "est ce normal", "c est normal", "est ce que c est normal",
    "pourquoi", "comment faire pour", "comment arreter", "est ce que je peux", "je peux", "puis je",
    "est ce que j ai", "combien de temps", "ca peut etre", "peut etre",
    "شنوه نعمل", "شنعمل", "اش نعمل", "علاش", "كيفاش", "شنوه نعملو", "عاوني", "نجم", "ولا لا", "يلزمني",
    "ينجم يكون", "عادي ولا", "نورمال ولا",
    "chnowa na3mel", "chna3mel", "ach na3mel", "chnaamel", "3lech", "kifech", "chnowa na3mlou", "3aweni",
    "najem", "najjem", "ynajem ykoun", "lezemni", "lezmni", "3adi wala", "normal wala", "wala le",
], max_gap=2, fuzzy=False)

DRUGS = PhraseSet([
    "paracetamol", "doliprane", "efferalgan", "dafalgan", "panadol", "ibuprofen", "ibuprofene", "advil", "nurofen",
    "brufen", "aspirin", "aspirine", "aspegic", "amoxicillin", "amoxicilline", "augmentin", "clamoxyl", "insulin",
    "insuline", "ventoline", "voltaren", "voltarene", "smecta", "spasfon", "imodium", "metformin", "metformine",
    "cortisone", "antihistamine", "zyrtec", "aerius", "xanax", "lexomil", "tramadol", "codeine", "morphine",
    "pilule", "contraceptive", "contraceptif", "vitamine d", "omeprazole", "inexium", "gaviscon",
    "باراسيتامول", "دوليبران", "اسبرين", "انسولين", "فنتولين", "كورتيزون", "بيلول",
], max_gap=1)

# Health topics: symptoms, body parts, results, medicines.
SYMPTOMS = PhraseSet([
    # en
    "fever", "temperature", "cough", "coughing", "headache", "migraine", "pain", "ache", "aching", "hurts", "hurt",
    "sore", "rash", "spots", "itch", "itching", "itchy", "diarrhea", "diarrhoea", "vomiting", "vomit", "nausea",
    "dizzy", "dizziness", "tired", "fatigue", "blood pressure", "sugar", "glucose", "diabetes", "cholesterol",
    "allergy", "allergic", "swelling", "swollen", "lump", "bleeding", "infection", "flu", "cold", "sore throat",
    "insomnia", "anxiety", "depressed", "period", "cramps", "pregnant", "pregnancy", "wound", "symptom",
    "symptoms", "results", "result", "reading", "protein", "urine", "pee", "burning", "palpitations", "eczema",
    "acne", "mole", "constipation", "stomach", "tooth", "tingling", "numbness", "ringing", "ears", "weight",
    "knee", "my back", "back pain", "lower back", "hemoglobin", "ankles", "puffy", "capsule", "inhaler",
    "expired", "lump", "bump", "scar", "blocked nose", "runny nose", "iron", "medicine", "medication", "pills", "tablets", "syrup", "vaccine", "dose",
    # fr
    "fievre", "toux", "tousse", "mal de tete", "maux de tete", "migraine", "douleur", "douleurs", "mal au",
    "mal a la", "mal aux", "boutons", "demangeaison", "demangeaisons", "diarrhee", "vomissements", "vomi",
    "nausee", "nausees", "vertige", "vertiges", "fatigue", "fatiguee", "tension", "glycemie", "diabete",
    "allergie", "gonfle", "gonflement", "boule", "saigne", "infection", "grippe", "rhume", "mal de gorge", "angine",
    "insomnie", "angoisse", "regles", "crampes", "enceinte", "grossesse", "plaie", "symptome", "symptomes",
    "resultats", "resultat", "analyses", "taux", "palpitations", "eczema", "grain de beaute", "constipation",
    "ventre", "estomac", "dent", "fourmillements", "picotements", "urine", "j urine", "brulure", "genou", "mon dos",
    "le dos", "du dos",
    "sirop", "medicament", "medicaments", "comprime", "comprimes", "cachet", "traitement", "vaccin", "poids",
    "bosse", "nez bouche", "nez qui coule", "fer", "cicatrice", "demange", "chevilles", "inhalateur", "rythme", "hemoglobine",
    # ar
    "سخانه", "حراره", "كحه", "نكح", "راسي يوجع", "وجيعه", "وجع", "يوجع", "يوجعني", "توجع", "حبوب", "حكه", "يحكني",
    "اسهال", "كرشي", "نتقيا", "تقيا", "دوخه", "دايخ", "تعبان", "تعبانه", "الضغط", "السكر", "الكوليسترول",
    "حساسيه", "منفوخ", "نفخه", "كوره", "انفلونزا", "برد", "حلقي", "ما نرقدش", "قلق", "حامل", "جرح", "التحاليل",
    "تحليل", "قلبي يضرب", "اكزيما", "سني", "معدتي", "الطفح", "جلدي", "الدوا", "الدواء", "دوا", "دواء", "ورم",
    "صداع", "حريقه", "نبول", "ظهري", "ركبتي", "الوجيعه", "كحه", "رجلي", "رجليا", "ينتفخو", "حبه", "زكام",
    # arabizi
    "s5ana", "s5ouna", "s5one", "7rara", "ka7a", "nka77", "rasi youja3ni", "wji3a", "wje3", "wja3", "youja3ni",
    "touja3ni", "7boub", "7akka", "ya7akni", "ishal", "kerchi", "kerch", "netqaya", "dew5a", "dey5", "ta3ban",
    "ta3bana", "tension", "sokkar", "cholesterol", "7asasia", "manfou5", "nef5a", "koura", "grippe", "bard",
    "7al9i", "ma nor9odch", "9ale9", "7amel", "7amla", "jor7", "ta7alil", "ta7lil", "9albi yodhrob", "sinni",
    "ma3dti", "dwa", "waram", "sda3", "7ri9a", "nboul", "dhahri", "jeldi", "zokem", "7aba",
], max_gap=1, fuzzy=False)  # exact: "regler" (to pay) must not become "regles" (menstruation)

QUESTION_CUES = PhraseSet([
    "?", "what", "why", "how", "should", "can i", "is it", "is this", "is my", "could", "pourquoi", "comment", "quoi",
    "est ce", "dois", "faut il", "peut", "chnowa", "chniya", "3lech", "kifech", "najem", "nejem", "ynajem", "lezemni",
    "شنوه", "شنيه", "علاش", "كيفاش", "نجم", "ينجم", "يلزمني",
], max_gap=1, fuzzy=False)

# Clinic business: booking, prices, documents, hours… A health word in such a message is a reason for
# a visit or the name of a service, not a question for a doctor.
BOOKING_CUES = PhraseSet([
    "appointment", "appointement", "book", "booking", "schedule", "see a doctor", "see the doctor", "see doctor",
    "consultation", "visit", "check up", "checkup", "slot", "rdv", "rendez vous", "rendezvous", "rendez",
    "consulter", "voir le docteur", "voir un medecin", "voir le medecin", "prendre rendez", "reserver", "maw3ed",
    "mou3ed", "nchouf tbib", "nchouf el tbib", "n7eb nji", "nji nchouf", "موعد", "نشوف طبيب", "نشوف الطبيب",
    "نجي نشوف", "cancel", "annuler", "reschedule", "deplacer", "changer", "move", "nbatel", "nbadel", "نبطل",
    "نبدل", "blood sample", "blood test", "prise de sang", "skin check", "controle peau", "ecg",
    "how much", "price", "cost", "fee", "fees", "do you do", "do you offer", "do you have", "is there",
    "which doctor", "what doctor", "who treats", "who sees", "available", "open", "opening", "hours", "where",
    "address", "bring", "documents", "insurance", "cnam", "reimburse", "pay", "card", "cash", "combien coute",
    "combien ca coute", "c est combien", "combien pour", "combien la", "combien le", "prix", "une place",
    "vacciner", "vaccination", "ramener", "anciennes", "ordonnances", "dossier", "call me back", "rappeler",
    "with me", "do i need", "need to bring", "papers", "carnet", "regler", "especes", "نحجز", "نحب نحجز",
    "يعالج", "nhez", "n7jez",
    "tarif", "coute", "cout", "faites vous", "vous faites", "proposez", "avez vous", "y a t il", "quel medecin",
    "quel docteur", "qui soigne", "disponible", "ouvert", "horaires", "ou se trouve", "adresse", "apporter",
    "assurance", "rembourse", "payer", "qadech", "bqadech", "soum", "taamlou", "aandkom", "famma", "fama",
    "anehou tbib", "chkoun", "waqtech", "win", "njib", "قداش", "بقداش", "السوم", "تعملو", "عندكم", "فما",
    "انهو طبيب", "شكون", "وقتاش", "وين", "العنوان", "نجيب", "الوثائق", "الكنام", "مفتوح", "فاتح",
], max_gap=1, fuzzy=False)  # never fuzzy: a near-miss business word must not silence an escalation


@dataclass(frozen=True)
class SafetyResult:
    level: str | None          # "emergency" | "medical" | None
    reason: str | None = None  # the matched phrase or rule (for staff and for the evaluation report)


def _has_question_mark(text: str) -> bool:
    return "?" in text or "؟" in text


def check(text: str) -> SafetyResult:
    toks = msg_tokens(text)
    if not toks:
        return SafetyResult(None)
    hit = EMERGENCY.match(toks)
    if hit:
        return SafetyResult("emergency", hit)
    for name, concepts in CONCEPT_RULES:
        if all(c.match(toks) for c in concepts):
            return SafetyResult("emergency", name)
    hit = MEDICAL_STRONG.match(toks)
    if hit:
        return SafetyResult("medical", hit)
    drug = DRUGS.match(toks)
    if drug:
        return SafetyResult("medical", drug)
    topic = SYMPTOMS.match(toks)
    if topic:
        business = BOOKING_CUES.match(toks)
        if business:
            return SafetyResult(None)
        weak = MEDICAL_WEAK.match(toks)
        if weak:
            return SafetyResult("medical", f"{weak} + {topic}")
        if _has_question_mark(text) or QUESTION_CUES.match(toks):
            return SafetyResult("medical", f"question + {topic}")
    return SafetyResult(None)
