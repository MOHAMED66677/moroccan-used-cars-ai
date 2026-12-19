"""
Intent classifier: TF-IDF + Logistic Regression (scikit-learn), trained on intents.csv.

Why two TF-IDF parts?
  * word n-grams (1-2 words): learn useful words/expressions ("bon prix", "chhal", "budget")
  * character n-grams (2-5 letters, inside words): robust to spelling variants, very common in
    Darija written in Latin letters ("chhal" / "ch7al" / "chal", "choukran" / "chokran")
"""
import random
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from .text_utils import normalize_for_intent

ROOT = Path(__file__).resolve().parent.parent
INTENTS_CSV = ROOT / "intents.csv"
INTENT_MODEL_PATH = ROOT / "models" / "intent_model.joblib"

# Below this probability we answer "unknown" (the bot is not sure what the user wants)
CONFIDENCE_THRESHOLD = 0.40


def build_pipeline() -> Pipeline:
    features = FeatureUnion([
        ("words", TfidfVectorizer(preprocessor=normalize_for_intent, ngram_range=(1, 2), sublinear_tf=True)),
        ("chars", TfidfVectorizer(preprocessor=normalize_for_intent, analyzer="char_wb", ngram_range=(2, 5),
                                  sublinear_tf=True)),
    ])
    # alpha = regularisation strength (small = the model can fit the examples closely)
    clf = LogisticRegression(alpha=0.1, max_iter=2000, class_weight="balanced")
    return Pipeline([("tfidf", features), ("clf", clf)])


def add_typo(text: str, rng: random.Random) -> str:
    """Make ONE realistic typo in a random word of 4+ letters: delete, double, swap or replace a letter
    (keyboard neighbours). People type fast on the phone, so the classifier should survive typos."""
    words = text.split()
    idx = [i for i, w in enumerate(words) if len(w) >= 4 and w.isalpha()]
    if not idx:
        return text
    i = rng.choice(idx)
    w = words[i]
    j = rng.randrange(1, len(w) - 1)
    op = rng.choice(("delete", "double", "swap", "replace"))
    if op == "delete":
        w = w[:j] + w[j + 1:]
    elif op == "double":
        w = w[:j] + w[j] + w[j:]
    elif op == "swap":
        w = w[:j] + w[j + 1] + w[j] + w[j + 2:]
    else:
        near = {"a": "zq", "z": "ae", "e": "zr", "r": "et", "t": "ry", "y": "tu", "u": "yi", "i": "uo", "o": "ip",
                "q": "as", "s": "qd", "d": "sf", "f": "dg", "g": "fh", "h": "gj", "j": "hk", "k": "jl", "l": "km",
                "m": "ln", "w": "xq", "x": "wc", "c": "xv", "v": "cb", "b": "vn", "n": "bm"}
        w = w[:j] + rng.choice(near.get(w[j], w[j])) + w[j + 1:]
    words[i] = w
    return " ".join(words)


def augment(df: pd.DataFrame, copies: int = 2, seed: int = 0) -> pd.DataFrame:
    """Data augmentation: add `copies` noisy versions (with a typo) of every training sentence."""
    rng = random.Random(seed)
    noisy = [{"text": add_typo(t, rng), "intent": y} for _ in range(copies) for t, y in zip(df["text"], df["intent"])]
    return pd.concat([df[["text", "intent"]], pd.DataFrame(noisy)], ignore_index=True).drop_duplicates("text")


# Real ways of writing the same Darija sound in Latin letters (arabizi). Not random noise: users really
# write "chhal" / "shhal", "7" / "h", "9" / "q", "3" / "a", "ou" / "o". Digits are swapped only INSIDE words
# ("ch7al" -> "chhal") so numbers like "golf 7" or "9 mlyon" never change.
DARIJA_SWAPS = [(r"ch", "sh"), (r"sh", "ch"), (r"(?<=[a-z])7|7(?=[a-z])", "h"),
                (r"(?<=[a-z])9|9(?=[a-z])", "q"), (r"q", "9"),
                (r"(?<=[a-z])3(?=[a-z])", "a"), (r"ou", "o"), (r"(?<![a-z])l(?=[a-z]{3})", "el")]


def darija_variant(text: str, rng: random.Random) -> str:
    """One alternative spelling of a Darija sentence (2 random swaps among those that apply)."""
    import re
    t = text.lower()
    options = [(a, b) for a, b in DARIJA_SWAPS if re.search(a, t)]
    for a, b in rng.sample(options, min(2, len(options))):
        t = re.sub(a, b, t)
    return t


def augment_darija(df: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """Add one spelling variant of every Darija (Latin letters) sentence."""
    rng = random.Random(seed)
    da = df[df["lang"].isin(["da", "mix"])] if "lang" in df else df
    extra = pd.DataFrame({"text": [darija_variant(t, rng) for t in da["text"]], "intent": da["intent"].values})
    return pd.concat([df, extra], ignore_index=True).drop_duplicates("text")


def load_intents(path=INTENTS_CSV) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8").dropna(subset=["text", "intent"])
    return df.drop_duplicates(subset=["text"])


def train_and_save(path=INTENTS_CSV, out=INTENT_MODEL_PATH) -> Pipeline:
    # Experiment (v2): training on extra copies with typos (augment()) did NOT help: 5-fold CV fell from
    # 84.3 % to 82.9 % and typo accuracy only rose ~1 point. The character n-grams already make the
    # classifier robust to typos (96 % -> 93 % on the manual test with 2 typos per sentence), so we keep
    # the simpler model. add_typo() is still used to MEASURE typo robustness in train_intents.py.
    # Experiment (v4): REAL Darija spelling variants (augment_darija: chhal/shhal, 7/h, 9/q...) DID help:
    # held-out chat messages 94 % -> 96 %, same messages written with other spellings 91 % -> 93 %. Kept.
    df = augment_darija(load_intents(path))
    model = build_pipeline().fit(df["text"], df["intent"])
    out.parent.mkdir(exist_ok=True)
    joblib.dump(model, out)
    return model


class IntentClassifier:
    def __init__(self, path=INTENT_MODEL_PATH):
        if not Path(path).exists():          # first run: train it from intents.csv
            train_and_save(out=path)
        self.model = joblib.load(path)

    def predict(self, text: str):
        """Return (intent, confidence). Low confidence -> 'unknown'."""
        proba = self.model.predict_proba([text])[0]
        best = proba.argmax()
        intent, conf = self.model.classes_[best], float(proba[best])
        if conf < CONFIDENCE_THRESHOLD:
            return "unknown", conf
        return intent, conf
