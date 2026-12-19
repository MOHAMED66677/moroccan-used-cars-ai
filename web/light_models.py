"""
light_models.py — the three trained models, evaluated with NumPy only (no scikit-learn, no XGBoost).

The online version of the site runs in the visitor's browser (Pyodide). To keep the download small, the trained
models are exported to plain arrays (web/build.py) and evaluated here. It is the SAME model: build.py checks that
the results match the originals before publishing.
"""
import json
import math
import re
import sys
import types
from pathlib import Path

import numpy as np


class LightXGB:
    """Gradient-boosted trees: follow every tree from its root to a leaf, then add the leaves."""

    def __init__(self, z):
        self.left, self.right = z["left"].astype(np.int64), z["right"].astype(np.int64)
        self.feat, self.cond = z["feat"].astype(np.int64), z["cond"].astype(np.float32)
        self.default_left, self.is_cat = z["default_left"].astype(bool), z["is_cat"].astype(bool)
        self.roots = z["roots"].astype(np.int64)
        self.cat_keys = np.cumsum(z["cat_keys_delta"].astype(np.int64))   # sorted (node * 2048 + category) pairs
        self.base = np.float32(z["base_score"])

    @staticmethod
    def matrix(X):
        cols = []
        for c in X.columns:
            if str(X[c].dtype) == "category":
                v = X[c].cat.codes.to_numpy().astype(np.float32)
                v[v < 0] = np.nan                                       # unknown category = missing value
            else:
                v = X[c].to_numpy(dtype=np.float32)
            cols.append(v)
        return np.column_stack(cols)

    def predict(self, X):
        M = self.matrix(X)
        rows = np.arange(len(M))[:, None]
        node = np.tile(self.roots, (len(M), 1))
        while True:
            inner = self.left[node] >= 0
            if not inner.any():
                break
            v = M[rows, self.feat[node]]
            miss = np.isnan(v)
            go_left = v < self.cond[node]
            cat = self.is_cat[node] & inner & ~miss
            if cat.any():                                               # category in the node's set -> right
                key = node[cat] * 2048 + v[cat].astype(np.int64)
                pos = np.minimum(np.searchsorted(self.cat_keys, key), len(self.cat_keys) - 1)
                go_left[cat] = self.cat_keys[pos] != key
            go_left = np.where(miss, self.default_left[node], go_left)
            node = np.where(inner, np.where(go_left, self.left[node], self.right[node]), node)
        leaves = np.concatenate([np.full((len(M), 1), self.base, np.float32), self.cond[node]], axis=1)
        return np.cumsum(leaves, axis=1, dtype=np.float32)[:, -1]       # same order and precision as XGBoost


class LightTextClassifier:
    """TF-IDF (words 1-2 + characters 2-5) followed by logistic regression."""
    TOKEN = re.compile(r"(?u)\b\w\w+\b")

    def __init__(self, z, normalize):
        self.normalize = normalize
        self.vocab = [{t: i for i, t in enumerate(json.loads(str(z[k])))} for k in ("words", "chars")]
        self.idf = [z["idf_words"].astype(np.float64), z["idf_chars"].astype(np.float64)]
        self.coef, self.intercept = z["coef"].astype(np.float64), z["intercept"].astype(np.float64)
        self.classes_ = np.array(json.loads(str(z["classes"])), dtype=object)

    def _words(self, t):
        tok = self.TOKEN.findall(t)
        return tok + [a + " " + b for a, b in zip(tok, tok[1:])]

    @staticmethod
    def _chars(t):
        out = []
        for w in t.split():
            w = f" {w} "
            for n in range(2, 6):
                out.append(w[:n])
                if len(w) <= n:                                          # a short word is counted only once
                    break
                out += [w[i:i + n] for i in range(1, len(w) - n + 1)]
        return out

    def predict_proba(self, texts):
        res = []
        for text in texts:
            t, score, shift = self.normalize(text), self.intercept.copy(), 0
            for grams, vocab, idf in zip((self._words(t), self._chars(t)), self.vocab, self.idf):
                counts = {}
                for g in grams:
                    j = vocab.get(g)
                    if j is not None:
                        counts[j] = counts.get(j, 0) + 1
                if counts:
                    j = np.fromiter(counts, int)
                    x = (1 + np.log(np.array([counts[k] for k in counts], float))) * idf[j]
                    score += self.coef[:, shift + j] @ (x / math.sqrt(float(x @ x)))
                shift += len(vocab)
            e = np.exp(score - score.max())
            res.append(e / e.sum())
        return np.array(res)

    def predict(self, texts):
        return self.classes_[self.predict_proba(texts).argmax(axis=1)]


def load(path):
    """Replacement for joblib.load: 'models/x_model.joblib' -> the light version 'x.npz' next to this file."""
    name = Path(path).stem.replace("_model", "")
    z = np.load(Path(__file__).resolve().parent / f"{name}.npz")
    if name != "price":
        from chatbot.text_utils import normalize_for_intent
        return LightTextClassifier(z, normalize_for_intent)
    b = json.loads(str(z["bundle"]))
    b["median_km_by_age"] = {int(k): v for k, v in b["median_km_by_age"].items()}
    b["model"] = LightXGB(z)
    return b


def install():
    """Let `import joblib` / `import sklearn...` work without those libraries (training is not needed online)."""
    jb = types.ModuleType("joblib"); jb.load = load
    sys.modules["joblib"] = jb
    for mod, names in {"sklearn": [], "sklearn.feature_extraction": [], "sklearn.feature_extraction.text": ["TfidfVectorizer"],
                       "sklearn.linear_model": ["LogisticRegression"], "sklearn.pipeline": ["FeatureUnion", "Pipeline"]}.items():
        m = types.ModuleType(mod)
        for n in names:
            setattr(m, n, type(n, (), {}))
        sys.modules[mod] = m
