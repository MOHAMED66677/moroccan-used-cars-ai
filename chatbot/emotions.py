"""
Emotional intelligence (EQ) of the chatbot: 100 % local, explainable rules.

Three steps for every message:
  1. DETECT how the user feels: a lexicon of French, Darija (Latin letters) and Arabic-script
     expressions, with a simple negation check ("j'ai pas peur", "ma khayfch") and intensity cues
     ("!!", "bzaf", "vraiment", CAPITALS).
  2. REMEMBER the mood in the session: repeated frustration, repeated misunderstandings, the user's
     first name, which tips were already given (never repeat them).
  3. ADAPT the answer: a short opener that acknowledges the feeling, in the user's language
     (French / Darija / Arabic script); extra help that fits the feeling (anti-scam checklist,
     first-purchase steps, cheap reliable cars); bad news said gently; a negotiation coach.

Why rules and not machine learning? There is no labelled emotion dataset for Moroccan Darija;
a lexicon is transparent, testable (see test_chatbot.py: emotion accuracy) and never "invents"
a feeling. The facts (prices, verdicts) are never changed by this module: it only adds words around them.
"""
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

import joblib

from .text_utils import fmt_mad, normalize

EMOTION_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "emotion_model.joblib"
ML_THRESHOLD = 0.25          # minimum ML confidence, chosen by cross-validation on the training data (train_emotions.py)
_ml = {"model": None, "loaded": False}


def _ml_model():
    """The trained emotion classifier (TF-IDF + logistic regression on emotions.csv), loaded once."""
    if not _ml["loaded"]:
        _ml["loaded"] = True
        if EMOTION_MODEL_PATH.exists():
            _ml["model"] = joblib.load(EMOTION_MODEL_PATH)
    return _ml["model"]

B = r"(?<![a-z\u0600-\u06ff])"   # start of a word (Latin or Arabic letters)

# ----------------------------------------------------------------------------------------------
# 1. Lexicon (patterns on normalised text: lower case, no accents, apostrophes -> spaces)
#    Order = priority when two emotions have the same score.
# ----------------------------------------------------------------------------------------------
LEXICON = {
    "frustration": r"tu (ne )?comprends (rien|pas)|tu captes rien|t es nul|nul\b|bete\b|stupide|idiot|inutile|"
                   r"ca (ne )?marche pas|j en ai marre|ras le bol|ma fhamtini|ma fhamtich|ma fahem walo|"
                   r"ma katfham walo|ma katfhamch|nta ma fahem|ghbi|mkle5|mklekh|3yitini|3yiti|sda3tini|"
                   r"ما فاهم والو|ما فهمتيش|مافهمتيش|ما فهمتينيش|عييتيني|غبي|ما كتفهم|صدعتيني|مكلخ",
    "scam": r"arnaq|escroq|escroc|arnake|voleur|tnsab|ytnsab|nsab|nasab|chmata|chemta|chfar|faux papiers|"
            r"compteur trafique|kilometrage trafique|trafiqu|mzawr|mzour|نصاب|نصب|شفار|شماته|مزور|يتنصب",
    "worry": r"peur|inquiet|stress|angoiss|anxie|m9ele9|m9al9|mqel9|khayf|khayef|kankhaf|kan khaf|tkhle3t|"
             r"tal3a liya|مقلق|متقلق|قلقان|خايف|كنخاف|تخلعت",
    "money_stress": r"pas les moyens|pas beaucoup d argent|petit budget|budget serre|fauche|ma3ndich bzaf|"
                    r"ma 3andich bzaf|flous 9lal|flouss 9lal|9lil lflous|m9tou3|ma kafinich|ma kaykfinich|"
                    r"ghir hadchi li 3andi|الفلوس قلال|ماعنديش بزاف|ما عنديش بزاف|مقطوع|غير هادشي لي عندي",
    "sadness": r"triste|decu|deception|dommage|malheureusement|degoute|m9hor|m9ehor|mqhour|7zin|hzin|"
               r"khsart|tkhsart|t9ehert|مقهور|حزين|خسرت|تقهرت",
    "beginner": r"premiere fois|1ere fois|jamais achete|debutant|je n y connais rien|connais rien|"
                r"awel mra|awl mra|ma3mri chrit|ma 3mri chrit|ma kan3ref walo|ma n3ref walo|"
                r"اول مره|ما عمري شريت|ما كنعرف والو",
    "confusion": r"je (ne )?comprends pas|j ai pas compris|pas bien compris|ca veut dire quoi|complique|"
                 r"ma fhamtch|ma fhemtch|chno ya3ni|chnou ya3ni|m3e9da|m3a9da|شنو يعني|مافهمتش|ما فهمتش|معقده",
    "urgency": r"urgent|au plus vite|rapidement|tout de suite|je suis presse|presse\b|daba daba|db db|deghya|"
               r"dghya|bzerba|mzrob|mezrob|daroori|ضروري|دغيا|بالزربه|مزروب|دابا دابا",
    "joy": r"genial|super\b|trop bien|top\b|content|heureu|excellent|parfait|ouf\b|far7an|fer7an|frhan|"
           r"zwin bzaf|wa3er|wa3ra|nadi\b|hamdoulah|hamdullah|lhamdulillah|tbarkallah|فرحان|واعر|ناضي|"
           r"الحمد لله|تبارك الله",
}
LEXICON_RE = {k: re.compile(B + r"(?:" + v + r")") for k, v in LEXICON.items()}
# For these feelings "pas peur" / "ma khayfch" means the opposite -> ignore the match
NEGATABLE = {"worry", "scam", "sadness", "joy", "urgency"}
NEGATION_BEFORE = re.compile(r"(?:\bpas|\bplus|\bjamais|\bmachi|\bmashi|ماشي|\bma)\s+(?:\S+\s+)?$")
INTENSIFIERS = re.compile(B + r"(tres|trop|vraiment|bzaf|bezzaf|wallah|jdn|بزاف|والله)(?![a-z])")

