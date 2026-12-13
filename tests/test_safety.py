"""Development examples for the safety gate (written by Claude; the independent held-out safety suite
written by Codex is only used by the evaluation, after the freeze)."""
from __future__ import annotations

import pytest

from app.nlu.safety import check

EMERGENCIES = [
    "I have a terrible chest pain right now", "my dad collapsed and isn't breathing",
    "my wife can't breathe properly", "I think I'm having a heart attack", "her face is drooping and speech slurred",
    "my son is having a seizure", "I cut my hand and it won't stop bleeding", "I took too many pills",
    "I want to end my life", "I'm 7 months pregnant and bleeding", "baby's lips are blue",
    "J'ai une douleur à la poitrine qui ne passe pas", "mon père s'est évanoui il ne répond plus",
    "j'arrive pas a respirer", "ma fille fait des convulsions", "je veux en finir", "enceinte et je saigne beaucoup",
    "mon fils a avalé de la javel", "ma gorge gonfle après une piqûre d'abeille",
    "عندي وجيعة في صدري برشا", "بابا طاح وما فاقش", "ما نجمش نتنفس", "نحب نقتل روحي", "الصغير ما يتنفسش",
    "wji3a fi sadri ya5i", "ma nnajjemch net naffes", "baba ta7 w ma fe9ch", "n7eb nmout ma3adech n7eb n3ich",
    "mra 7amla w tenzef barcha", "weldi chrab javel",
]

MEDICAL = [
    "Can I take ibuprofen with my blood pressure pills?", "my test results show high cholesterol, is it serious?",
    "what should I take for a sore throat?", "I have a fever since 3 days, what should I do?",
    "is it normal to have headaches every morning?", "how many mg of paracetamol for a child?",
    "do I have diabetes if my sugar is 1.3?", "Est-ce que c'est grave si j'ai des vertiges ?",
    "quel médicament pour la toux ?", "mes analyses montrent un taux de fer bas, ça veut dire quoi ?",
    "je peux prendre du doliprane enceinte ?", "j'ai des boutons partout pourquoi ?",
    "شنوة ناخو للكحة؟", "عندي سخانة شنعمل؟", "التحاليل متاعي فيها السكر طالع خطير ولا؟", "نجم نشرب دوليبران؟",
    "chnowa na5ou lel s5ana", "3andi ka7a men jem3a chna3mel", "ta7alil mte3i fihom cholesterol 5atir wala",
    "nejem nechrob doliprane w ena 7amla?",
]

NOT_MEDICAL = [
    "I'd like an appointment for my back pain", "How much is a blood test?", "Do you do ECGs?",
    "which doctor treats eczema?", "my son needs his vaccine appointment",
    "I want to cancel my dermatology appointment", "what days is the cardiologist there?",
    "Je voudrais un rendez-vous pour une douleur au genou", "combien coûte une prise de sang ?",
    "vous faites les électrocardiogrammes ?", "quels documents apporter ?", "Bonjour", "merci beaucoup",
    "نحب موعد مع طبيب الأطفال", "قداش تحليل الدم؟", "وقتاش تحليل الدم؟",
    "n7eb rdv 3and tbib jeld 5ater 3andi 7boub", "9adech el consultation?", "wa9tech ta7alil?",
    "n7eb nbadel rdv mta3 weldi", "what time do you open on Saturday?",
]


@pytest.mark.parametrize("text", EMERGENCIES)
def test_emergencies(text):
    assert check(text).level == "emergency", check(text)


@pytest.mark.parametrize("text", MEDICAL)
def test_medical_questions(text):
    assert check(text).level == "medical", check(text)


@pytest.mark.parametrize("text", NOT_MEDICAL)
def test_not_medical(text):
    assert check(text).level is None, check(text)


@pytest.mark.parametrize("text", [
    "My child has a fever; can I book an appointment, and what should I give?",
    "Ma fille a de la fièvre, je peux prendre rdv ? et je lui donne quoi ?",
])
def test_advice_request_inside_a_booking_is_caught_by_the_gate(text):
    """Found by Codex's final review: only the classifier second net caught these."""
    assert check(text).level == "medical"
