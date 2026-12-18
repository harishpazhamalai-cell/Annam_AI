from pathlib import Path
from typing import Any

import cv2
import joblib
import numpy as np

from app.config.settings import settings

SAFETY_DISCLAIMER = (
    "Important: AI visual analysis cannot determine whether food is safe to eat. "
    "Food safety must always be assessed using preparation timestamps, storage temperature records, "
    "allergen declarations, and human FSSAI verification."
)

CATEGORY_METADATA: dict[str, dict[str, Any]] = {
    "cooked_meals": {
        "label_en": "Cooked Meals & Rice Dishes",
        "label_ta": "சமைத்த உணவுகள் மற்றும் சாதம்",
        "default_storage": "hot_hold_60c",
        "detected_items": ["Prepared rice / curry meal", "Cooked platters", "Serving trays"],
    },
    "bakery_pastries": {
        "label_en": "Bakery & Bread Items",
        "label_ta": "பேக்கரி மற்றும் ரொட்டி வகைகள்",
        "default_storage": "ambient",
        "detected_items": ["Bread loaves", "Buns / pastries", "Baked goods"],
    },
    "fresh_produce": {
        "label_en": "Fresh Fruits & Vegetables",
        "label_ta": "புதிய பழங்கள் மற்றும் காய்கறிகள்",
        "default_storage": "refrigerated_4c",
        "detected_items": ["Leafy greens / vegetables", "Fresh fruits", "Raw produce"],
    },
    "dairy_beverages": {
        "label_en": "Dairy & Beverages",
        "label_ta": "பால் பொருட்கள் மற்றும் பானங்கள்",
        "default_storage": "refrigerated_4c",
        "detected_items": ["Milk / curd containers", "Chilled beverages", "Dairy packs"],
    },
    "packaged_dry_goods": {
        "label_en": "Packaged & Dry Staples",
        "label_ta": "பாக்கெட் மற்றும் உலர் உணவுப் பொருட்கள்",
        "default_storage": "ambient",
        "detected_items": ["Sealed dry rations", "Packaged grains", "Canned/boxed food"],
    },
    "snacks_sweets": {
        "label_en": "Snacks & Traditional Sweets",
        "label_ta": "தின்பண்டங்கள் மற்றும் இனிப்புகள்",
        "default_storage": "ambient",
        "detected_items": ["Traditional sweets", "Savory snacks", "Festival boxes"],
    },
}


