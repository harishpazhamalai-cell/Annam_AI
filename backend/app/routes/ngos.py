from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.ai.matching_engine import compute_match_score
from app.database.mongodb import get_db
from app.middleware.auth import require_roles
from app.schemas.operations import NGORequirementsUpdate
from app.services.audit_service import log_audit
from app.services.location_service import haversine_km, mask_location_for_public
from app.services.notification_service import create_notification
from app.services.realtime_service import realtime_hub
from app.services.storage_service import save_uploaded_file
from app.utils.helpers import sanitize_doc, utc_now

router = APIRouter(prefix="/ngos", tags=["NGOs"])


@router.get("/dashboard")
async def ngo_dashboard(
    current_user: dict[str, Any] = Depends(require_roles("ngo")),
) -> dict[str, Any]:
    db = get_db()
    uid = current_user["id"]
    ngo_profile = await db["ngo_profiles"].find_one({"user_id": uid})
    if not ngo_profile:
        raise HTTPException(status_code=404, detail="NGO profile not found.")

    donations = await db["donations"].find({"fssai_compliant": True}).sort("created_at", -1).to_list(length=200)
    recommendations = []
    nearby_donations = []
    for d in donations:
        if d.get("status") in ("available", "requested"):
            dist = haversine_km(
                float(d.get("latitude", 13.0827)),
                float(d.get("longitude", 80.2707)),
                float(ngo_profile.get("latitude", 13.0827)),
                float(ngo_profile.get("longitude", 80.2707)),
            )
            if d.get("remaining_quantity") is None:
                d["remaining_quantity"] = d.get("quantity", 0)
            masked = mask_location_for_public(sanitize_doc(d) or {})
            masked["distance_km"] = dist
            nearby_donations.append(masked)
            scored = compute_match_score(d, ngo_profile)
            if scored:
                scored["food_name"] = d.get("food_name")
                scored["food_category"] = d.get("food_category")
                scored["food_type"] = d.get("food_type")
                scored["quantity"] = d.get("remaining_quantity")
                scored["quantity_unit"] = d.get("quantity_unit")
                scored["area_zone"] = d.get("area_zone")
                scored["image_url"] = d.get("image_url")
                recommendations.append(scored)

    recommendations.sort(key=lambda r: r["match_score"], reverse=True)
    nearby_donations.sort(key=lambda x: x["distance_km"])

    my_requests = await db["donation_requests"].find({"ngo_id": uid}).sort("created_at", -1).to_list(length=100)
    my_assigned = (
        await db["donations"]
        .find({"$or": [{"assigned_ngo_id": uid}, {"assigned_ngo_ids": uid}]})
        .sort("updated_at", -1)
        .to_list(length=100)
    )

    return {
        "profile": sanitize_doc(ngo_profile),
        "recommended_donations": recommendations[:12],
        "nearby_donations": nearby_donations[:30],
        "requests": [sanitize_doc(r) for r in my_requests],
        "assigned_donations": [sanitize_doc(d) for d in my_assigned],
    }


@router.put("/requirements")
async def update_ngo_requirements(
    payload: NGORequirementsUpdate,
    current_user: dict[str, Any] = Depends(require_roles("ngo")),
) -> dict[str, Any]:
    db = get_db()
    uid = current_user["id"]
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updates["updated_at"] = utc_now()
    await db["ngo_profiles"].update_one({"user_id": uid}, {"$set": updates})
    updated = await db["ngo_profiles"].find_one({"user_id": uid})
    await log_audit(uid, "ngo", "ngo_profile_updated", "ngo_profile", uid)
    await realtime_hub.send_to_user(uid, "account_updated", {"profile": sanitize_doc(updated)})
    return {"profile": sanitize_doc(updated)}


@router.post("/upload-document")
async def upload_verification_document(
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(require_roles("ngo")),
) -> dict[str, Any]:
    db = get_db()
    uid = current_user["id"]
    res = await save_uploaded_file(file, folder="ngo_docs", allow_pdf=True)
    await db["ngo_profiles"].update_one(
        {"user_id": uid},
        {
            "$push": {"verification_documents": res["url"]},
            "$set": {"updated_at": utc_now()},
        },
    )
    await log_audit(uid, "ngo", "ngo_document_uploaded", "ngo_profile", uid, {"url": res["url"]})
    await realtime_hub.send_to_roles(["admin"], "account_updated", {"user_id": uid, "action": "document_uploaded"})
    return res


@router.post("/donations/{donation_id}/confirm-receipt")
async def confirm_receipt(
    donation_id: str,
    current_user: dict[str, Any] = Depends(require_roles("ngo")),
) -> dict[str, Any]:
    db = get_db()
    uid = current_user["id"]
    donation = await db["donations"].find_one({"_id": donation_id})
    if not donation:
        raise HTTPException(status_code=404, detail="Donation not found.")
    is_assigned = donation.get("assigned_ngo_id") == uid or uid in (donation.get("assigned_ngo_ids") or [])
    if not is_assigned:
        raise HTTPException(status_code=403, detail="This donation is not assigned to your NGO.")

    now = utc_now()
    await db["donations"].update_one(
        {"_id": donation_id},
        {"$set": {"status": "completed", "updated_at": now}},
    )
    await db["collection_tasks"].update_many(
        {"donation_id": donation_id, "ngo_id": uid},
        {"$set": {"status": "completed", "updated_at": now}},
    )
    await create_notification(
        user_id=donation["donor_id"],
        notif_type="delivery_completed",
        title_en=f"Distribution Completed: {donation['food_name']}",
        title_ta=f"உணவு விநியோகம் முடிந்தது: {donation['food_name']}",
        message_en="The NGO has confirmed safe receipt and distribution to beneficiaries.",
        message_ta="தன்னார்வ நிறுவனம் உணவைப் பெற்று பயனாளிகளுக்கு வழங்கியதை உறுதிப்படுத்தியது.",
        related_id=donation_id,
    )
    await log_audit(uid, "ngo", "donation_receipt_confirmed", "donation", donation_id)
    await realtime_hub.send_to_user(donation["donor_id"], "donation_updated", {"donation_id": donation_id, "status": "completed"})
    await realtime_hub.send_to_user(uid, "donation_updated", {"donation_id": donation_id, "status": "completed"})
    await realtime_hub.send_to_roles(["admin", "volunteer"], "task_updated", {"donation_id": donation_id, "status": "completed"})
    await realtime_hub.broadcast_public("impact_updated", {"donation_id": donation_id})
    return {"message": "Receipt confirmed and donation marked as completed."}
