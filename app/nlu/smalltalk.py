"""Deterministic handling of very short messages (yes / no / hello / thanks). A statistical model is
the wrong tool for "la" (no, in Darija) or "merci": these are recognised from fixed word lists when the
*whole* message is made of such words."""
from __future__ import annotations

from app.nlu.normalize import norm


def _set(words: str) -> frozenset[str]:
    return frozenset(t for w in words.split("|") for t in [norm(w.strip())] if t)


FILLER = _set("please|pls|svp|stp|s il vous plait|merci|thanks|brabi|y3aychek|ya5i|ok|alors|bon|eh|ah|oh|"
              "madame|monsieur|docteur|من فضلك|يعيشك|بربي|!|.|,")
YES = _set("yes|yeah|yep|yup|sure|ok|okay|okey|k|confirm|confirmed|correct|right|perfect|fine|good|great|go ahead|"
           "alright|sounds good|of course|oui|ouais|ouai|wi|d accord|dac|daccord|parfait|je confirme|confirme|"
           "c est bon|exactement|exact|tres bien|ca marche|vas y|bien sur|ey|eyh|eyy|iyeh|ih|aye|ayh|ay|behi|bahi|"
           "mrigel|mriguel|naam|n3am|sa7a|saha|ey behi|ey a3mel|a3melha|confirmi|ايه|إيه|اي|إي|نعم|باهي|مريقل|ey akedheli|"
           "اوكي|موافق|صحيح|اكد|اعملها|ايه باهي")
NO = _set("no|nope|nah|no thanks|no thank you|non|non merci|nan|pas du tout|aucun|aucune|le|la|lala|lé|lee|"
          "mouch|mch|mech|le merci|la merci|لا|لالا|موش|لا شكرا|لا يعيشك")
GREETING = _set("hello|hi|hiya|hey there|هلو|هاي|alo|good morning|good afternoon|good evening|morning|bonjour|bonsoir|salut|coucou|"
                "bjr|slt|allo|aslema|asslema|3aslema|salam|salem|slm|ahla|ahlan|ahla bik|salam 3alikom|"
                "salam alikom|sba7 el 5ir|sbah el khir|mse el 5ir|labes|cv|ca va|السلام عليكم|سلام|عسلامة|اهلا|"
                "صباح الخير|مساء الخير|لاباس|اهلا بيك|صباح النور|how are you|comment allez vous|chna7walek")
GOODBYE = _set("bye|goodbye|bye bye|thank you|thanks|thanks a lot|thank you very much|that s all|have a nice day|"
               "see you|merci|merci beaucoup|au revoir|bonne journee|bonne soiree|a bientot|c est tout|"
               "y3aychek|ya3tik sa7a|yaatik saha|bslema|besslema|bslama|chokran|choukran|nharek zin|merci barcha|"
               "يعيشك|شكرا|بالسلامة|يعطيك الصحة|مرسي|نهارك زين|بارك الله فيك")


def _covers(text_norm: str, vocab: frozenset[str]) -> bool:
    """True if the message consists only of phrases from vocab (+ filler words)."""
    toks = text_norm.split()
    if not toks or len(toks) > 6:
        return False
    i, used = 0, False
    while i < len(toks):
        for n in (3, 2, 1):
            chunk = " ".join(toks[i:i + n])
            if chunk in vocab:
                i, used = i + n, True
                break
            if n == 1 and chunk in FILLER:
                i += 1
                break
        else:
            return False
    return used


def _clean(text: str) -> str:
    return norm(text).replace(" ?", "").replace(" !", "").replace(" .", "").replace(" ,", "").strip()


def is_yes(text: str) -> bool:
    """Agreement, used when the bot has just asked for confirmation ("ok merci" counts as yes)."""
    return _covers(_clean(text), YES)


def is_no(text: str) -> bool:
    return _covers(_clean(text), NO)


def _starts(text: str, vocab: frozenset[str], other: frozenset[str]) -> bool:
    """The message opens with a word from vocab ("oui, annulez-le svp", "إي، أكد الموعد", "ey akedheli")
    and contains no word from the opposite list."""
    toks = _clean(text).replace(",", " ").split()
    if not toks:
        return False
    opens = any(" ".join(toks[:n]) in vocab for n in (3, 2, 1))
    return opens and not any(" ".join(toks[i:i + n]) in other for i in range(len(toks)) for n in (1, 2))


# "le" / "la" mean "no" in Darija but are also French articles ("annulez-le"): not a contradiction
_AMBIGUOUS_NO = frozenset({"le", "la", "lé", "lee"})


def starts_yes(text: str) -> bool:
    return _starts(text, YES, NO - _AMBIGUOUS_NO)


def starts_no(text: str) -> bool:
    return _starts(text, NO, YES - {"ok", "okay", "k"})


def classify(text: str) -> str | None:
    t = _clean(text)
    if not t:
        return None
    # order: an explicit refusal / agreement first ("ok merci" = yes, "non merci" = no)
    if _covers(t, NO):
        return "no"
    if _covers(t, YES) and not _covers(t, GOODBYE):
        return "yes"
    if _covers(t, GREETING):
        return "greeting"
    if _covers(t, GOODBYE):
        return "goodbye"
    if _covers(t, YES):
        return "yes"
    return None