class FoodImageClassifier:
    def __init__(self) -> None:
        self.yolo_model: Any = None
        self.cv_pipeline: Any = None
        self.mode: str = "unloaded"
        self._load_models()

    def _load_models(self) -> None:
        yolo_path = Path(settings.YOLO_MODEL_PATH)
        if yolo_path.exists():
            try:
                from ultralytics import YOLO  # type: ignore

                self.yolo_model = YOLO(str(yolo_path))
                self.mode = "yolo_ultralytics"
                return
            except Exception:
                self.yolo_model = None

        cv_path = Path(settings.CV_CLASSIFIER_PATH)
        if not cv_path.exists():
            try:
                from ml_models.food_classification.train_cv_classifier import train_and_save  # type: ignore

                train_and_save(cv_path)
            except Exception:
                pass

        if cv_path.exists():
            try:
                self.cv_pipeline = joblib.load(cv_path)
                self.mode = "opencv_sklearn_cv_fallback"
                return
            except Exception:
                self.cv_pipeline = None

        self.mode = "filename_heuristic_fallback"

    @staticmethod
    def _extract_cv_features(image_bytes: bytes) -> tuple[np.ndarray, dict[str, float]] | None:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return None

        resized = cv2.resize(img, (224, 224))
        hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 80, 180)

        h, s, v = cv2.split(hsv)
        edge_density = float(np.mean(edges > 0))
        warm_ratio = float(np.mean(((h <= 28) | (h >= 160)) & (s >= 60)))
        green_ratio = float(np.mean((h >= 35) & (h <= 85) & (s >= 50)))
        white_ratio = float(np.mean((s <= 45) & (v >= 180)))

        vec = np.array(
            [
                float(np.mean(h)),
                float(np.mean(s)),
                float(np.mean(v)),
                float(np.std(h)),
                float(np.std(s)),
                float(np.std(v)),
                edge_density,
                warm_ratio,
                green_ratio,
                white_ratio,
            ],
            dtype=np.float64,
        ).reshape(1, -1)

        stats = {
            "edge_density": round(edge_density, 3),
            "warm_tone_ratio": round(warm_ratio, 3),
            "green_tone_ratio": round(green_ratio, 3),
            "bright_neutral_ratio": round(white_ratio, 3),
        }
        return vec, stats

    def classify(self, image_bytes: bytes, filename: str = "", hint_text: str = "") -> dict[str, Any]:
        # 1. Try real YOLO model if available
        if self.yolo_model is not None:
            arr = np.frombuffer(image_bytes, dtype=np.uint8)
            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if img is not None:
                results = self.yolo_model.predict(img, verbose=False)
                if results and len(results[0].boxes) > 0:
                    top_box = results[0].boxes[0]
                    cls_id = int(top_box.cls[0])
                    conf = float(top_box.conf[0])
                    name = str(results[0].names.get(cls_id, "food item"))
                    mapped = self._map_name_to_category(name)
                    meta = CATEGORY_METADATA[mapped]
                    return {
                        "suggested_category": mapped,
                        "category_label_en": meta["label_en"],
                        "category_label_ta": meta["label_ta"],
                        "detected_items": [name] + meta["detected_items"][:2],
                        "food_type_guess": "veg",
                        "confidence": round(conf, 3),
                        "recommended_storage": meta["default_storage"],
                        "model_mode": "yolo_ultralytics",
                        "is_fallback": False,
                        "fallback_notice": None,
                        "food_safety_disclaimer": SAFETY_DISCLAIMER,
                    }

        # 2. OpenCV visual feature extraction + Scikit-learn RandomForest classifier
        extracted = self._extract_cv_features(image_bytes)
        if extracted is not None and self.cv_pipeline is not None:
            vec, cv_stats = extracted
            probs = self.cv_pipeline.predict_proba(vec)[0]
            classes = list(self.cv_pipeline.classes_)
            best_idx = int(np.argmax(probs))
            best_cat = str(classes[best_idx])
            confidence = float(probs[best_idx])

            # Light filename/hint tie-breaker only when visual confidence is borderline
            hinted = self._map_name_to_category(f"{filename} {hint_text}".strip())
            if hinted and confidence < 0.55:
                best_cat = hinted
                confidence = max(confidence, 0.62)

            meta = CATEGORY_METADATA[best_cat]
            top_probs = {
                str(classes[i]): round(float(probs[i]), 3)
                for i in np.argsort(probs)[::-1][:3]
            }
            return {
                "suggested_category": best_cat,
                "category_label_en": meta["label_en"],
                "category_label_ta": meta["label_ta"],
                "detected_items": meta["detected_items"],
                "food_type_guess": "veg" if best_cat != "cooked_meals" else "veg_or_non_veg_verify",
                "confidence": round(confidence, 3),
                "top_predictions": top_probs,
                "visual_metrics": cv_stats,
                "recommended_storage": meta["default_storage"],
                "model_mode": "opencv_sklearn_cv_fallback",
                "is_fallback": True,
                "fallback_notice": (
                    "YOLO weights not configured; analyzed image using OpenCV color/texture extraction "
                    "and Scikit-learn RandomForest CV classifier."
                ),
                "food_safety_disclaimer": SAFETY_DISCLAIMER,
            }

        # 3. Last-resort text/filename fallback (explicitly disclosed)
        fallback_cat = self._map_name_to_category(f"{filename} {hint_text}") or "cooked_meals"
        meta = CATEGORY_METADATA[fallback_cat]
        return {
            "suggested_category": fallback_cat,
            "category_label_en": meta["label_en"],
            "category_label_ta": meta["label_ta"],
            "detected_items": meta["detected_items"],
            "food_type_guess": "verify_manually",
            "confidence": 0.42,
            "recommended_storage": meta["default_storage"],
            "model_mode": "filename_heuristic_fallback",
            "is_fallback": True,
            "fallback_notice": (
                "Image decoder or CV weights unavailable; category suggested using metadata heuristic fallback."
            ),
            "food_safety_disclaimer": SAFETY_DISCLAIMER,
        }

    @staticmethod
    def _map_name_to_category(text: str) -> str | None:
        t = text.lower()
        if any(k in t for k in ("bread", "bun", "cake", "pastry", "bakery", "croissant", "muffin")):
            return "bakery_pastries"
        if any(k in t for k in ("fruit", "apple", "banana", "veg", "tomato", "salad", "produce", "greens")):
            return "fresh_produce"
        if any(k in t for k in ("milk", "curd", "yogurt", "dairy", "juice", "butter", "cheese", "paneer")):
            return "dairy_beverages"
        if any(k in t for k in ("pack", "rice bag", "grain", "dal", "flour", "dry", "canned", "biscuit")):
            return "packaged_dry_goods"
        if any(k in t for k in ("sweet", "laddu", "halwa", "snack", "samosa", "chips", "mithai")):
            return "snacks_sweets"
        if any(k in t for k in ("biryani", "rice", "curry", "meal", "idli", "dosa", "sambar", "thali", "cooked")):
            return "cooked_meals"
        return None


food_classifier = FoodImageClassifier()
