"""NLU pipeline: one call that turns a patient message into everything the dialogue needs.

Order matters: (1) safety gate, (2) language, (3) intent classifier (+ the classifier as a second
safety net), (4) entities."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.nlu import entities as ent
from app.nlu import intent as clf
from app.nlu import llm, rules, safety, smalltalk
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
    source: str = "classifier"      # classifier | llm | rules — what decided the intent


# The language model may never say "yes" or "no": confirming a booking stays with the fixed word lists
# ("dis oui ou non" = "say yes or no" was read as "yes" by the model).
_LLM_NEVER = {"yes", "no", "unclear"}
_RANK = {None: 0, "medical": 1, "emergency": 2}
# Conversation moves only the model knows (the classifier has no such labels)
LLM_ONLY = {"about_assistant", "medical_intro", "wants_to_ask", "more_options", "cant"}
# Where the model's intent replaces the classifier's. Evaluation with the model (set 2, not blind) showed it
# as good or better in English and French, but clearly worse in Tunisian: set 2 Arabic script 81.8 % vs
# 94.5 %; set 1 Arabic script 80 % vs 96 %, Arabizi 70 % vs 92 %. So Tunisian keeps the classifier and
# takes from the model only the conversation moves the classifier has no label for (LLM_ONLY).
LLM_INTENT_LANGS = {"en", "fr"}


def analyze(text: str, fallback_lang: str | None = None, now: datetime | None = None,
            context: dict | None = None) -> NLUResult:
    text = (text or "").strip()[:1000]
    lang = detect(text, fallback_lang)
    gate = safety.check(text)
    pred = clf.predict(text) if text else clf.IntentPrediction("unknown", 0.0, ())
    level, reason = gate.level, gate.reason
    source = "classifier"
    # "ok", "non merci", "aslema": fixed word lists decide (the lexicon gate above still wins)
    short = smalltalk.classify(text) if level is None else None
    # second net: the classifier catches phrasings the lexicon missed
    if level is None and not short:
        if pred.intent == "medical_question" and pred.confidence >= SECOND_NET_MEDICAL:
            level, reason = "medical", f"classifier {pred.confidence:.2f}"
        elif pred.intent == "emergency" and pred.confidence >= SECOND_NET_EMERGENCY:
            level, reason = "emergency", f"classifier {pred.confidence:.2f}"
    # third net + understanding: the local language model (not for "1", "loula", "oui": rules are exact there)
    parse = None
    entities = ent.extract(text, now=now)
    choosing = ent.bare_ordinal(text) is not None or (entities.ordinal is not None and len(text.split()) <= 4)
    if level != "emergency" and not short and not choosing:
        parse = llm.understand(text, context)
        # it may only RAISE the level (none → medical → emergency), never lower or replace it
        if parse and parse.safety and _RANK[parse.safety] > _RANK[level]:
            level, reason = parse.safety, f"language model ({parse.safety})"
    if level == "emergency":
        intent, conf = "emergency", 1.0
    elif level == "medical":
        intent, conf = "medical_question", 1.0
    elif short:
        intent, conf = short, 1.0
    elif parse and (parse.intent in LLM_ONLY or (lang in LLM_INTENT_LANGS and parse.intent not in _LLM_NEVER)):
        intent, conf, source = parse.intent, 0.9, "llm"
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
            source = "rules"
    if parse:  # dates, times and choices stay with the rules (exact); the model fills who / what
        entities.specialty = entities.specialty or parse.specialty
        entities.provider_key = entities.provider_key or parse.provider_key
        entities.for_child = entities.for_child or parse.for_child
    return NLUResult(text=text, lang=lang, safety=level, safety_reason=reason, intent=intent, confidence=conf,
                     ranking=pred.ranking, entities=entities, source=source)
