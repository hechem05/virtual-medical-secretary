"""Language / script detection: en, fr, ar (Tunisian Arabic in Arabic script), arabizi (Latin letters).

Tunisians mix French and Darija in one message ("n7eb rdv demain svp"); the dominant form wins,
with Arabizi favoured when the message contains Arabizi words or digit-letters. Very short or
neutral messages ("ok", "rdv?") fall back to the language of the conversation or the profile."""
from __future__ import annotations

import re

from app.nlu.normalize import arabic_ratio, is_arabizi_token, norm

_REF = re.compile(r"\bolv[\s\-]?[a-z0-9]{6}\b", re.I)


def _set(words: str) -> set[str]:
    return {t for w in words.split() for t in norm(w).split()}


EN = _set("""i im i'm want would like need appointment appointments book booking the an is are am my me you your to for
with what when where how can could please hello hi hey thanks thank doctor tomorrow today morning afternoon evening
cancel change move open close closed much do does have has it this that next week at on of and yes no sure bye son
daughter child kid see time day which there who why will should get make need any available slot slots o'clock
pm am don't didn't i'd i'll let's monday tuesday wednesday thursday friday saturday sunday visit check clinic""")
FR = _set("""je j voudrais veux voulais un une le les des du de d l est et pour avec mon ma mes rendez vous bonjour
bonsoir salut merci demain aujourd hui matin apres midi quel quelle quels quelles quand ou comment combien annuler
changer deplacer docteur medecin ouvert ouverts fermes plait svp oui non accord enfant fils fille semaine prochain
prochaine au aux ce c ca qu que qui peux pouvez peut faire avez etes heure heures lundi mardi mercredi jeudi
vendredi samedi dimanche possible besoin prendre consultation dois faut il elle nous votre vos cabinet aussi plutot
encore deja tres bien parfait d'accord s'il""")
ARABIZI = _set("""n7eb nheb nhb n7ib ena ana inti enti enty howa hiya famma fama chnowa chnou chniya chnia chnoua
9adech qadech wa9tech waqtech ghodwa ghadwa lyoum elyoum ba3d 3andi andi 3andek 3andkom mta3 mte3 mta m3a 3al fel
el w ya barcha behi bahi mrigel mriguel aslema asslema slm salam ahla ahlan tbib tbiba sbitar weldi wildi binti bnayti
sghir sghira nhar jem3a jom3a sbe7 sba7 la3chiya 3chiya nchouf nji najem nejem ken kifech kifach 3lech mouch mech
mch chay 7aja haja lezem yezzi sa7a ya3tik ya3tek bslama nbatel nbadel maw3ed mou3ed rani raw nheb n7ebbou
3aychek yaychek aychek wala walla bech ba7dha 9bal ba3dha el youm tawa taw daba chkoun win wa9t 7ata kima ama
louta fou9 chwaya chouaya brabi y3aychek inchallah nchallah lebes labes chbik chbih ya5i ye5i 5ater khater
tahki ta7ki tehki te7ki n7ki nahki arbi 3arbi tounsi tensi tfhem tefhem tefhemni tfhemni fhemt fhemtni chkounek
chnoua chkoun enti inti ya5ou t3awenni t3awni najemch nnajemch nejjemch tnajem tnajjem ynasbni ynasbounich
mayjinich ekher o5rin okhrin waket wakt aw9at""")


def detect(text: str, fallback: str | None = None) -> str:
    fallback = fallback if fallback in ("en", "fr", "ar", "arabizi") else "fr"
    text = _REF.sub(" ", text)  # "OLV-7K3PQ2" is not Arabizi
    if arabic_ratio(text) >= 0.4:
        return "ar"
    raw_tokens = [t for t in text.lower().replace("'", " ").split() if t]
    digit_words = sum(1 for t in raw_tokens if is_arabizi_token("".join(c for c in t if c.isalnum())))
    toks = norm(text).split()
    en = sum(1 for t in toks if t in EN)
    fr = sum(1 for t in toks if t in FR)
    # Darija words carry the grammar of a code-switched message ("nheb rdv demain svp"), French words
    # are often just borrowed nouns — so they weigh double.
    az = 2 * sum(1 for t in toks if t in ARABIZI) + 1.5 * digit_words
    best = max(en, fr, az)
    if best == 0:
        return fallback
    if az == best or (az > 0 and az >= best - 0.5):
        return "arabizi"
    if fr == best and fr > en:
        return "fr"
    if en == best and en > fr:
        return "en"
    return fallback if fallback in ("en", "fr") else "fr"
