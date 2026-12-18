from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.config.settings import settings

CATEGORIES = [
    "cooked_meals",
    "bakery_pastries",
    "fresh_produce",
    "dairy_beverages",
    "packaged_dry_goods",
    "snacks_sweets",
]

DEFAULT_ZONES = [
    ("Chennai", "T. Nagar"),
    ("Chennai", "Adyar"),
    ("Chennai", "Anna Nagar"),
    ("Chennai", "Tambaram"),
    ("Chennai", "Mylapore"),
]


class DemandPredictor:
    def __init__(self) -> None:
        self.model: Any = None
        self.prediction_source: str = "statistical_fallback"
        self._load_model()

    def _load_model(self) -> None:
        model_path = Path(settings.DEMAND_MODEL_PATH)
        if not model_path.exists():
            try:
                from ml_models.demand_prediction.train_demand_model import train_and_save  # type: ignore

                train_and_save(model_path.parent)
            except Exception:
                pass

        if model_path.exists():
            try:
                self.model = joblib.load(model_path)
                self.prediction_source = "sklearn_random_forest"
            except Exception:
                self.model = None
                self.prediction_source = "statistical_fallback"

    @staticmethod
    def _current_season(month: int) -> str:
        if month in (3, 4, 5, 6):
            return "summer"
        if month in (7, 8, 9, 10, 11):
            return "monsoon"
        return "winter"

    def predict_zone_demands(
        self,
        donations: list[dict[str, Any]],
        ngos: list[dict[str, Any]],
        city_filter: str | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        dow = now.weekday()
        season = self._current_season(now.month)

        zones_seen: set[tuple[str, str]] = set(DEFAULT_ZONES)
        for n in ngos:
            c = n.get("city") or "Chennai"
            z = n.get("area_zone") or "Central"
            zones_seen.add((c, z))

        if city_filter:
            zones_seen = {(c, z) for (c, z) in zones_seen if c.lower() == city_filter.lower()} or set(DEFAULT_ZONES)

        forecasts: list[dict[str, Any]] = []
        for city, zone in sorted(zones_seen):
            zone_ngos = [
                n for n in ngos
                if (n.get("city", "").lower() == city.lower())
                and (not n.get("area_zone") or n.get("area_zone", "").lower() == zone.lower())
            ]
            beneficiaries = sum(int(n.get("beneficiary_count", 80)) for n in zone_ngos) or 220

            for category in ("cooked_meals", "bakery_pastries", "fresh_produce"):
                avail_qty = sum(
                    float(d.get("quantity", 0))
                    for d in donations
                    if d.get("status") in ("available", "requested")
                    and d.get("fssai_compliant", False)
                    and d.get("city", "").lower() == city.lower()
                    and d.get("food_category") == category
                )
                # Proportional zone share of city supply if zone matches
                zone_supply = sum(
                    float(d.get("quantity", 0))
                    for d in donations
                    if d.get("status") in ("available", "requested")
                    and d.get("fssai_compliant", False)
                    and d.get("city", "").lower() == city.lower()
                    and d.get("area_zone", "").lower() == zone.lower()
                    and d.get("food_category") == category
                )
                current_available = round(zone_supply if zone_supply > 0 else avail_qty * 0.25, 1)

                prev_7d = 320.0 if category == "cooked_meals" else 135.0
                if self.model is not None:
                    row = pd.DataFrame(
                        [
                            {
                                "city": city,
                                "area_zone": zone,
                                "food_category": category,
                                "day_of_week": dow,
                                "season": season,
                                "ngo_beneficiaries": beneficiaries,
                                "prev_7d_avg_consumption": prev_7d,
                            }
                        ]
                    )
                    predicted = float(self.model.predict(row)[0])
                else:
                    weekend_boost = 1.15 if dow >= 4 else 1.0
                    predicted = (0.5 * prev_7d + 0.4 * beneficiaries) * weekend_boost

                predicted = round(max(40.0, predicted), 1)
                shortage = round(max(0.0, predicted - current_available), 1)
                suggested = round(shortage * 1.05, 1) if shortage > 0 else 0.0

                forecasts.append(
                    {
                        "city": city,
                        "area_zone": zone,
                        "food_category": category,
                        "predicted_demand": predicted,
                        "current_available": current_available,
                        "demand_shortage": shortage,
                        "suggested_donation_quantity": suggested,
                        "unit": "meals" if category == "cooked_meals" else "kg",
                        "ngo_beneficiaries": beneficiaries,
                    }
                )

        forecasts.sort(key=lambda x: x["demand_shortage"], reverse=True)
        return {
            "prediction_source": self.prediction_source,
            "is_fallback": self.prediction_source != "sklearn_random_forest",
            "model_notice": (
                "Generated by trained Scikit-learn RandomForestRegressor using historical zone consumption, day-of-week, seasonality, and active NGO beneficiary counts."
                if self.prediction_source == "sklearn_random_forest"
                else "Using statistical demand estimation fallback (trained RF model not loaded)."
            ),
            "day_of_week": dow,
            "season": season,
            "forecasts": forecasts[:18],
        }


demand_predictor = DemandPredictor()
