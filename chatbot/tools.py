"""
The 3 tools of the chatbot. Each tool returns a Python dict (data), never text:
the text is written by templates.py. This way the website form (Phase 4) can reuse the same tools.

  1. predict_price(car)                     -> fair price + range
  2. evaluate_listing(car, asking_price)    -> verdict, % difference, warnings, recommendation
  3. cars_in_budget(budget, preferences)    -> brands/models/years that fit the budget
  4. compare_cars(car_a, car_b)             -> price, value loss per year, popularity, side by side
  5. depreciation(car)                      -> how much value the car loses per year (+ in 3 years)
  6. best_city(car)                         -> in which cities this car is cheaper / has most listings
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

from car_price import PricePredictor, REFERENCE_YEAR, prepare_features
from .text_utils import display_name, fmt_mad, normalize


def fmt_km(x):
    return f"{x:,.0f} km".replace(",", " ")

ROOT = Path(__file__).resolve().parent.parent

# Thresholds used for the warnings (explained in the report)
VERY_HIGH_KM = 250_000     # km
VERY_OLD_AGE = 20          # years
SUSPICIOUS_LOW = 0.80      # asking price < 80% of the low end of the range -> "too good to be true"
OVERPRICED_MARGIN = 1.10   # above the high end of the range by more than 10% -> "don't buy"

# Car types for the budget search ("tomobil l l3ayla", "citadine", "4x4"...): a regex on "brand model".
# Hand-made lists of popular models in Morocco (a simple, explainable rule, not machine learning).
USAGE_MODELS = {
    "famille": r"logan mcv|lodgy|dokker|duster|kangoo|berlingo|partner|rifter|5008|3008|scenic|espace|touran|"
               r"sharan|caddy|tucson|sportage|sorento|santa fe|qashqai|x-trail|rav ?4|c4 picasso|zafira|doblo|"
               r"carnival|h-1|staria|passat|octavia|superb|kodiaq|tiguan|grand c4|grand scenic",
    "ville": r"clio|208|207|206|i ?10|i ?20|picanto|sandero|polo|ibiza|corsa|c3|c1|yaris|micra|panda|500|"
             r"swift|celerio|alto|rio|fiesta|twingo|up|aygo|getz|atos|spark|fabia|mini",
    "economique": r"logan|sandero|dokker|clio|208|301|i ?10|picanto|accent|symbol|celerio|alto|palio|uno|"
                  r"punto|c-elysee|elantra|bipper|fiesta|polo|ibiza",
    "suv": r"duster|tucson|sportage|touareg|tiguan|qashqai|x-trail|rav ?4|range rover|evoque|q3|q5|q7|x1|x3|"
           r"x5|3008|5008|kuga|santa fe|pajero|hilux|land cruiser|prado|captur|kadjar|koleos|creta|"
           r"glc|gle|ml|cx-5|outlander|ecosport|t-roc|c5 aircross|jeep|wrangler",
    "luxe": r"^(mercedes-benz|bmw|audi|land rover|porsche|lexus|volvo|jaguar|maserati|infiniti)",
    "premiere": r"logan|sandero|clio|208|i ?10|picanto|polo|ibiza|corsa|c3|yaris|accent|symbol|fiesta|punto",
}
USAGE_FR = {"famille": "familiale", "ville": "citadine", "economique": "économique", "suv": "SUV / 4x4",
            "luxe": "haut de gamme", "premiere": "première voiture"}


class CarTools:
    def __init__(self):
        self.predictor = PricePredictor()                 # XGBoost model from Phase 2
        self.bundle = self.predictor.bundle
        self.data = pd.read_csv(ROOT / "cars_clean.csv")  # listings, for the budget search

    # ------------------------------------------------------------------------------------------
    # Tool 1: predict_price
    # ------------------------------------------------------------------------------------------
    def predict_price(self, car: dict) -> dict:
        """car = {brand, model, year, [mileage_km, fuel, gearbox, city, ...]}"""
        r = self.predictor.predict(car)
        n = r["n_similar_listings"]
        if n < self.bundle["rare_threshold"]:
            reliability = "faible"
        elif n < self.bundle["uncommon_threshold"]:
            reliability = "moyenne"
        else:
            reliability = "bonne"
        r["reliability"] = reliability
        return r

    # ------------------------------------------------------------------------------------------
    # Tool 2: evaluate_listing
    # ------------------------------------------------------------------------------------------
    def evaluate_listing(self, car: dict, asking_price: float) -> dict:
        p = self.predict_price(car)
        fair, low, high = p["fair_price"], p["low"], p["high"]
        diff_pct = (asking_price - fair) / fair * 100
        used = p["car_used"]
        age = used["age"]

        # --- verdict, based on the 80% range learned in Phase 2 ---
        if asking_price < low:
            verdict = "Bonne affaire"
        elif asking_price <= high:
            verdict = "Prix correct"
        else:
            verdict = "Trop cher"

        # --- warnings ---
        warnings, risky = [], False
        if p["reliability"] == "faible":
            warnings.append(f"Modèle rare ({p['n_similar_listings']} annonces seulement dans nos données) : "
                            "l'estimation est moins fiable.")
        elif p["reliability"] == "moyenne":
            warnings.append(f"Modèle peu courant ({p['n_similar_listings']} annonces) : estimation à prendre avec prudence.")
        if used["mileage_km"] >= VERY_HIGH_KM:
            warnings.append(f"Kilométrage très élevé ({fmt_km(used['mileage_km'])}) : prévoir des frais d'entretien "
                            "(embrayage, distribution, suspensions).")
            risky = True
        typical_km = self.bundle["median_km_by_age"].get(age, self.bundle["median_km_global"])
        if car.get("mileage_km") and age >= 3 and used["mileage_km"] < 0.4 * typical_km:
            warnings.append("Kilométrage anormalement bas pour l'âge de la voiture : vérifiez qu'il est réel "
                            "(carnet d'entretien, contrôle technique).")
            risky = True
        if age >= VERY_OLD_AGE:
            warnings.append(f"Voiture très ancienne ({age} ans) : pièces, fiabilité et sécurité à vérifier.")
            risky = True
        if asking_price < SUSPICIOUS_LOW * low:
            warnings.append("Prix anormalement bas : méfiez-vous d'une arnaque, d'un accident caché ou de papiers "
                            "non en règle (dédouanement, vignette, carte grise).")
            risky = True
        if not car.get("mileage_km"):
            warnings.append(f"Kilométrage non précisé : j'ai supposé {fmt_km(used['mileage_km'])}, le kilométrage "
                            "habituel pour cet âge.")

        # --- recommendation: Buy / Negotiate / Don't buy ---
        if verdict == "Trop cher" and asking_price > high * OVERPRICED_MARGIN:
            decision = "Ne pas acheter"
        elif verdict == "Trop cher":
            decision = "Négocier"
        elif risky:
            decision = "Négocier"          # good price but risks -> inspect and negotiate before buying
        elif diff_pct > 5:
            decision = "Négocier"          # normal range but above the fair price -> negotiate down
        else:
            decision = "Acheter"

        reasons = []
        if diff_pct >= 0:
            reasons.append(f"Le prix demandé est {diff_pct:.0f} % au-dessus du prix juste estimé.")
        else:
            reasons.append(f"Le prix demandé est {abs(diff_pct):.0f} % en dessous du prix juste estimé.")
        reasons.append(f"Pour une voiture comparable, 80 % des annonces se situent entre {fmt_mad(low)} et {fmt_mad(high)}.")
        if decision == "Négocier" and (verdict == "Trop cher" or not risky):
            reasons.append(f"Négociez pour vous rapprocher de {fmt_mad(fair)}.")
        if decision == "Négocier" and verdict != "Trop cher" and risky:
            reasons.append("Le prix est intéressant, mais les points d'attention ci-dessous justifient une "
                           "inspection et une négociation.")

        return {**p, "asking_price": asking_price, "diff_pct": round(diff_pct, 1), "verdict": verdict,
                "decision": decision, "reasons": reasons, "warnings": warnings}

    # ------------------------------------------------------------------------------------------
    # Tool 3: cars_in_budget
    # ------------------------------------------------------------------------------------------
    def cars_in_budget(self, budget: float, fuel=None, gearbox=None, brand=None, usage=None, k: int = 6) -> dict:
        """Which brand/model/year combinations have a median price that fits the budget?

        We group the 72k listings by (brand, model, year) and keep groups with at least 5 listings
        (enough to trust the median), a median price between 65% and 100% of the budget.
        For each model we keep the most recent year that fits, then we sort by year and popularity.
        """
        d = self.data
        if fuel:
            d = d[d["fuel"] == fuel]
        if gearbox:
            d = d[d["gearbox"] == gearbox]
        if brand:
            d = d[d["brand"] == brand]
        if usage in USAGE_MODELS:              # "famille", "ville", "suv"... -> only matching models
            pat = re.compile(r"(?<![a-z0-9])(?:" + USAGE_MODELS[usage] + r")(?![a-z0-9])")
            names = (d["brand"] + " " + d["model"]).drop_duplicates()
            keep = {n for n in names if pat.search(normalize(n) + " ")}
            d = d[(d["brand"] + " " + d["model"]).isin(keep)]
        g = (d.groupby(["brand", "model", "year"])["price"]
               .agg(median="median", n="size").reset_index())
        g = g[(g["n"] >= 5) & (g["median"] <= budget)]
        fits = g[g["median"] >= 0.65 * budget]
        if fits.empty:                      # nothing close to the budget -> accept cheaper cars
            fits = g
        if fits.empty:
            return {"budget": budget, "options": [], "filters": {"fuel": fuel, "gearbox": gearbox, "brand": brand}}

        # most recent year per model, then sort by year (newest first) and number of listings
        best = (fits.sort_values(["year", "n"], ascending=False)
                    .drop_duplicates(["brand", "model"])
                    .sort_values(["year", "n"], ascending=False))
        # prefer popular models (easier to resell, cheaper parts): keep models with many listings first
        popular = best[best["n"] >= 15]
        chosen = pd.concat([popular, best.drop(popular.index)]).head(k)
        options = [{"brand": display_name(r.brand), "model": display_name(r.model), "year": int(r.year),
                    "median_price": float(r.median), "n_listings": int(r.n), "age": REFERENCE_YEAR - int(r.year)}
                   for r in chosen.itertuples()]
        return {"budget": budget, "options": options, "typical_year": int(np.median([o["year"] for o in options])),
                "filters": {"fuel": fuel, "gearbox": gearbox, "brand": brand, "usage": usage}}

    # ------------------------------------------------------------------------------------------
    # Helpers for the new tools: predict MANY cars at once (one call to XGBoost = fast)
    # ------------------------------------------------------------------------------------------
    def _predict_many(self, cars: list) -> np.ndarray:
        rows = [self.predictor.complete_car(c) for c in cars]
        X = prepare_features(pd.DataFrame(rows), self.predictor.categories)
        return np.round(np.exp(self.predictor.model.predict(X)), -2)

    def _base(self, car: dict) -> dict:
        """The car without year/mileage/city (those are changed by the tools)."""
        return {k: car.get(k) for k in ("brand", "model", "fuel", "gearbox") if car.get(k)}

    def typical_year(self, car: dict) -> int:
        """Most common year of this model in the listings (used when the user gives no year)."""
        d = self.data[(self.data["brand"] == car["brand"]) & (self.data["model"] == car["model"])]
        return int(d["year"].median()) if len(d) else REFERENCE_YEAR - 8

    def _value_curve(self, car: dict, max_age: int = 12) -> list:
        """Predicted price of the same car at age 0..max_age, each with the usual mileage for that age."""
        base = self._base(car)
        prices = self._predict_many([{**base, "year": REFERENCE_YEAR - a} for a in range(max_age + 1)])
        return [float(p) for p in prices]

    # ------------------------------------------------------------------------------------------
    # Tool 5: depreciation
    # ------------------------------------------------------------------------------------------
    def depreciation(self, car: dict) -> dict:
        """How fast does this model lose value? Average loss per year between 1 and 8 years old
        (geometric average: (p8 / p1) ** (1/7)), compared with the average of all cars."""
        curve = self._value_curve(car)
        rate = 1 - (curve[8] / curve[1]) ** (1 / 7)
        res = {"car": self._base(car), "curve": [{"age": a, "year": REFERENCE_YEAR - a, "price": p}
                                                 for a, p in enumerate(curve)],
               "rate_per_year": round(rate * 100, 1), "avg_rate_per_year": round(float(self.avg_depreciation()) * 100, 1),
               "n_listings": int(self.bundle["model_counts"].get(f"{car['brand']}|{car['model']}", 0))}
        if car.get("year"):                     # the user's own car: value now and in 3 years
            age = max(0, REFERENCE_YEAR - int(car["year"]))
            now, later = self._predict_many([{**self._base(car), "year": car["year"], "mileage_km": car.get("mileage_km")},
                                             {**self._base(car), "year": int(car["year"]) - 3}])
            res.update(year=int(car["year"]), age=age, value_now=float(now), value_in_3y=float(later),
                       loss_3y_pct=round(float(1 - later / now) * 100, 1))
        return res

    def avg_depreciation(self) -> float:
        if not hasattr(self, "_avg_dep"):        # computed once: median price by age, all listings
            by_age = self.data.groupby("age")["price"].median()
            self._avg_dep = 1 - (by_age[8] / by_age[1]) ** (1 / 7)
        return self._avg_dep

    # ------------------------------------------------------------------------------------------
    # Tool 6: best_city
    # ------------------------------------------------------------------------------------------
    def best_city(self, car: dict, n_cities: int = 12) -> dict:
        """Same car, same year and mileage, only the city changes -> predicted price per city.
        We also count the real listings of this model per city (more listings = more choice)."""
        year = car.get("year") or self.typical_year(car)
        cities = self.data["city"].value_counts().head(n_cities).index.tolist()
        base = {**self._base(car), "year": year, "mileage_km": car.get("mileage_km")}
        prices = self._predict_many([{**base, "city": c} for c in cities])
        table = sorted(({"city": c, "price": float(p)} for c, p in zip(cities, prices)), key=lambda x: x["price"])
        d = self.data[(self.data["brand"] == car["brand"]) & (self.data["model"] == car["model"])]
        offers = d["city"].value_counts().head(3)
        spread = (table[-1]["price"] - table[0]["price"]) / table[0]["price"] * 100
        return {"car": self._base(car), "year": int(year), "year_assumed": not car.get("year"),
                "cheapest": table[:3], "most_expensive": table[-3:][::-1], "spread_pct": round(spread, 1),
                "most_listings": [{"city": c, "n": int(n)} for c, n in offers.items()], "n_listings": len(d)}

    # ------------------------------------------------------------------------------------------
    # Tool 4: compare_cars
    # ------------------------------------------------------------------------------------------
    def compare_cars(self, car_a: dict, car_b: dict) -> dict:
        """Compare two models of the SAME year (the one given, else a year common to both):
        fair price, value lost per year, number of listings (easy to resell, cheap parts)."""
        year = car_a.get("year") or car_b.get("year") or \
            int(round((self.typical_year(car_a) + self.typical_year(car_b)) / 2))
        cars = []
        for car in (car_a, car_b):
            dep = self.depreciation(self._base(car))
            price = float(self._predict_many([{**self._base(car), "year": year}])[0])
            n = dep["n_listings"]
            cars.append({"brand": display_name(car["brand"]), "model": display_name(car["model"]),
                         "price": price, "rate_per_year": dep["rate_per_year"], "n_listings": n})
        a, b = cars
        points = {0: [], 1: []}                       # who wins each criterion
        cheaper = 0 if a["price"] <= b["price"] else 1
        points[cheaper].append("price")
        keeps = 0 if a["rate_per_year"] <= b["rate_per_year"] else 1
        points[keeps].append("value")
        popular = 0 if a["n_listings"] >= b["n_listings"] else 1
        points[popular].append("popular")
        winner = 0 if len(points[0]) > len(points[1]) else 1
        diff = abs(a["price"] - b["price"]) / min(a["price"], b["price"]) * 100
        return {"year": int(year), "year_assumed": not (car_a.get("year") or car_b.get("year")),
                "cars": cars, "cheaper": cheaper, "keeps_value": keeps, "popular": popular,
                "winner": winner, "price_diff_pct": round(diff, 1)}
