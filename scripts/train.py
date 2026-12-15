"""Train the house price model and export everything the website needs.

Approach
--------
* Each sale price (2006-2010) is first converted to constant 2010 dollars with
  the FHFA Ames metro house price index, so the model learns *what the house is
  worth*, not *when it happened to sell*.
* Several regressors are compared with 5-fold cross validation on log(price);
  the best one is refit on all data and saved.
* At prediction time the 2010-dollar estimate is scaled to any target year with
  the same index (real data up to the latest year, trend projection after).

Run:  python scripts/train.py
"""
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MODEL_DIR = ROOT / "model"
MODEL_DIR.mkdir(exist_ok=True)
BASE_YEAR = 2010

QUALITY = ["Very_Poor", "Poor", "Fair", "Below_Average", "Average", "Above_Average",
           "Good", "Very_Good", "Excellent", "Very_Excellent"]
KITCHEN = ["Poor", "Fair", "Typical", "Good", "Excellent"]

NUMERIC = ["Gr_Liv_Area", "Lot_Area", "Total_Bsmt_SF", "Year_Built", "Year_Remod_Add",
           "Overall_Qual", "Kitchen_Qual", "Full_Bath", "Half_Bath", "Bedroom_AbvGr",
           "Garage_Cars", "Fireplaces"]
CATEGORICAL = ["Neighborhood", "Bldg_Type", "Central_Air"]
FEATURES = NUMERIC + CATEGORICAL


def load() -> pd.DataFrame:
    df = pd.read_csv(DATA / "ames_housing.csv")
    hpi = pd.read_csv(DATA / "hpi_ames_annual.csv").set_index("year")["index"]
    # Remove the 5 documented partial/huge outliers (De Cock recommends > 4000 sqft removal)
    df = df[df["Gr_Liv_Area"] <= 4000].copy()
    df["Overall_Qual"] = df["Overall_Qual"].map({q: i + 1 for i, q in enumerate(QUALITY)})
    df["Kitchen_Qual"] = df["Kitchen_Qual"].map({q: i + 1 for i, q in enumerate(KITCHEN)})
    df["price_2010"] = df["Sale_Price"] * hpi[BASE_YEAR] / df["Year_Sold"].map(hpi)
    return df


def make_models():
    pre_tree = ColumnTransformer([
        ("num", "passthrough", NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
    ])
    pre_lin = ColumnTransformer([
        ("num", StandardScaler(), NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
    ])
    return {
        "Ridge Regression": Pipeline([("pre", pre_lin), ("m", RidgeCV(alphas=np.logspace(-2, 3, 30)))]),
        "Random Forest": Pipeline([("pre", pre_tree), ("m", RandomForestRegressor(
            n_estimators=400, min_samples_leaf=2, n_jobs=-1, random_state=42))]),
        "Gradient Boosting": Pipeline([("pre", pre_tree), ("m", GradientBoostingRegressor(
            n_estimators=800, learning_rate=0.03, max_depth=4, subsample=0.8,
            min_samples_leaf=5, random_state=42))]),
    }


def main() -> None:
    df = load()
    X, y = df[FEATURES], np.log(df["price_2010"])
    cv = KFold(5, shuffle=True, random_state=42)

    results = {}
    for name, model in make_models().items():
        pred = np.exp(cross_val_predict(model, X, y, cv=cv, n_jobs=1))
        true = np.exp(y)
        results[name] = {
            "r2": round(float(r2_score(true, pred)), 4),
            "mae": round(float(mean_absolute_error(true, pred))),
            "mape": round(float(np.mean(np.abs(pred - true) / true) * 100), 2),
        }
        print(f"{name:18s} R2={results[name]['r2']:.4f}  MAE=${results[name]['mae']:,}  MAPE={results[name]['mape']}%")

    best_name = max(results, key=lambda n: results[n]["r2"])
    print(f"Best model: {best_name}")
    best = make_models()[best_name]

    # Hold-out sample for the "predicted vs actual" chart + permutation importance
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=7)
    best.fit(X_tr, y_tr)
    te_pred = np.exp(best.predict(X_te))
    scatter = [[round(float(a)), round(float(p))] for a, p in zip(np.exp(y_te), te_pred)]
    imp = permutation_importance(best, X_te, y_te, n_repeats=8, random_state=0, n_jobs=1)
    importance = sorted(
        ({"feature": f, "importance": round(float(v), 4)} for f, v in zip(FEATURES, imp.importances_mean)),
        key=lambda d: -d["importance"])

    best.fit(X, y)  # final model on all data
    joblib.dump(best, MODEL_DIR / "model.joblib", compress=3)

    # Metadata for the UI: neighborhoods with map positions + typical values
    nb = (df.groupby("Neighborhood")
            .agg(count=("price_2010", "size"), median_price=("price_2010", "median"),
                 lat=("Latitude", "mean"), lon=("Longitude", "mean"),
                 median_area=("Gr_Liv_Area", "median"))
            .reset_index())
    nb = nb[nb["count"] >= 5].sort_values("median_price", ascending=False)

    meta = {
        "best_model": best_name,
        "base_year": BASE_YEAR,
        "cv_results": results,
        "n_samples": int(len(df)),
        "features": FEATURES,
        "importance": importance,
        "scatter": scatter,
        "neighborhoods": [
            {"id": r.Neighborhood, "name": r.Neighborhood.replace("_", " "),
             "count": int(r.count), "median_price": round(float(r.median_price)),
             "lat": round(float(r.lat), 5), "lon": round(float(r.lon), 5),
             "median_area": int(r.median_area)}
            for r in nb.itertuples()],
        "quality_labels": [q.replace("_", " ") for q in QUALITY],
        "kitchen_labels": KITCHEN,
        "bldg_types": {"OneFam": "Single-family", "TwnhsE": "Townhouse (end unit)",
                       "Twnhs": "Townhouse (inside unit)", "Duplex": "Duplex",
                       "TwoFmCon": "Two-family conversion"},
        "ranges": {c: [int(df[c].min()), int(df[c].max())] for c in
                   ["Gr_Liv_Area", "Lot_Area", "Total_Bsmt_SF", "Year_Built"]},
    }
    (MODEL_DIR / "meta.json").write_text(json.dumps(meta, indent=1))
    print("Saved model/model.joblib and model/meta.json")


if __name__ == "__main__":
    main()