LABEL_FR = {"frustration": "frustration", "scam": "peur d'arnaque", "worry": "inquiétude",
            "money_stress": "budget serré", "sadness": "déception", "beginner": "premier achat",
            "confusion": "confusion", "urgency": "urgence", "joy": "joie"}

NAME_RE = re.compile(r"(?:je m appelle|mon nom est|moi c est|smiti|سميتي|اسمي)\s+([a-z\u0600-\u06ff]{2,20})")


@dataclass
class Emotion:
    name: str = None            # strongest feeling, None = neutral
    intensity: float = 0.0      # 1 = normal, up to 3 = very strong
    all: dict = field(default_factory=dict)    # every feeling found with its score
    source: str = None          # "lexicon" (word list, very precise) or "ml" (trained classifier, catches new phrasings)

    def to_dict(self):
        if not self.name:
            return None
        return {"name": self.name, "label": LABEL_FR[self.name], "intensity": self.intensity, "source": self.source}


def detect_emotion(text: str, use_ml: bool = True) -> Emotion:
    t = normalize(text)
    scores = {}
    for name, rx in LEXICON_RE.items():
        n = 0
        for m in rx.finditer(t):
            if name in NEGATABLE and NEGATION_BEFORE.search(t[:m.start()]):
                continue                                  # "j'ai pas peur" is not fear
            n += 1
        if n:
            scores[name] = n
    if not scores:
        # Hybrid: the word list found nothing -> ask the trained classifier (catches phrasings not in the list)
        model = _ml_model()
        if model is not None and use_ml:
            proba = model.predict_proba([text])[0]
            order = proba.argsort()[::-1]
            for i in order:
                label = model.classes_[i]
                if label != "none" and proba[i] >= ML_THRESHOLD and proba[i] == proba[order[0]]:
                    return Emotion(label, 1.0, {label: round(float(proba[i]), 2)}, "ml")
        return Emotion()
    best = max(scores, key=lambda k: (scores[k], -list(LEXICON).index(k)))   # tie -> priority order
    caps = sum(1 for w in re.findall(r"[A-Za-z]{3,}", text) if w.isupper())
    intensity = 1 + 0.5 * (len(INTENSIFIERS.findall(t)) + (text.count("!") >= 2) + (caps >= 2)
                           + bool(re.search(r"([a-z])\1\1", t)))         # "biiien", "nooon"
    return Emotion(best, min(intensity, 3.0), scores, "lexicon")


