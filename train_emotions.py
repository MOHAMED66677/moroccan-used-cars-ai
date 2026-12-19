"""
Train the emotion classifier (the "ML" half of the hybrid emotion detector) and measure it honestly.

    python chatbot/make_emotions.py     # (re)writes emotions.csv
    python train_emotions.py            # trains models/emotion_model.joblib

Hybrid detector (chatbot/emotions.py): the word list (lexicon) is tried first because it is very precise;
if it finds nothing, the trained classifier decides, but only when it is sure enough (ML_THRESHOLD).
Reported: lexicon alone vs hybrid, on emotions_test.csv and on emotions_test_v2.csv (64 new phrasings,
never used to write the lexicon nor the training data).
"""
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from chatbot import emotions
from chatbot.intents import build_pipeline

train = pd.read_csv("emotions.csv", encoding="utf-8")
tests = {n: pd.read_csv(f"{n}.csv", encoding="utf-8") for n in ("emotions_test", "emotions_test_v2")}
for n, t in tests.items():
    assert not t["text"].str.lower().isin(train["text"].str.lower()).any(), f"test sentences of {n} leaked into training"

# choose the confidence threshold with cross-validation on the TRAINING data only
proba = cross_val_predict(build_pipeline(), train["text"], train["emotion"], cv=StratifiedKFold(5, shuffle=True, random_state=0),
                          method="predict_proba")
classes = np.array(sorted(train["emotion"].unique()))
best_thr, best_acc = None, -1
for thr in np.arange(0.25, 0.75, 0.05):
    pred = [classes[p.argmax()] if classes[p.argmax()] != "none" and p.max() >= thr else "none" for p in proba]
    acc = (np.array(pred) == train["emotion"].values).mean()
    if acc > best_acc:
        best_thr, best_acc = round(float(thr), 2), acc
print(f"Training sentences: {len(train)} | CV accuracy (ML alone, best threshold {best_thr}): {best_acc:.1%}")

model = build_pipeline().fit(train["text"], train["emotion"])
joblib.dump(model, emotions.EMOTION_MODEL_PATH)
emotions.ML_THRESHOLD = best_thr
emotions._ml.update(model=model, loaded=True)

report = {"n_train": int(len(train)), "cv_accuracy_ml": round(float(best_acc), 4), "threshold": best_thr}
for n, t in tests.items():
    lex = [emotions.detect_emotion(x, use_ml=False).name or "none" for x in t["text"]]
    hyb = [emotions.detect_emotion(x).name or "none" for x in t["text"]]
    a_lex, a_hyb = (np.array(lex) == t["emotion"]).mean(), (np.array(hyb) == t["emotion"]).mean()
    false_alarm = np.mean([h != "none" for h, y in zip(hyb, t["emotion"]) if y == "none"])
    print(f"{n}: lexicon alone {a_lex:.1%} -> hybrid {a_hyb:.1%}  (false alarms on neutral sentences: {false_alarm:.0%})")
    for x, y, h in zip(t["text"], t["emotion"], hyb):
        if y != h:
            print(f"   x {x!r}: expected {y}, got {h}")
    report[n] = {"lexicon": round(float(a_lex), 4), "hybrid": round(float(a_hyb), 4), "false_alarm": round(float(false_alarm), 4)}
open("models/emotion_report.json", "w", encoding="utf-8").write(json.dumps(report, indent=2))
print("threshold to put in chatbot/emotions.py ML_THRESHOLD:", best_thr)
