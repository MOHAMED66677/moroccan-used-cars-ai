"""
Re-train the intent classifier after editing intents.csv, and measure it honestly.

Usage (from the project folder):
    python train_intents.py

It trains on all sentences of intents.csv, saves models/intent_model.joblib, and reports:
  * 5-fold cross-validation on the training sentences (optimistic: many come from templates)
  * accuracy on intents_test_manual.csv  (56 hand-written sentences, never trained on)
  * accuracy on intents_test_v2.csv      (100 realistic chat messages, never trained on)  <- the honest number
  * the same two test sets with 2 random typos per sentence
The numbers are saved in models/intent_report.json (shown on the website's "Données & modèles" page).
"""
import json
import random

import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

from chatbot.intents import INTENT_MODEL_PATH, add_typo, build_pipeline, load_intents, train_and_save

df = load_intents()
tests = {name: pd.read_csv(f"{name}.csv", encoding="utf-8") for name in ("intents_test_manual", "intents_test_v2")}
for name, t in tests.items():               # safety: a test sentence must never be in the training data
    leak = t["text"].str.lower().isin(df["text"].str.lower()).sum()
    assert leak == 0, f"{leak} sentences of {name} are in intents.csv"

cv = cross_val_score(build_pipeline(), df["text"], df["intent"], cv=StratifiedKFold(5, shuffle=True, random_state=42))
tr, te = train_test_split(df, test_size=0.2, stratify=df["intent"], random_state=42)
split_acc = (build_pipeline().fit(tr["text"], tr["intent"]).predict(te["text"]) == te["intent"]).mean()

model = train_and_save()
print(f"Trained on {len(df)} sentences, {df['intent'].nunique()} intents -> {INTENT_MODEL_PATH}")
print(df["intent"].value_counts().to_string())
print(f"\n5-fold cross-validation: {cv.mean():.1%} ± {cv.std():.1%}   (80/20 split: {split_acc:.1%})")

report = {"n_sentences": int(len(df)), "n_intents": int(df["intent"].nunique()), "split_accuracy": round(float(split_acc), 4),
          "cv_accuracy": round(float(cv.mean()), 4), "cv_std": round(float(cv.std()), 4)}
rng = random.Random(1)
for name, t in tests.items():
    pred = model.predict(t["text"])
    acc = (pred == t["intent"]).mean()
    noisy = [add_typo(add_typo(x, rng), rng) for x in t["text"]]
    acc_typo = (model.predict(noisy) == t["intent"]).mean()
    print(f"\n{name}: {acc:.1%} on {len(t)} unseen sentences  |  with 2 typos each: {acc_typo:.1%}")
    for text, true, p in zip(t["text"], t["intent"], pred):
        if true != p:
            print(f"  x '{text}' -> predicted {p}, expected {true}")
    key = "manual" if name == "intents_test_manual" else "heldout_v2"
    report[f"{key}_accuracy"] = round(float(acc), 4)
    report[f"{key}_typo_accuracy"] = round(float(acc_typo), 4)
    report[f"{key}_n"] = int(len(t))

# words only (no character n-grams), kept for the website/report comparison
words_only = build_pipeline()
words_only.steps[0][1].transformer_list.pop(1)            # remove the character n-grams
report["words_only_cv_accuracy"] = round(float(cross_val_score(
    words_only, df["text"], df["intent"], cv=StratifiedKFold(5, shuffle=True, random_state=42)).mean()), 4)
(INTENT_MODEL_PATH.parent / "intent_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("\nSaved models/intent_report.json:", report)