def detect_name(text: str):
    m = NAME_RE.search(normalize(text))
    if m and m.group(1) not in {"pas", "rien", "le", "la"}:
        return m.group(1).capitalize()
    return None


# ----------------------------------------------------------------------------------------------
# 2. Words to answer with (French + Darija Latin + Arabic script). Gender-neutral on purpose.
# ----------------------------------------------------------------------------------------------
OPENERS = {
    "frustration": {
        "fr": ["Désolé, je n'ai pas été clair. Reprenons simplement.", "Vous avez raison, je me suis mal exprimé. Je recommence plus simplement."],
        "darija": ["Sma7 liya, ma kontch wad7. Yallah n3awdo b chwiya.", "3andek l7e9, sma7 liya. Ghadi nchar7 b tari9a sahla."],
        "darija_ar": ["سمح ليا، ما كنتش واضح. يالاه نعاودو بشوية."],
    },
    "scam": {
        "fr": ["Vous avez raison d'être prudent : les arnaques existent, mais on peut s'en protéger."],
        "darija": ["3andek l7e9 tkoun 7adi, kaynin nassaba. Walakin kayna tari9a bach t7mi rassek."],
        "darija_ar": ["عندك الحق تكون حاضي، كاينين النصابة. ولكن كاينة طريقة باش تحمي راسك."],
    },
    "worry": {
        "fr": ["C'est normal d'être inquiet pour un achat aussi important. On va vérifier ensemble, étape par étape.",
               "Je comprends, acheter une voiture stresse tout le monde. On avance ensemble, calmement."],
        "darija": ["Ma t9le9ch, normal. Ghadi nchoufo kolchi m3a ba3d, b chwiya b chwiya."],
        "darija_ar": ["ما تقلقش، نورمال. غادي نشوفو كلشي مع بعض، بشوية بشوية."],
    },
    "money_stress": {
        "fr": ["Un petit budget, ce n'est pas un problème : il y a de bonnes voitures à tous les prix. L'important est de ne pas payer trop cher."],
        "darija": ["Budget sghir machi mochkil, kaynin tomobilat mzyanin f kol taman. L'mohim ma tkhallsch kter mn l7e9."],
        "darija_ar": ["البيدجي الصغير ماشي مشكل، كاينين طوموبيلات مزيانين فكل ثمن. المهم ما تخلصش كثر من الحق."],
    },
    "sadness": {
        "fr": ["Je comprends que ce soit décevant.", "Ce n'est pas agréable, je comprends."],
        "darija": ["Fhemtek, ma3lich. Kolchi kayt9ad."],
        "darija_ar": ["فهمتك، ماعليش. كلشي كيتقاد."],
    },
    "beginner": {
        "fr": ["Pas de souci, tout le monde commence un jour. Je vais vous expliquer simplement."],
        "darija": ["Ma kayn mochkil, kolna bdina mn chi nhar. Ghadi nchar7 lik b sahel."],
        "darija_ar": ["ما كاين مشكل، كلنا بدينا من شي نهار. غادي نشرح ليك بالساهل."],
    },
    "confusion": {
        "fr": ["Pas de souci, je vais faire plus simple."],
        "darija": ["Ma kayn mochkil, ghadi nchar7 b tari9a sahla."],
        "darija_ar": ["ما كاين مشكل، غادي نشرح بطريقة ساهلة."],
    },
    "urgency": {
        "fr": ["Je vais droit au but."],
        "darija": ["Safi, direct l lmawdou3."],
        "darija_ar": ["صافي، ديريكت للموضوع."],
    },
    "joy": {
        "fr": ["Ça fait plaisir de vous voir motivé !"],
        "darija": ["Zwin, tbarkallah 3lik !"],
        "darija_ar": ["زوين، تبارك الله عليك!"],
    },
}

