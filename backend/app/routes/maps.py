from typing import Any

from fastapi import APIRouter, Depends, Query

from app.config.settings import settings
from app.database.mongodb import get_db
from app.middleware.auth import get_current_user
from app.services.location_service import calculate_route, mask_location_for_public
from app.utils.helpers import sanitize_doc

router = APIRouter(prefix="/maps", tags=["Maps & Routing"])


@router.get("/overview")
async def get_map_overview(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    ngos = await db["ngo_profiles"].find({"verification_status": "approved"}).to_list(length=100)
    donations = (
        await db["donations"]
        .find({"status": {"$in": ["available", "requested", "accepted", "picked_up"]}, "fssai_compliant": True})
        .to_list(length=100)
    )

    uid = current_user["id"]
    role = current_user["role"]

    donation_pins = []
    for d in donations:
        clean = sanitize_doc(d) or {}
        is_authorized = (
            role == "admin"
            or d.get("donor_id") == uid
            or d.get("assigned_ngo_id") == uid
            or d.get("assigned_volunteer_id") == uid
        )
        if not is_authorized:
            clean = mask_location_for_public(clean)
        donation_pins.append(clean)

    ngo_pins = [
        {
            "id": str(n["_id"]),
            "organization_name": n.get("organization_name"),
            "city": n.get("city"),
            "area_zone": n.get("area_zone"),
            "latitude": n.get("latitude"),
            "longitude": n.get("longitude"),
            "beneficiary_count": n.get("beneficiary_count"),
            "cold_storage_available": n.get("cold_storage_available"),
        }
        for n in ngos
    ]

    return {
        "google_maps_configured": bool(settings.GOOGLE_MAPS_API_KEY),
        "donations": donation_pins,
        "ngos": ngo_pins,
    }


@router.get("/route")
async def get_route(
    origin_lat: float = Query(..., ge=-90, le=90),
    origin_lon: float = Query(..., ge=-180, le=180),
    dest_lat: float = Query(..., ge=-90, le=90),
    dest_lon: float = Query(..., ge=-180, le=180),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return await calculate_route(origin_lat, origin_lon, dest_lat, dest_lon)
