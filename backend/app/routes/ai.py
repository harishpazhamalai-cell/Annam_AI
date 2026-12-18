from typing import Any

import cv2
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
import numpy as np

from app.ai.demand_predictor import demand_predictor
from app.ai.food_classifier import food_classifier
from app.ai.matching_engine import compute_match_score
from app.database.mongodb import get_db
from app.middleware.auth import get_current_user
from app.utils.helpers import new_id, sanitize_doc, sanitize_text, utc_now

router = APIRouter(prefix="/ai", tags=["AI & Machine Learning"])

ALLOWED_CV_MIME = {"image/jpeg", "image/jpg", "image/png", "image/webp"}


@router.post("/classify-image")
async def classify_food_image(
    file: UploadFile = File(...),
    hint_text: str = Form(default=""),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    content_type = (file.content_type or "").lower()
    if content_type and content_type not in ALLOWED_CV_MIME:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image type '{content_type}'. Allowed: JPEG, PNG, WEBP.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image exceeds 5MB limit.")

    arr = np.frombuffer(content, dtype=np.uint8)
    decoded = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if decoded is None:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file could not be decoded as a valid image.",
        )

    clean_hint = sanitize_text(hint_text, max_len=120)
    result = food_classifier.classify(content, filename=file.filename or "", hint_text=clean_hint)

    db = get_db()
    pred_doc = {
        "_id": new_id("aip"),
        "user_id": current_user["id"],
        "prediction_type": "food_classification",
        "filename": sanitize_text(file.filename, max_len=120),
        "suggested_category": result.get("suggested_category"),
        "confidence": result.get("confidence"),
        "model_mode": result.get("model_mode"),
        "is_fallback": result.get("is_fallback"),
        "visual_metrics": result.get("visual_metrics"),
        "created_at": utc_now(),
    }
    await db["ai_predictions"].insert_one(pred_doc)
    result["prediction_id"] = pred_doc["_id"]
    return result


@router.get("/match/{donation_id}")
async def recommend_ngos_for_donation(
    donation_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    donation = await db["donations"].find_one({"_id": donation_id})
    if not donation:
        raise HTTPException(status_code=404, detail="Donation not found.")
    if not donation.get("fssai_compliant", False):
        return {
            "donation_id": donation_id,
            "matches": [],
            "blocked_reason": "Donation did not pass FSSAI food safety validation; matching is disabled.",
        }

    ngos = await db["ngo_profiles"].find({"verification_status": "approved"}).to_list(length=200)
    matches = []
    now = utc_now()
    for ngo in ngos:
        m = compute_match_score(donation, ngo)
        if m:
            m["_id"] = new_id("mat")
            m["created_at"] = now
            matches.append(m)
    matches.sort(key=lambda x: x["match_score"], reverse=True)

    await db["matches"].delete_many({"donation_id": donation_id})
    if matches:
        await db["matches"].insert_many(matches)

    return {
        "donation_id": donation_id,
        "matches": [sanitize_doc(m) for m in matches],
        "auto_assigned": False,
        "notice": "Recommendations require explicit NGO request and Donor acceptance before assignment.",
    }


@router.get("/demand-forecast")
async def get_demand_forecast(
    city: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    donations = await db["donations"].find({}).to_list(length=500)
    ngos = await db["ngo_profiles"].find({"verification_status": "approved"}).to_list(length=200)
    clean_city = sanitize_text(city, max_len=80) or None
    forecast_res = demand_predictor.predict_zone_demands(donations, ngos, city_filter=clean_city)

    top_shortage = forecast_res["forecasts"][0] if forecast_res.get("forecasts") else None
    pred_doc = {
        "_id": new_id("aip"),
        "user_id": current_user["id"],
        "prediction_type": "demand_forecast",
        "city": clean_city or "All Zones",
        "prediction_source": forecast_res.get("prediction_source"),
        "is_fallback": forecast_res.get("is_fallback"),
        "top_shortage_zone": top_shortage.get("area_zone") if top_shortage else None,
        "top_shortage_quantity": top_shortage.get("demand_shortage") if top_shortage else 0,
        "forecasts_count": len(forecast_res.get("forecasts", [])),
        "created_at": utc_now(),
    }
    await db["ai_predictions"].insert_one(pred_doc)
    forecast_res["prediction_id"] = pred_doc["_id"]
    return forecast_res


@router.get("/history")
async def get_prediction_history(
    prediction_type: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    query: dict[str, Any] = {}
    if current_user["role"] != "admin":
        query["user_id"] = current_user["id"]
    if prediction_type:
        query["prediction_type"] = sanitize_text(prediction_type, max_len=50)

    items = (
        await db["ai_predictions"]
        .find(query)
        .sort("created_at", -1)
        .to_list(length=limit)
    )
    return {"history": [sanitize_doc(i) for i in items]}
