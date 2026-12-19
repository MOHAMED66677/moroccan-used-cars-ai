"""
Moroccan Used Cars AI — backend (FastAPI). Everything runs locally, no external API.

Run:
    uvicorn app:app --reload
Then open http://127.0.0.1:8000  (website)  or  http://127.0.0.1:8000/docs  (API documentation).

Pages:  /  (accueil)   /verifier   /chat   /a-propos

Endpoints:
    POST /api/chat       {"message": "...", "session_id": "..."}   -> chatbot answer
    POST /api/predict    car details                                -> fair price + range
    POST /api/evaluate   car details + asking_price                 -> verdict + recommendation
    GET  /api/budget     ?budget=80000&fuel=Diesel                  -> cars that fit the budget
    GET  /api/catalog                                               -> brands / models / cities (for forms)
    GET  /api/about                                                 -> scores of the models + data summary
"""
import csv
import json
from pathlib import Path

from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from chatbot import templates as T
from chatbot.manager import ConversationManager
from chatbot.text_utils import display_name

app = FastAPI(title="Moroccan Used Cars AI", description="Conseiller IA pour voitures d'occasion au Maroc", version="1.0")

# Loaded once at start-up (models + data): ~1 second
bot = ConversationManager()

ROOT = Path(__file__).resolve().parent
PAGES = ROOT / "static" / "pages"
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
app.mount("/figures", StaticFiles(directory=ROOT / "figures"), name="figures")


# ----------------------------------------------------------------------------------------------
# Website pages (plain HTML files, the JavaScript calls the /api endpoints)
# ----------------------------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
def page_home():
    return FileResponse(PAGES / "index.html")


@app.get("/verifier", include_in_schema=False)
def page_check():
    return FileResponse(PAGES / "verifier.html")


@app.get("/chat", include_in_schema=False)
def page_chat():
    return FileResponse(PAGES / "chat.html")


@app.get("/a-propos", include_in_schema=False)
def page_about():
    return FileResponse(PAGES / "a-propos.html")


# ----------------------------------------------------------------------------------------------
# Request bodies (pydantic checks the types and returns clear errors)
# ----------------------------------------------------------------------------------------------
class ChatIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)
    session_id: Optional[str] = None
    darija: bool = True             # answer in Darija when the user writes Darija (chatbot/darija.py)


class CarIn(BaseModel):
    brand: str
    model: str
    year: int = Field(..., ge=1980, le=2025)
    mileage_km: Optional[int] = Field(None, ge=0, le=1_000_000)
    fuel: Optional[str] = None          # Diesel / Petrol / Hybrid / Electric / LPG
    gearbox: Optional[str] = None       # Manual / Automatic
    city: Optional[str] = None


class ListingIn(CarIn):
    asking_price: float = Field(..., gt=1000, lt=10_000_000)


def _check_car(car: CarIn) -> dict:
    """Make sure brand and model exist in our data (case-insensitive) and return a clean dict."""
    d = car.model_dump()
    models = bot.catalog.models_by_brand
    brand = next((b for b in models if b.lower() == d["brand"].lower()), None)
    if not brand:
        raise HTTPException(422, f"Marque inconnue : {d['brand']}")
    model = next((m["name"] for m in models[brand] if m["name"].lower() == d["model"].lower()), None)
    if not model:
        raise HTTPException(422, f"Modèle inconnu pour {brand} : {d['model']}")
    d["brand"], d["model"] = brand, model
    return d


# ----------------------------------------------------------------------------------------------
# Endpoints
# ----------------------------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/chat")
def chat(body: ChatIn):
    return bot.handle(body.message, body.session_id, darija=body.darija)


@app.get("/api/llm-status")
def llm_status():
    """Is the optional local LLM (Ollama + Atlas-Chat) running?"""
    return {"available": bot.llm.available(), "model": bot.llm.model}


@app.post("/api/predict")
def predict(car: CarIn):
    d = _check_car(car)
    r = bot.tools.predict_price(d)
    return {**r, "text": T.prediction(d, r)}


@app.post("/api/evaluate")
def evaluate(listing: ListingIn):
    d = _check_car(listing)
    price = d.pop("asking_price")
    r = bot.tools.evaluate_listing(d, price)
    return {**r, "text": T.evaluation(d, r)}


@app.get("/api/budget")
def budget(budget: float, fuel: Optional[str] = None, gearbox: Optional[str] = None, brand: Optional[str] = None):
    r = bot.tools.cars_in_budget(budget, fuel=fuel, gearbox=gearbox, brand=brand)
    return {**r, "text": T.budget(r)}


