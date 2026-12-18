from typing import Any

from fastapi import APIRouter

from app.ai.demand_predictor import demand_predictor
from app.ai.food_classifier import food_classifier
from app.config.settings import settings
from app.database.mongodb import db_manager, get_db
from app.services.realtime_service import realtime_hub
from app.utils.helpers import sanitize_doc

router = APIRouter(tags=["Public & Health"])


@router.get("/health")
async def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "db_mode": db_manager.mode,
        "supabase_status": db_manager.supabase_status,
        "ai_cv_mode": food_classifier.mode,
        "ai_demand_mode": demand_predictor.prediction_source,
        "maps_mode": "google_maps" if settings.GOOGLE_MAPS_API_KEY else "openstreetmap_fallback",
        "storage_mode": (
            "supabase_storage"
            if (settings.SUPABASE_URL and settings.SUPABASE_SECRET_KEY)
            else ("cloudinary" if settings.CLOUDINARY_CLOUD_NAME else "local_uploads_fallback")
        ),
        "email_mode": "smtp" if settings.SMTP_HOST else "development_preview",
        "realtime": realtime_hub.stats(),
    }


@router.get("/public/impact")
async def public_impact_stats() -> dict[str, Any]:
    db = get_db()
    donations = await db["donations"].find({}).to_list(length=500)
    ngos = await db["ngo_profiles"].find({"verification_status": "approved"}).to_list(length=200)
    donors = await db["donor_profiles"].find({}).to_list(length=200)
    volunteers = await db["volunteer_profiles"].find({"verification_status": "approved"}).to_list(length=200)
    reports = await db["impact_reports"].find({}).to_list(length=24)

    hist_meals = sum(int(r.get("meals_rescued", 0)) for r in reports)
    live_meals = sum(float(d.get("quantity", 0)) for d in donations if d.get("status") != "flagged_unsafe")
    total_meals = int(hist_meals + live_meals)
    co2_prevented_kg = int(sum(int(r.get("co2_prevented_kg", 0)) for r in reports) + live_meals * 0.95)

    return {
        "stats": {
            "meals_rescued": total_meals,
            "verified_ngos": len(ngos),
            "active_donors": len(donors),
            "active_volunteers": len(volunteers),
            "co2_prevented_kg": co2_prevented_kg,
            "active_listings": sum(1 for d in donations if d.get("status") in ("available", "requested")),
        },
        "monthly_impact": [sanitize_doc(r) for r in reports],
    }
