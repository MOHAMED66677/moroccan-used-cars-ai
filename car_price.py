"""
car_price.py — shared code for the price model.

Used by:
  * car_advisor_part2_model.ipynb  (training)
  * the chatbot / website backend   (Phase 3-4, prediction)

Keeping the feature preparation in ONE place guarantees that a car is prepared
exactly the same way during training and during prediction.
"""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

REFERENCE_YEAR = 2024          # the listings were collected in 2024 -> age = 2024 - year
MODEL_PATH = Path(__file__).parent / "models" / "price_model.joblib"

# The columns the model uses
NUM_FEATURES = ["age", "mileage_km", "fiscal_power", "n_equipment", "mileage_imputed"]
CAT_FEATURES = ["brand", "model", "city", "fuel", "gearbox", "condition", "origin", "first_owner", "doors"]
FEATURES = NUM_FEATURES + CAT_FEATURES

# Values used when the user does not give a detail (the most common value in the data)
DEFAULTS = {
    "mileage_km": None,            # None -> median mileage for that age (computed at training time)
    "fiscal_power": None,          # None -> median fiscal power of that brand+model
    "n_equipment": 4,
    "fuel": "Diesel",
    "gearbox": "Manual",
    "condition": "Excellent",
    "origin": "WW in Morocco",
    "first_owner": "Unknown",
    "doors": "5",
    "city": "Casablanca",
}


def prepare_features(df: pd.DataFrame, categories: dict) -> pd.DataFrame:
    """Turn a DataFrame of cars into the exact table the model expects.

    `categories` = the list of known values for each text column (saved at training time).
    A value never seen during training becomes NaN = "unknown" for XGBoost.
    """
    X = df.copy()
    X["mileage_imputed"] = X["mileage_imputed"].astype(int)
    X["doors"] = X["doors"].astype(str)
    for col in CAT_FEATURES:
        X[col] = pd.Categorical(X[col], categories=categories[col])
    return X[FEATURES]


class PricePredictor:
    """Loads the saved model bundle and predicts a fair price with a range."""

    def __init__(self, path=MODEL_PATH):
        self.bundle = joblib.load(path)
        self.model = self.bundle["model"]
        self.categories = self.bundle["categories"]

    def complete_car(self, car: dict) -> dict:
        """Fill the missing details of a car with sensible defaults."""
        b = self.bundle
        car = {**DEFAULTS, **{k: v for k, v in car.items() if v is not None}}
        if "age" not in car:
            car["age"] = REFERENCE_YEAR - int(car["year"])
        car["age"] = max(0, int(car["age"]))
        car["mileage_estimated"] = car.get("mileage_km") is None   # shown to the user, not used by the model
        if car.get("mileage_km") is None:   # typical mileage for this age
            car["mileage_km"] = b["median_km_by_age"].get(car["age"], b["median_km_global"])
        if car.get("fiscal_power") is None:  # typical fiscal power for this model
            car["fiscal_power"] = b["median_cv_by_model"].get(f"{car['brand']}|{car['model']}", 7)
        car["mileage_km"] = int(round(car["mileage_km"]))
        car["fiscal_power"] = float(car["fiscal_power"])
        car["mileage_imputed"] = False
        return car

    def predict(self, car: dict) -> dict:
        """Return the fair price, an ~80% range, and how many similar cars the model has seen."""
        car = self.complete_car(car)
        X = prepare_features(pd.DataFrame([car]), self.categories)
        log_pred = float(self.model.predict(X)[0])
        q_low, q_high = self.bundle["residual_quantiles"]        # errors measured on the test set
        n_seen = self.bundle["model_counts"].get(f"{car['brand']}|{car['model']}", 0)
        return {
            "fair_price": round(np.exp(log_pred), -2),            # rounded to 100 MAD
            "low": round(np.exp(log_pred + q_low), -2),
            "high": round(np.exp(log_pred + q_high), -2),
            "n_similar_listings": int(n_seen),
            "car_used": car,
        }
