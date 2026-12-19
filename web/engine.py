"""engine.py — answers the site's /api/... calls inside the browser, with the same chatbot code as app.py."""
import base64
import json
import pickle

import light_models

light_models.install()
from chatbot import templates as T                        # noqa: E402
from chatbot.manager import ConversationManager           # noqa: E402

bot = ConversationManager()
bot.llm.available = lambda: False                         # the optional Ollama model exists only on a computer


class ApiError(ValueError):
    pass


def chat(d):
    msg = str(d.get("message") or "")
    if not 1 <= len(msg) <= 500:
        raise ApiError("Le message doit contenir entre 1 et 500 caractères.")
    sid, saved = d.get("session_id"), d.get("_saved")
    if sid and saved and sid not in bot.sessions:          # the visitor changed page: restore the conversation
        try:
            bot.sessions[sid] = pickle.loads(base64.b64decode(saved))
        except Exception:
            pass                                           # unreadable state: simply start a new conversation
    r = bot.handle(msg, sid, darija=d.get("darija") is not False)
    r["_saved"] = base64.b64encode(pickle.dumps(bot.sessions[r["session_id"]])).decode()
    return r


def evaluate(d):
    models = bot.catalog.models_by_brand
    brand = next((b for b in models if b.lower() == str(d.get("brand", "")).lower()), None)
    if not brand:
        raise ApiError(f"Marque inconnue : {d.get('brand')}")
    model = next((m["name"] for m in models[brand] if m["name"].lower() == str(d.get("model", "")).lower()), None)
    if not model:
        raise ApiError(f"Modèle inconnu pour {brand} : {d.get('model')}")
    year, price, km = int(d["year"]), float(d["asking_price"]), d.get("mileage_km")
    if not 1980 <= year <= 2025 or not 1000 < price < 10_000_000 or (km is not None and not 0 <= int(km) <= 1_000_000):
        raise ApiError("Année, prix ou kilométrage hors limites.")
    car = {"brand": brand, "model": model, "year": year, "mileage_km": None if km is None else int(km),
           **{k: d.get(k) for k in ("fuel", "gearbox", "city")}}
    r = bot.tools.evaluate_listing(car, price)
    return {**r, "text": T.evaluation(car, r)}


def call(path, body):
    """-> JSON text {"status": 200 | 422, "data": ...}"""
    try:
        out = {"status": 200, "data": {"/api/chat": chat, "/api/evaluate": evaluate}[path](json.loads(body))}
    except (ApiError, KeyError, TypeError, ValueError) as e:
        out = {"status": 422, "data": {"detail": str(e) if isinstance(e, ApiError) else "Requête invalide."}}
    return json.dumps(out, ensure_ascii=False, default=lambda o: o.item())