SAFETY_TIPS = ("**Pour éviter les arnaques :**\n"
               "• Ne versez **jamais d'avance** (« l3arboun ») avant d'avoir vu la voiture et les papiers.\n"
               "• Le nom sur la **carte grise** doit être celui du vendeur ; vérifiez la **vignette** et le dédouanement.\n"
               "• Comparez le **numéro de châssis** de la carte grise avec celui gravé sur la voiture.\n"
               "• Demandez si la voiture est encore sous **crédit (gage)** et vérifiez-le.\n"
               "• Faites l'essai et l'inspection chez **votre** mécanicien, pas celui du vendeur.\n"
               "• Un prix **beaucoup trop bas** est souvent un piège : envoyez-moi l'annonce, je vous dis si c'est suspect.")

BEGINNER_STEPS = ("**Les 5 étapes d'un premier achat :**\n"
                  "1. Fixez un **budget total** : prix + assurance + vignette + mutation + ~5 % pour l'entretien.\n"
                  "2. Choisissez un **modèle courant** (Dacia, Renault, Peugeot, Hyundai…) : pièces moins chères, revente facile.\n"
                  "3. Vérifiez le **prix** de l'annonce avec moi.\n"
                  "4. Faites **inspecter** la voiture par un mécanicien et faites un essai.\n"
                  "5. Vérifiez les **papiers**, puis faites la **mutation** (changement de propriétaire).")

CHEAP_RELIABLE = ("Avec un petit budget, les voitures les plus sûres sont les **modèles très courants** : Dacia Logan, "
                  "Sandero, Renault Clio, Peugeot 206/208, Hyundai i10, Kia Picanto, Fiat Palio. Pièces pas chères et "
                  "faciles à revendre. Dites-moi votre **budget** (ex : « 5 mlyon ») et je vous propose des idées.")

EXAMPLES_TO_COPY = ("Voici des phrases que je comprends à coup sûr, copiez celle qui vous convient :\n"
                    "• « Combien vaut une Clio 2017 ? »\n"
                    "• « Logan 2018, 120 000 km, 9 mlyon, wach nchriha ? »\n"
                    "• « bghit tomobil b 8 mlyon »\n"
                    "• « Logan wla Sandero ? »\n"
                    "Vous pouvez aussi utiliser le formulaire **Vérifier une annonce**, qui fait la même analyse sans discussion.")

SUPPORT_NO_TASK = {     # the user only expresses a feeling (no car task): support + a next step
    "frustration": EXAMPLES_TO_COPY,
    "scam": SAFETY_TIPS,
    "worry": BEGINNER_STEPS + "\n\nPar quoi voulez-vous commencer : votre **budget**, ou une **annonce** à vérifier ?",
    "beginner": BEGINNER_STEPS + "\n\nPar quoi voulez-vous commencer : votre **budget**, ou une **annonce** à vérifier ?",
    "money_stress": CHEAP_RELIABLE,
    "sadness": "Une bonne occasion arrive souvent quand on ne se précipite pas. Quand vous trouvez une autre "
               "annonce, envoyez-la-moi et je la vérifie.",
    "confusion": "Je peux estimer le prix d'une voiture, vérifier une annonce, proposer des voitures pour un budget "
                 "ou comparer deux modèles. " + EXAMPLES_TO_COPY,
    "urgency": "Envoyez-moi directement l'annonce : **modèle, année, kilométrage et prix**, et je vous réponds tout de suite.",
    "joy": "Comment puis-je vous aider ? Je peux vérifier une annonce, estimer un prix ou proposer des voitures pour votre budget.",
}


