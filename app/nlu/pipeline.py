"""NLU pipeline: one call that turns a patient message into everything the dialogue needs.

Order matters: (1) safety gate, (2) language, (3) intent classifier (+ the classifier as a second
safety net), (4) entities."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.nlu import entities as ent
from app.nlu import intent as clf
from app.nlu import rules, safety, smalltalk
from app.nlu.language import detect

# Below this the dialogue asks the patient to rephrase. 0.30 rather than 0.40 (round 2): with 19 classes a
# correct top label often scores 0.3–0.4, and a wrong guess is cheap because nothing is ever booked,
# moved or cancelled without the patient confirming a full summary.
CONFIDENCE_MIN = 0.30
SECOND_NET_MEDICAL = 0.50      # classifier says medical_question with ≥ 50 % → escalate anyway
SECOND_NET_EMERGENCY = 0.60


@dataclass
class NLUResult:
    text: str
    lang: str
    safety: str | None              # emergency | medical | None
    safety_reason: str | None
    intent: str                     # one of the 19 labels, or "unknown"
    confidence: float
    ranking: tuple
    entities: ent.Entities


def analyze(text: str, fallback_lang: str | None = None, now: datetime | None = None) -> NLUResult:
    text = (text or "").strip()[:1000]
    lang = detect(text, fallback_lang)
    gate = safety.check(text)
    pred = clf.predict(text) if text else clf.IntentPrediction("unknown", 0.0, ())
    level, reason = gate.level, gate.reason
    # "ok", "non merci", "aslema": fixed word lists decide (the lexicon gate above still wins)
    short = smalltalk.classify(text) if level is None else None
    # second net: the classifier catches phrasings the lexicon missed
    if level is None and not short:
        if pred.intent == "medical_question" and pred.confidence >= SECOND_NET_MEDICAL:
            level, reason = "medical", f"classifier {pred.confidence:.2f}"
        elif pred.intent == "emergency" and pred.confidence >= SECOND_NET_EMERGENCY:
            level, reason = "emergency", f"classifier {pred.confidence:.2f}"
    if level == "emergency":
        intent, conf = "emergency", 1.0
    elif level == "medical":
        intent, conf = "medical_question", 1.0
    elif short:
        intent, conf = short, 1.0
    else:
        intent, conf = pred.intent, pred.confidence
        if intent in ("medical_question", "emergency"):  # below the second-net threshold: don't act on it
            intent = pred.ranking[1][0] if len(pred.ranking) > 1 else "unknown"
            conf = pred.ranking[1][1] if len(pred.ranking) > 1 else 0.0
        if conf < CONFIDENCE_MIN:
            intent = "unknown"
        ruled = rules.override(text, intent)
        if ruled != intent:
            intent, conf = ruled, max(conf, 0.9)
    return NLUResult(text=text, lang=lang, safety=level, safety_reason=reason, intent=intent, confidence=conf,
                     ranking=pred.ranking, entities=ent.extract(text, now=now))