@app.get("/api/catalog")
def catalog():
    """Brands and their models (most common first) for the form drop-down lists."""
    out = []
    for b in sorted(bot.catalog.models_by_brand, key=lambda b: display_name(b).lower()):
        models = sorted(bot.catalog.models_by_brand[b], key=lambda m: -m["count"])
        out.append({"name": b, "label": display_name(b),
                    "models": [{"name": m["name"], "label": display_name(m["name"]), "count": m["count"]}
                               for m in models if m["count"] >= 3]})
    cities = sorted({c for _, c, _ in bot.catalog.city_patterns})
    return {"brands": out, "cities": cities}


# Report figures shown on the "About" page, with French captions
FIGURES = [
    ("01_price_distribution.png", "Distribution des prix", "Prix très asymétriques : on prédit log(prix)."),
    ("02_price_by_brand.png", "Prix par marque", "Land Rover, Audi et BMW en tête ; Fiat et Peugeot les moins chères."),
    ("03_price_vs_age.png", "Prix selon l'âge", "La variable la plus forte : une voiture perd ~40 % de sa valeur en 10 ans."),
    ("04_price_vs_mileage.png", "Prix selon le kilométrage", "Sous 50 000 km, prix plus bas : kilométrages sous-déclarés."),
    ("05_correlations.png", "Corrélations", "Âge et prix : corrélation de −0,80."),
    ("06_price_by_fuel_gearbox.png", "Carburant et boîte", "Les automatiques coûtent en médiane 2,5× plus cher."),
    ("07_listings_by_city.png", "Annonces par ville", "Casablanca concentre plus d'un quart des annonces."),
    ("08_model_comparison.png", "Comparaison des modèles", "XGBoost obtient la plus petite erreur."),
    ("09_predicted_vs_actual.png", "Prédit vs réel", "Les points suivent la diagonale : bonnes prédictions."),
    ("10_feature_importance.png", "Importance des variables", "L'âge et le modèle expliquent l'essentiel du prix."),
    ("11_intent_confusion_matrix.png", "Matrice de confusion (chatbot)", "Principale difficulté : reconnaître les messages hors sujet (« Inconnu »)."),
    ("12_intent_accuracy.png", "Accuracy du classifieur", "{cv} % en validation croisée, {new} % sur {n} messages nouveaux (français + darija)."),
]


def _read_csv(path: Path) -> list:
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


@app.get("/api/about")
def about():
    """Everything the 'Données & modèles' page needs, read from the files produced in Phases 1-3."""
    b = bot.tools.bundle
    models = [{"model": r["Modèle"], "mae": float(r["MAE (MAD)"]), "rmse": float(r["RMSE (MAD)"]), "r2": float(r["R²"]),
               "r2_log": float(r["R² (log)"]), "median_error_pct": float(r["Erreur médiane (%)"])}
              for r in _read_csv(ROOT / "figures" / "model_results.csv")]
    cleaning = [{"step": r["step"], "rows": int(r["rows"]), "removed": int(r["removed"])}
                for r in _read_csv(ROOT / "figures" / "cleaning_log.csv")]
    intent = json.loads((ROOT / "models" / "intent_report.json").read_text(encoding="utf-8"))
    scores = {"{cv}": f"{intent['cv_accuracy']:.0%}"[:-1], "{new}": f"{intent['heldout_v2_accuracy']:.0%}"[:-1], "{n}": str(intent["heldout_v2_n"])}

    def caption(text):                        # the scores in the captions always come from the report
        for key, value in scores.items():
            text = text.replace(key, value)
        return text

    data = bot.tools.data
    return {
        "dataset": {"name": "Moroccan Used Cars Dataset (MUCars-2024)", "source": "Mendeley Data",
                    "doi": "10.17632/vjrbcb2rrt.2", "license": "CC BY 4.0", "url": "https://data.mendeley.com/datasets/vjrbcb2rrt",
                    "raw_rows": cleaning[0]["rows"], "clean_rows": int(len(data)),
                    "brands": int(data["brand"].nunique()), "models": int(data.groupby(["brand", "model"]).ngroups),
                    "cities": int(data["city"].nunique()), "median_price": float(data["price"].median())},
        "cleaning": cleaning,
        "price_models": models,
        "best_model": "XGBoost",
        "cv_mae": b["cv_mae"],
        "price_range_coverage": 0.80,
        "intent": intent,
        "figures": [{"url": f"/figures/{f}", "title": t, "caption": caption(c)} for f, t, c in FIGURES],
    }
