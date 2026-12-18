"""
Train a Scikit-learn RandomForestRegressor for zone-level food demand prediction.
"""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ZONES = [
    ("Chennai", "T. Nagar", 1.25),
    ("Chennai", "Adyar", 1.05),
    ("Chennai", "Anna Nagar", 1.15),
    ("Chennai", "Tambaram", 1.30),
    ("Chennai", "Mylapore", 1.00),
    ("Coimbatore", "RS Puram", 0.95),
    ("Madurai", "Anna Nagar Madurai", 1.10),
    ("Bengaluru", "Koramangala", 1.20),
]

CATEGORIES = [
    "cooked_meals",
    "bakery_pastries",
    "fresh_produce",
    "dairy_beverages",
    "packaged_dry_goods",
    "snacks_sweets",
]

CATEGORY_BASE_DEMAND = {
    "cooked_meals": 340.0,
    "bakery_pastries": 110.0,
    "fresh_produce": 160.0,
    "dairy_beverages": 120.0,
    "packaged_dry_goods": 140.0,
    "snacks_sweets": 90.0,
}


def generate_dataset(csv_path: Path) -> pd.DataFrame:
    rng = np.random.default_rng(2026)
    rows = []
    for city, zone, zone_mult in ZONES:
        for category in CATEGORIES:
            base = CATEGORY_BASE_DEMAND[category] * zone_mult
            for day_of_week in range(7):
                weekend_boost = 1.18 if day_of_week in (4, 5, 6) else 1.0
                for season in ("summer", "monsoon", "winter"):
                    season_mult = {"summer": 1.05, "monsoon": 1.22, "winter": 1.0}[season]
                    for sample_idx in range(4):
                        ngo_beneficiaries = int(rng.integers(120, 680))
                        prev_7d_avg = round(base * weekend_boost * season_mult * rng.uniform(0.88, 1.12), 1)
                        demand_meals = round(
                            (0.55 * prev_7d_avg + 0.42 * ngo_beneficiaries)
                            * weekend_boost
                            * season_mult
                            * rng.uniform(0.92, 1.08),
                            1,
                        )
                        rows.append(
                            {
                                "city": city,
                                "area_zone": zone,
                                "food_category": category,
                                "day_of_week": day_of_week,
                                "season": season,
                                "ngo_beneficiaries": ngo_beneficiaries,
                                "prev_7d_avg_consumption": prev_7d_avg,
                                "predicted_demand_meals": demand_meals,
                            }
                        )
    df = pd.DataFrame(rows)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False)
    return df


def train_and_save(base_dir: Path | None = None) -> tuple[Path, Path]:
    root = base_dir or Path(__file__).resolve().parent
    csv_path = root / "historical_demand.csv"
    model_path = root / "demand_rf_model.joblib"

    df = generate_dataset(csv_path)
    feature_cols = [
        "city",
        "area_zone",
        "food_category",
        "day_of_week",
        "season",
        "ngo_beneficiaries",
        "prev_7d_avg_consumption",
    ]
    X = df[feature_cols]
    y = df["predicted_demand_meals"]

    pre = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["city", "area_zone", "food_category", "season"]),
            ("num", "passthrough", ["day_of_week", "ngo_beneficiaries", "prev_7d_avg_consumption"]),
        ]
    )
    pipeline = Pipeline(
        [
            ("preprocess", pre),
            ("regressor", RandomForestRegressor(n_estimators=100, random_state=42)),
        ]
    )
    pipeline.fit(X, y)
    joblib.dump(pipeline, model_path)
    return csv_path, model_path


if __name__ == "__main__":
    csv_p, mdl_p = train_and_save()
    print(f"Generated dataset at {csv_p} and saved model to {mdl_p}")
