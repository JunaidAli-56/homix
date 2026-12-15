"""Flask web app serving the house price predictor."""
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
from flask import Flask, jsonify, render_template, request

ROOT = Path(__file__).resolve().parent
MODEL = joblib.load(ROOT / "model" / "model.joblib")
META = json.loads((ROOT / "model" / "meta.json").read_text())
BASE_YEAR = META["base_year"]
FEATURES = META["features"]
NEIGHBORHOODS = {n["id"] for n in META["neighborhoods"]}

# ---- House price index: real data, then a trend projection --------------------
_hpi = pd.read_csv(ROOT / "data" / "hpi_ames_annual.csv").set_index("year")["index"]
LAST_DATA_YEAR = int(_hpi.index.max())
_recent = _hpi.loc[LAST_DATA_YEAR - 10:LAST_DATA_YEAR]
GROWTH = float((_recent.iloc[-1] / _recent.iloc[0]) ** (1 / (len(_recent) - 1)) - 1)
MIN_YEAR, MAX_YEAR = int(_hpi.index.min()), LAST_DATA_YEAR + 10


def hpi(year: int) -> float:
    if year <= LAST_DATA_YEAR:
        return float(_hpi[year])
    return float(_hpi[LAST_DATA_YEAR] * (1 + GROWTH) ** (year - LAST_DATA_YEAR))


# ---- Input handling -----------------------------------------------------------
LIMITS = {  # field: (min, max, default)
    "Gr_Liv_Area": (300, 6000, 1500), "Lot_Area": (1000, 100000, 9500),
    "Total_Bsmt_SF": (0, 4000, 1000), "Year_Built": (1872, MAX_YEAR, 1995),
    "Year_Remod_Add": (1872, MAX_YEAR, None), "Overall_Qual": (1, 10, 6),
    "Kitchen_Qual": (1, 5, 3), "Full_Bath": (0, 4, 2), "Half_Bath": (0, 2, 0),
    "Bedroom_AbvGr": (0, 8, 3), "Garage_Cars": (0, 4, 2), "Fireplaces": (0, 3, 0),
}


class BadInput(ValueError):
    pass


def parse(payload: dict) -> tuple[pd.DataFrame, int]:
    row = {}
    for field, (lo, hi, default) in LIMITS.items():
        val = payload.get(field, default)
        if val is None or val == "":
            val = default
        if val is None:  # Year_Remod_Add defaults to Year_Built
            val = row["Year_Built"]
        try:
            val = float(val)
        except (TypeError, ValueError):
            raise BadInput(f"{field} must be a number")
        if not lo <= val <= hi:
            raise BadInput(f"{field} must be between {lo} and {hi}")
        row[field] = val
    row["Year_Remod_Add"] = max(row["Year_Remod_Add"], row["Year_Built"])

    nb = payload.get("Neighborhood", "North_Ames")
    if nb not in NEIGHBORHOODS:
        raise BadInput("Unknown neighborhood")
    bt = payload.get("Bldg_Type", "OneFam")
    if bt not in META["bldg_types"]:
        raise BadInput("Unknown building type")
    row.update(Neighborhood=nb, Bldg_Type=bt, Central_Air="Y" if payload.get("Central_Air", True) else "N")

    try:
        year = int(payload.get("target_year", LAST_DATA_YEAR))
    except (TypeError, ValueError):
        raise BadInput("target_year must be a year")
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise BadInput(f"target_year must be between {MIN_YEAR} and {MAX_YEAR}")
    return pd.DataFrame([row])[FEATURES], year


# ---- Routes -------------------------------------------------------------------
app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/meta")
def meta():
    best = META["cv_results"][META["best_model"]]
    today = hpi(LAST_DATA_YEAR) / hpi(BASE_YEAR)  # neighborhood medians in today's dollars
    nbs = [{**n, "median_price": round(n["median_price"] * today, -2)} for n in META["neighborhoods"]]
    return jsonify({
        **{k: META[k] for k in ["best_model", "cv_results", "n_samples", "importance", "scatter",
                                "quality_labels", "kitchen_labels", "bldg_types", "base_year"]},
        "neighborhoods": nbs,
        "mape": best["mape"],
        "year_range": [MIN_YEAR, MAX_YEAR], "last_data_year": LAST_DATA_YEAR,
        "growth_rate": round(GROWTH * 100, 2),
        "hpi": [{"year": y, "index": round(hpi(y), 2), "projected": y > LAST_DATA_YEAR}
                for y in range(MIN_YEAR, MAX_YEAR + 1)],
    })


@app.post("/api/predict")
def predict():
    try:
        X, year = parse(request.get_json(force=True, silent=True) or {})
    except BadInput as e:
        return jsonify({"error": str(e)}), 400

    value_2010 = float(np.exp(MODEL.predict(X)[0]))
    built = int(X["Year_Built"].iloc[0])
    scale = lambda y: value_2010 * hpi(y) / hpi(BASE_YEAR)
    price = scale(year)
    err = META["cv_results"][META["best_model"]]["mape"] / 100
    start = max(MIN_YEAR, built)
    return jsonify({
        "price": round(price, -2),
        "low": round(price * (1 - err), -2), "high": round(price * (1 + err), -2),
        "price_per_sqft": round(price / X["Gr_Liv_Area"].iloc[0], 2),
        "target_year": year, "projected": year > LAST_DATA_YEAR,
        "built_after_target": built > year,
        "timeline": [{"year": y, "price": round(scale(y), -2), "projected": y > LAST_DATA_YEAR}
                     for y in range(start, MAX_YEAR + 1)],
    })


@app.get("/healthz")
def health():
    return "ok"


if __name__ == "__main__":
    app.run(debug=True, port=5000)