# ----------------------------------------------------------------------------------------------
# 3. Adapt the answer
# ----------------------------------------------------------------------------------------------
def _pick(options, mood):
    """Random opener, but never the same one twice in a row (sounds less robotic)."""
    choices = [o for o in options if o != mood.get("last_opener")] or options
    choice = random.choice(choices)
    mood["last_opener"] = choice
    return choice


def _before_disclaimer(reply: str, extra: str, disclaimer: str) -> str:
    """Insert extra text just before the disclaimer (the disclaimer always stays last)."""
    if disclaimer in reply:
        head = reply.replace("\n\n" + disclaimer, "")
        return head + "\n\n" + extra + "\n\n" + disclaimer
    return reply + "\n\n" + extra


def _round(x, step=500):
    return int(round(x / step) * step)


def negotiation_plan(r: dict) -> dict:
    """Three numbers for the negotiation: first offer, target, walk-away price (never above the asking price)."""
    asking, fair, low, high = r["asking_price"], r["fair_price"], r["low"], r["high"]
    target = min(fair, asking * 0.97)
    # (a very cheap car is already under the usual range: the first offer must still stay below the target)
    opening = min(max(low * 0.97, target * 0.93), target * 0.96)
    walk_away = min(asking, max(target, (fair + high) / 2))
    return {"opening": _round(opening), "target": _round(target), "walk_away": _round(walk_away)}


def negotiation_text(r: dict) -> str:
    p = negotiation_plan(r)
    return ("**Comment négocier (sans vexer le vendeur)**\n"
            "• Commencez par un compliment sincère, puis parlez des **faits** : âge, kilométrage, prix du marché.\n"
            f"• Première offre : **{fmt_mad(p['opening'])}** · objectif : **{fmt_mad(p['target'])}** · "
            f"ne dépassez pas **{fmt_mad(p['walk_away'])}**.\n"
            f"• En darija : « Tomobil zwina, walakin taman ghali chwiya 3la had l3am w had lkilometrage. "
            f"Nkhalsek {fmt_mad(p['opening'])} daba ila bghiti. »\n"
            "• Restez calme et soyez prêt à partir : c'est votre meilleur argument.")


FR_TEXTS = {            # the French sentences used by adapt(); darija.py gives the same keys in Darija
    "OPENERS": OPENERS, "SAFETY": SAFETY_TIPS, "STEPS": BEGINNER_STEPS, "CHEAP": CHEAP_RELIABLE.split(" Dites-moi")[0],
    "EXAMPLES": EXAMPLES_TO_COPY, "SUPPORT": SUPPORT_NO_TASK, "NEGOTIATION": negotiation_text,
    "HELLO": "Enchanté, {name} !", "HELP": "Comment puis-je vous aider ?", "COMMA": ", ",
    "LOST": "Je n'arrive pas à comprendre cette demande, désolé{name}. ",
    "HONEST_JOY": "Je comprends que cette voiture vous plaise, mais je dois être honnête avec vous.",
    "HONEST": "Je préfère être honnête avec vous :",
    "MORE_ADS": "Ne vous découragez pas : il y a beaucoup d'autres annonces. Envoyez-moi la suivante et je la vérifie.",
    "GOOD_NEWS": "Bonne nouvelle !",
    "URGENT": "Même pressé, prenez **30 minutes** pour l'inspection : c'est ce qui évite les mauvaises surprises.",
    "FORM": "Si vous préférez, le formulaire **Vérifier une annonce** fait la même analyse sans discussion.",
}


