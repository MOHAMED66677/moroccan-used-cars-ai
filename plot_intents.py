"""
Redraw the two chatbot charts of the "Données & modèles" page from the CURRENT data and scores.

Usage (from the project folder), after train_intents.py:
    python plot_intents.py

It does not change the chatbot: the saved model is not touched.
  figures/11_intent_confusion_matrix.png   80/20 split of intents.csv (same split as train_intents.py)
  figures/12_intent_accuracy.png           scores of models/intent_report.json
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import train_test_split

from chatbot.intents import build_pipeline, load_intents

FIG = Path(__file__).resolve().parent / "figures"
report = json.loads((FIG.parent / "models" / "intent_report.json").read_text(encoding="utf-8"))
BLUE, TEXT, TEXT2 = "#257de0", "#191919", "#666666"
LABELS = {"greeting": "Salutation", "budget_search": "Recherche budget", "evaluate_listing": "Évaluer annonce", "predict_price": "Estimer prix",
          "explain_factors": "Expliquer facteurs", "compare_cars": "Comparer voitures", "depreciation": "Décote", "best_city": "Où acheter",
          "thanks": "Remerciement", "unknown": "Inconnu"}
pct = lambda v: f"{v * 100:.1f} %".replace(".", ",").replace(",0 %", " %")

# ---------- 11. confusion matrix ----------
df = load_intents()
missing = set(df["intent"]) ^ set(LABELS)
assert not missing, f"labels to add or remove: {missing}"
train, test = train_test_split(df, test_size=0.2, stratify=df["intent"], random_state=42)
pred = build_pipeline().fit(train["text"], train["intent"]).predict(test["text"])
accuracy = (pred == test["intent"]).mean()
assert abs(accuracy - report["split_accuracy"]) < 0.001, "run train_intents.py first: the report is older than intents.csv"
cm = confusion_matrix(test["intent"], pred, labels=list(LABELS))

fig, ax = plt.subplots(figsize=(9.5, 8))
ax.imshow(cm, cmap=LinearSegmentedColormap.from_list("blues", ["#ffffff", BLUE]))
ax.set_xticks(range(len(LABELS)), LABELS.values(), rotation=35, ha="right")
ax.set_yticks(range(len(LABELS)), LABELS.values())
for i, j in zip(*cm.nonzero()):
    ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=11, color="white" if cm[i, j] > cm.max() / 2 else TEXT)
ax.set_xlabel("Intention prédite", color=TEXT2); ax.set_ylabel("Vraie intention", color=TEXT2)
ax.set_title(f"Matrice de confusion ({len(test)} phrases de test, accuracy {pct(accuracy)})", loc="left", fontweight="bold")
ax.spines[:].set_visible(False)
fig.savefig(FIG / "11_intent_confusion_matrix.png", dpi=200, bbox_inches="tight")

# ---------- 12. scores ----------
bars = [(f"Phrases écrites à la main ({report['manual_n']})", report["manual_accuracy"], BLUE),
        (f"Messages nouveaux réalistes ({report['heldout_v2_n']})", report["heldout_v2_accuracy"], BLUE),
        ("Split 80/20", report["split_accuracy"], BLUE),
        ("Validation croisée (5 plis)", report["cv_accuracy"], BLUE),
        ("Mots seuls, sans caractères (CV)", report["words_only_cv_accuracy"], "#b8b8b8")]
names, values, colors = zip(*bars)
fig, ax = plt.subplots(figsize=(9, 4))
for bar in ax.barh(names, values, color=colors, height=0.55):
    ax.annotate(pct(bar.get_width()), xy=(bar.get_width(), bar.get_y() + bar.get_height() / 2), xytext=(5, 0), textcoords="offset points", va="center", color=TEXT)
ax.set_xlim(0, 1.12); ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1], [f"{v} %" for v in range(0, 101, 20)]); ax.invert_yaxis()
ax.set_title("Accuracy du classifieur d'intentions", loc="left", fontweight="bold")
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="x", color="#e6e6e6"); ax.set_axisbelow(True)
fig.savefig(FIG / "12_intent_accuracy.png", dpi=200, bbox_inches="tight")
print(f"2 charts saved in {FIG.name}/ (split accuracy {accuracy:.2%}, {cm.sum() - cm.trace()} errors on {len(test)} sentences)")
worst = sorted(((int(cm[i, j]), list(LABELS.values())[i], list(LABELS.values())[j]) for i, j in zip(*cm.nonzero()) if i != j), reverse=True)
print("most frequent confusions (true -> predicted):", worst[:6])
