# Homix: House Price Predictor

A full-stack machine-learning web app that estimates what a house is worth **in any year from 1986 to 2036**, based on its area, build year, location and features.

- **Real data:** 2,930 recorded home sales (Ames Housing dataset) plus the official FHFA House Price Index, both downloaded from the web by a script
- **Model:** gradient-boosted trees, picked over Ridge Regression and Random Forest using 5-fold cross-validation. **R² = 0.914**, average error ≈ 9.5%
- **Website:** Flask API and a responsive front end with live predictions, a value-over-time chart, a clickable neighborhood map and model diagnostics

## Features

| | |
|---|---|
| Live prediction | The price updates as you change any input. You get a likely range and the price per ft² or m² |
| Any year | Slider from 1986 to 2036. Years with index data use real figures, later years are a labelled projection |
| Area units | Switch between ft² and m² |
| Neighborhood map | Leaflet map of 26 neighborhoods, shaded by median price. Click one to select it |
| Model transparency | Model comparison table, predicted-vs-actual scatter plot and permutation feature importance |
| REST API | `POST /api/predict` and `GET /api/meta` |

## How it works

1. **Data.** `scripts/fetch_data.py` downloads
   - the [Ames Housing dataset](https://www.openml.org/d/43926) (De Cock, 2011) from OpenML: real sales from 2006–2010 with 80 attributes
   - the [FHFA all-transactions HPI](https://www.fhfa.gov/data/hpi/datasets) for the Ames, IA metro area (CBSA 11180)
2. **Inflation-neutral training.** Each sale price is converted to 2010 dollars with the index. The model learns what a house is worth, not when it happened to sell.
3. **Model selection.** `scripts/train.py` trains three models on log(price) with 15 features (living area, lot, basement, year built and remodelled, quality, rooms, garage, neighborhood and more). It compares them with 5-fold CV and saves the best one.
4. **Any-year pricing.** The 2010-dollar estimate is multiplied by `HPI[year] / HPI[2010]`. After the latest index year, the index is extended at the previous decade's average annual growth.

| Model | R² | MAE | MAPE |
|---|---|---|---|
| **Gradient Boosting** | **0.914** | **$15.6k** | **9.45%** |
| Ridge Regression | 0.913 | $16.2k | 9.90% |
| Random Forest | 0.892 | $16.9k | 10.09% |

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py                     # http://localhost:5000
```

To re-download the data and retrain (optional, because the trained model is included):

```bash
python scripts/fetch_data.py
python scripts/train.py
```

## Deploy (free) on Render

1. Push this folder to a GitHub repository.
2. On [render.com](https://render.com), choose **New → Blueprint** and pick the repo. Render reads `render.yaml`.
3. You get a public URL like `https://homix.onrender.com`.

A `Procfile` is also included for Railway or Heroku-style hosts.

## API

```http
POST /api/predict
Content-Type: application/json

{ "Gr_Liv_Area": 1800, "Year_Built": 2005, "Neighborhood": "Somerset",
  "Overall_Qual": 7, "Garage_Cars": 2, "target_year": 2026 }
```

```json
{ "price": 415000, "low": 375700, "high": 454200, "price_per_sqft": 230.53,
  "projected": false, "timeline": [{"year": 2005, "price": 204100, "projected": false}, ...] }
```

Any field you leave out gets a sensible default. Invalid values return HTTP 400 with an error message.

## Project structure

```
app.py               Flask app + prediction API
scripts/fetch_data.py  downloads the datasets
scripts/train.py       trains, compares and exports the model
model/               model.joblib + meta.json (metrics, charts, neighborhoods)
data/                ames_housing.csv, hpi_ames_annual.csv
templates/, static/  front end (HTML, CSS, vanilla JS, Chart.js, Leaflet)
```

## Limitations

The model learned from one US city (Ames, Iowa), so its estimates reflect that market. Future years are a trend projection, not a forecast of market shocks. This is a portfolio and learning project, not an appraisal.

**Stack:** Python · pandas · scikit-learn · Flask · gunicorn · Chart.js · Leaflet · OpenStreetMap
