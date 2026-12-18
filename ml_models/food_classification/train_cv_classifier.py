"""
Train an OpenCV + Scikit-learn visual feature classifier for food donation categories.
Serves as a real computer-vision model (and structured fallback when YOLO weights are not present).
"""
from pathlib import Path
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

CATEGORIES = [
    "cooked_meals",
    "bakery_pastries",
    "fresh_produce",
    "dairy_beverages",
    "packaged_dry_goods",
    "snacks_sweets",
]

# Synthetic reference visual feature profiles in HSV + edge/texture space:
# [mean_h, mean_s, mean_v, std_h, std_s, std_v, edge_density, warm_ratio, green_ratio, white_ratio]
CATEGORY_PROFILES: dict[str, tuple[list[float], list[float]]] = {
    "cooked_meals": (
        [18.0, 145.0, 165.0, 16.0, 55.0, 48.0, 0.14, 0.52, 0.10, 0.14],
        [6.0, 30.0, 28.0, 5.0, 15.0, 12.0, 0.04, 0.12, 0.06, 0.06],
    ),
    "bakery_pastries": (
        [20.0, 115.0, 185.0, 10.0, 40.0, 38.0, 0.09, 0.62, 0.02, 0.18],
        [5.0, 25.0, 25.0, 4.0, 12.0, 10.0, 0.03, 0.12, 0.02, 0.07],
    ),
    "fresh_produce": (
        [48.0, 160.0, 150.0, 24.0, 48.0, 44.0, 0.16, 0.20, 0.48, 0.08],
        [14.0, 30.0, 25.0, 8.0, 14.0, 12.0, 0.04, 0.10, 0.14, 0.05],
    ),
    "dairy_beverages": (
        [24.0, 35.0, 220.0, 12.0, 22.0, 24.0, 0.05, 0.12, 0.03, 0.64],
        [8.0, 18.0, 18.0, 5.0, 10.0, 10.0, 0.02, 0.07, 0.03, 0.12],
    ),
    "packaged_dry_goods": (
        [65.0, 95.0, 160.0, 36.0, 58.0, 54.0, 0.21, 0.25, 0.12, 0.24],
        [22.0, 32.0, 28.0, 10.0, 16.0, 14.0, 0.05, 0.12, 0.08, 0.10],
    ),
    "snacks_sweets": (
        [15.0, 170.0, 185.0, 12.0, 45.0, 35.0, 0.13, 0.68, 0.04, 0.10],
        [5.0, 28.0, 24.0, 4.0, 12.0, 10.0, 0.03, 0.12, 0.03, 0.05],
    ),
}


def train_and_save(output_path: Path | None = None) -> Path:
    rng = np.random.default_rng(42)
    X_rows = []
    y_rows = []
    for label, (means, stds) in CATEGORY_PROFILES.items():
        samples = rng.normal(loc=means, scale=stds, size=(240, len(means)))
        samples[:, 0] = np.clip(samples[:, 0], 0, 179)
        samples[:, 1:6] = np.clip(samples[:, 1:6], 0, 255)
        samples[:, 6:] = np.clip(samples[:, 6:], 0.0, 1.0)
        X_rows.append(samples)
        y_rows.extend([label] * len(samples))

    X = np.vstack(X_rows)
    y = np.array(y_rows)

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", RandomForestClassifier(n_estimators=120, random_state=42)),
        ]
    )
    pipeline.fit(X, y)

    out = output_path or (Path(__file__).resolve().parent / "food_cv_classifier.joblib")
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, out)
    return out


if __name__ == "__main__":
    saved = train_and_save()
    print(f"Saved food CV classifier to {saved}")