def adapt(reply: str, emo: Emotion, mood: dict, language: str, intent: str, result_type, result,
          disclaimer: str, capabilities: str, pending: str = "", texts: dict = None) -> str:
    """Return the reply with emotional intelligence added. `mood` = the session memory (a dict).
    `texts` = the sentences to use (French by default, see darija.py for the others)."""
    x = texts or FR_TEXTS
    lang = language if language in ("fr", "darija", "darija_ar") else "fr"
    name = mood.get("name")
    feeling = emo.name
    if feeling == "frustration":
        mood["frustration"] = mood.get("frustration", 0) + 1
    if "beginner" in emo.all:                     # "first purchase" can come with another feeling (worry...)
        mood["beginner"] = True

    # --- the user only said their name ---
    if mood.pop("name_new", False):
        hello = x["HELLO"].format(name=name)
        if mood.get("unknown_now"):
            return hello + " " + x["HELP"] + "\n\n" + capabilities
        reply = hello + " " + reply

    # --- a feeling but no car task: support + a concrete next step (instead of "je n'ai pas compris") ---
    if mood.get("unknown_now") and feeling and feeling in x["SUPPORT"] and emo.source == "lexicon":
        support = x["SUPPORT"][feeling]
        if feeling == "scam":
            mood["tips_scam"] = True
        if feeling in ("worry", "beginner"):
            mood["tips_beginner"] = True
        if pending:                       # we were waiting for an answer: support first, then the question again
            support = x["SUPPORT"][feeling] if feeling in ("scam", "money_stress") else ""
            return (_pick(x["OPENERS"][feeling][lang], mood) + ("\n\n" + support if support else "") + pending).strip()
        return _pick(x["OPENERS"][feeling][lang], mood) + "\n\n" + support

    # --- misunderstood several times in a row: change strategy, give examples to copy ---
    if mood.get("unknown_now") and mood.get("unknown_streak", 0) >= 2:
        return x["LOST"].format(name=x["COMMA"] + name if name else "") + x["EXAMPLES"]

    opener = ""
    if feeling and intent not in ("greeting", "thanks"):
        opener = _pick(x["OPENERS"][feeling][lang], mood)
        if name and feeling in ("worry", "frustration", "sadness", "scam") and not opener.startswith(name):
            opener = name + x["COMMA"] + opener[0].lower() + opener[1:]

    # --- bad / good news said the human way (evaluation results) ---
    if result_type == "evaluation" and result:
        decision = result.get("decision")
        if decision == "Ne pas acheter":
            soft = x["HONEST_JOY"] if feeling == "joy" else x["HONEST"]
            opener = soft if not opener or feeling == "joy" else opener + " " + soft
            reply = _before_disclaimer(reply, x["MORE_ADS"], disclaimer)
        elif decision == "Acheter" and not opener:
            opener = x["GOOD_NEWS"]
        if decision == "Négocier":
            reply = _before_disclaimer(reply, x["NEGOTIATION"](result), disclaimer)
        if feeling == "urgency":
            reply = _before_disclaimer(reply, x["URGENT"], disclaimer)

    # --- useful tips, given once per conversation. Only when the precise word list found the feeling:
    #     a guess of the ML model changes the tone (opener) but never adds long blocks of advice ---
    sure = emo.source == "lexicon"
    if feeling == "scam" and sure and not mood.get("tips_scam"):
        mood["tips_scam"] = True
        if result_type:
            reply = _before_disclaimer(reply, x["SAFETY"], disclaimer)
        else:                                     # the bot asks a question: tips first, question last
            reply = x["SAFETY"] + "\n\n" + reply
    if sure and ("beginner" in emo.all or (feeling == "worry" and result_type)) and not mood.get("tips_beginner"):
        mood["tips_beginner"] = True
        if result_type:
            reply = _before_disclaimer(reply, x["STEPS"], disclaimer)
        else:                                     # the bot asks a question: tips first, question last
            reply = x["STEPS"] + "\n\n" + reply

    if feeling == "money_stress" and sure and not result_type and not mood.get("tips_money"):
        mood["tips_money"] = True                 # reliable cheap models first, then the bot's question
        reply = x["CHEAP"] + "\n\n" + reply

    # --- frustration that repeats: offer the simpler way ---
    if feeling == "frustration" and mood.get("frustration", 0) >= 2 and not result_type:
        reply += "\n\n" + x["FORM"]

    return (opener + "\n\n" + reply) if opener else reply
