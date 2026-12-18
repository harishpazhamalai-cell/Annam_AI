import asyncio
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from app.ai.matching_engine import compute_match_score
from app.database.mongodb import get_db
from app.middleware.auth import get_current_user, require_roles
from app.schemas.donation import (
    DonationCreateRequest,
    DonationRequestCreate,
    DonationRequestDecision,
    DonationUpdateRequest,
)
from app.services.audit_service import log_audit
from app.services.location_service import haversine_km, mask_location_for_public
from app.services.notification_service import create_notification
from app.services.realtime_service import realtime_hub
from app.services.safety_service import evaluate_food_safety, upsert_safety_record
from app.services.storage_service import save_uploaded_file
from app.utils.helpers import new_id, parse_dt, safe_regex_filter, sanitize_doc, sanitize_text, utc_now

router = APIRouter(prefix="/donations", tags=["Donations"])

_RESERVATION_LOCKS: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


async def _refresh_matches_for_donation(db: Any, donation: dict[str, Any]) -> list[dict[str, Any]]:
    donation_id = str(donation["_id"])
    await db["matches"].delete_many({"donation_id": donation_id})
    ngos = await db["ngo_profiles"].find({"verification_status": "approved"}).to_list(length=200)
    results = []
    now = utc_now()
    for ngo in ngos:
        scored = compute_match_score(donation, ngo)
        if scored:
            scored["_id"] = new_id("mat")
            scored["created_at"] = now
            results.append(scored)
    results.sort(key=lambda r: r["match_score"], reverse=True)
    if results:
        await db["matches"].insert_many(results)
    return [sanitize_doc(r) or {} for r in results]


def _can_view_exact_address(donation: dict[str, Any], user: dict[str, Any]) -> bool:
    role = user.get("role")
    uid = user.get("id")
    if role == "admin":
        return True
    if role == "donor" and donation.get("donor_id") == uid:
        return True
    if role == "ngo" and (
        donation.get("assigned_ngo_id") == uid or uid in (donation.get("assigned_ngo_ids") or [])
    ):
        return True
    if role == "volunteer" and donation.get("assigned_volunteer_id") == uid:
        return True
    return False


@router.post("/upload-image")
async def upload_donation_image(
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(require_roles("donor", "admin")),
) -> dict[str, Any]:
    return await save_uploaded_file(file, folder="donations", allow_pdf=False)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_donation(
    payload: DonationCreateRequest,
    current_user: dict[str, Any] = Depends(require_roles("donor", "admin")),
) -> dict[str, Any]:
    db = get_db()
    uid = current_user["id"]
    donor_profile = await db["donor_profiles"].find_one({"user_id": uid})
    donor_name = (
        donor_profile.get("organization_name")
        if donor_profile
        else current_user.get("full_name", "Food Donor")
    )

    safety = evaluate_food_safety(
        payload.food_category,
        payload.storage_requirement,
        payload.prepared_at,
        payload.collection_deadline,
        payload.storage_temperature_c,
        payload.hygiene_confirmed,
        payload.is_properly_labeled,
    )

    now = utc_now()
    donation_id = new_id("don")
    initial_status = "available" if safety["fssai_compliant"] else "flagged_unsafe"

    doc = {
        "_id": donation_id,
        "donor_id": uid,
        "donor_name": sanitize_text(donor_name, 160),
        "food_name": sanitize_text(payload.food_name, 160),
        "food_category": payload.food_category,
        "food_type": payload.food_type,
        "quantity": payload.quantity,
        "original_quantity": payload.quantity,
        "remaining_quantity": payload.quantity,
        "reserved_quantity": 0.0,
        "quantity_unit": payload.quantity_unit,
        "prepared_at": payload.prepared_at,
        "collection_deadline": payload.collection_deadline,
        "storage_requirement": payload.storage_requirement,
        "storage_temperature_c": payload.storage_temperature_c,
        "allergens": [sanitize_text(a, 50) for a in payload.allergens],
        "is_properly_labeled": payload.is_properly_labeled,
        "hygiene_confirmed": payload.hygiene_confirmed,
        "safety_notes": sanitize_text(payload.safety_notes, 400),
        "pickup_address": sanitize_text(payload.pickup_address, 300),
        "area_zone": sanitize_text(payload.area_zone, 120),
        "city": sanitize_text(payload.city, 80),
        "latitude": payload.latitude,
        "longitude": payload.longitude,
        "additional_instructions": sanitize_text(payload.additional_instructions, 500),
        "image_url": payload.image_url,
        "ai_classification": payload.ai_classification,
        "status": initial_status,
        "assigned_ngo_id": None,
        "assigned_ngo_ids": [],
        "assigned_ngo_name": None,
        "assigned_volunteer_id": None,
        "fssai_compliant": safety["fssai_compliant"],
        "risk_level": safety["risk_level"],
        "safety_flags": safety["safety_flags"],
        "created_at": now,
        "updated_at": now,
    }
    await db["donations"].insert_one(doc)
    await upsert_safety_record(
        donation_id,
        uid,
        safety,
        doc["allergens"],
        payload.storage_requirement,
        payload.storage_temperature_c,
        doc["safety_notes"],
    )

    matches: list[dict[str, Any]] = []
    if initial_status == "available":
        matches = await _refresh_matches_for_donation(db, doc)
        for m in matches[:3]:
            await create_notification(
                user_id=m["ngo_id"],
                notif_type="new_donation_nearby",
                title_en=f"New {m['match_score']}% AI Match: {doc['food_name']}",
                title_ta=f"புதிய {m['match_score']}% AI பொருத்தம்: {doc['food_name']}",
                message_en=(
                    f"{donor_name} listed {payload.quantity} {payload.quantity_unit} "
                    f"({m['distance_km']} km away in {doc['area_zone']})."
                ),
                message_ta=(
                    f"{donor_name} {payload.quantity} {payload.quantity_unit} உணவை "
                    f"{doc['area_zone']} பகுதியில் பதிவு செய்துள்ளது."
                ),
                related_id=donation_id,
            )

    await log_audit(uid, current_user["role"], "donation_created", "donation", donation_id, {"status": initial_status})
    await realtime_hub.send_to_roles(["ngo", "admin"], "donation_updated", {"donation_id": donation_id, "action": "created"})
    await realtime_hub.send_to_user(uid, "donation_updated", {"donation_id": donation_id, "action": "created"})
    await realtime_hub.broadcast_public("impact_updated", {"donation_id": donation_id})

    return {"donation": sanitize_doc(doc), "matches": matches}


@router.get("")
async def list_donations(
    mine: bool = Query(default=False),
    status_filter: str | None = Query(default=None, alias="status"),
    city: str | None = Query(default=None),
    category: str | None = Query(default=None),
    food_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
    only_compliant: bool = Query(default=False),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    query: dict[str, Any] = {}
    if mine:
        query["donor_id"] = current_user["id"]
    elif current_user["role"] == "ngo":
        uid = current_user["id"]
        query["$or"] = [
            {"status": {"$in": ["available", "requested"]}, "fssai_compliant": True},
            {"assigned_ngo_id": uid},
            {"assigned_ngo_ids": uid},
        ]

    if status_filter:
        query["status"] = sanitize_text(status_filter, 40)
    if city:
        city_rx = safe_regex_filter(city)
        if city_rx:
            query["city"] = city_rx
    if category:
        query["food_category"] = sanitize_text(category, 40)
    if food_type:
        query["food_type"] = sanitize_text(food_type, 20)
    if only_compliant:
        query["fssai_compliant"] = True

    search_rx = safe_regex_filter(search)
    if search_rx:
        query["$and"] = query.get("$and", []) + [
            {
                "$or": [
                    {"food_name": search_rx},
                    {"area_zone": search_rx},
                    {"donor_name": search_rx},
                    {"city": search_rx},
                ]
            }
        ]

    docs = await db["donations"].find(query).sort("created_at", -1).to_list(length=200)
    now = utc_now()

    ngo_profile = None
    if current_user["role"] == "ngo":
        ngo_profile = await db["ngo_profiles"].find_one({"user_id": current_user["id"]})

    items: list[dict[str, Any]] = []
    for raw in docs:
        deadline = parse_dt(raw["collection_deadline"])
        if raw.get("status") in ("available", "requested") and deadline <= now:
            await db["donations"].update_one(
                {"_id": raw["_id"]},
                {"$set": {"status": "expired", "fssai_compliant": False, "updated_at": now}},
            )
            raw["status"] = "expired"
            raw["fssai_compliant"] = False

        if raw.get("remaining_quantity") is None:
            raw["remaining_quantity"] = raw.get("quantity", 0)

        clean = sanitize_doc(raw) or {}
        if not _can_view_exact_address(raw, current_user):
            clean = mask_location_for_public(clean)
        if ngo_profile:
            clean["distance_km"] = haversine_km(
                float(raw.get("latitude", 13.0827)),
                float(raw.get("longitude", 80.2707)),
                float(ngo_profile.get("latitude", 13.0827)),
                float(ngo_profile.get("longitude", 80.2707)),
            )
        items.append(clean)

    return {"donations": items}


@router.get("/{donation_id}")
async def get_donation_detail(
    donation_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    raw = await db["donations"].find_one({"_id": donation_id})
    if not raw:
        raise HTTPException(status_code=404, detail="Donation not found.")
    clean = sanitize_doc(raw) or {}
    if not _can_view_exact_address(raw, current_user):
        clean = mask_location_for_public(clean)

    requests_raw = await db["donation_requests"].find({"donation_id": donation_id}).to_list(length=50)
    matches_raw = await db["matches"].find({"donation_id": donation_id}).sort("match_score", -1).to_list(length=20)
    safety_raw = await db["food_safety_records"].find_one({"donation_id": donation_id})

    return {
        "donation": clean,
        "requests": [sanitize_doc(r) for r in requests_raw],
        "matches": [sanitize_doc(m) for m in matches_raw],
        "safety_record": sanitize_doc(safety_raw),
    }


@router.put("/{donation_id}")
async def update_donation(
    donation_id: str,
    payload: DonationUpdateRequest,
    current_user: dict[str, Any] = Depends(require_roles("donor", "admin")),
) -> dict[str, Any]:
    db = get_db()
    raw = await db["donations"].find_one({"_id": donation_id})
    if not raw:
        raise HTTPException(status_code=404, detail="Donation not found.")
    if current_user["role"] != "admin" and raw["donor_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="You can only edit your own donations.")
    if raw["status"] not in ("available", "requested", "flagged_unsafe"):
        raise HTTPException(status_code=400, detail="Only pending/available donations can be edited.")

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    for txt_key in ("food_name", "pickup_address", "area_zone", "additional_instructions"):
        if txt_key in updates:
            updates[txt_key] = sanitize_text(updates[txt_key], 500)
    if "quantity" in updates:
        reserved = float(raw.get("reserved_quantity", 0))
        updates["remaining_quantity"] = max(0.0, float(updates["quantity"]) - reserved)

    updates["updated_at"] = utc_now()
    merged = {**raw, **updates}

    safety = evaluate_food_safety(
        merged["food_category"],
        merged["storage_requirement"],
        merged["prepared_at"],
        merged["collection_deadline"],
        merged.get("storage_temperature_c"),
        merged.get("hygiene_confirmed", True),
        merged.get("is_properly_labeled", True),
    )
    updates["fssai_compliant"] = safety["fssai_compliant"]
    updates["risk_level"] = safety["risk_level"]
    updates["safety_flags"] = safety["safety_flags"]
    if safety["fssai_compliant"] and raw["status"] == "flagged_unsafe":
        updates["status"] = "available"
    elif not safety["fssai_compliant"]:
        updates["status"] = "flagged_unsafe"

    await db["donations"].update_one({"_id": donation_id}, {"$set": updates})
    updated = await db["donations"].find_one({"_id": donation_id})
    if updated and updated.get("status") == "available":
        await _refresh_matches_for_donation(db, updated)

    await log_audit(current_user["id"], current_user["role"], "donation_updated", "donation", donation_id)
    await realtime_hub.send_to_roles(["ngo", "admin"], "donation_updated", {"donation_id": donation_id, "action": "updated"})
    await realtime_hub.send_to_user(raw["donor_id"], "donation_updated", {"donation_id": donation_id, "action": "updated"})
    return {"donation": sanitize_doc(updated)}


@router.post("/{donation_id}/cancel")
async def cancel_donation(
    donation_id: str,
    current_user: dict[str, Any] = Depends(require_roles("donor", "admin")),
) -> dict[str, Any]:
    db = get_db()
    raw = await db["donations"].find_one({"_id": donation_id})
    if not raw:
        raise HTTPException(status_code=404, detail="Donation not found.")
    if current_user["role"] != "admin" and raw["donor_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Unauthorized.")
    if raw["status"] in ("picked_up", "delivered", "completed"):
        raise HTTPException(status_code=400, detail="Cannot cancel a donation already in transit or completed.")

    now = utc_now()
    await db["donations"].update_one(
        {"_id": donation_id},
        {"$set": {"status": "cancelled", "remaining_quantity": 0.0, "updated_at": now}},
    )
    await db["donation_requests"].update_many(
        {"donation_id": donation_id, "status": "pending"},
        {"$set": {"status": "cancelled", "updated_at": now}},
    )
    await log_audit(current_user["id"], current_user["role"], "donation_cancelled", "donation", donation_id)
    await realtime_hub.send_to_roles(["ngo", "admin"], "donation_updated", {"donation_id": donation_id, "action": "cancelled"})
    await realtime_hub.send_to_user(raw["donor_id"], "donation_updated", {"donation_id": donation_id, "action": "cancelled"})
    await realtime_hub.broadcast_public("impact_updated", {"donation_id": donation_id})
    return {"message": "Donation cancelled successfully."}


@router.post("/{donation_id}/request", status_code=status.HTTP_201_CREATED)
async def request_donation(
    donation_id: str,
    payload: DonationRequestCreate,
    current_user: dict[str, Any] = Depends(require_roles("ngo")),
) -> dict[str, Any]:
    db = get_db()
    ngo_profile = await db["ngo_profiles"].find_one({"user_id": current_user["id"]})
    if not ngo_profile or ngo_profile.get("verification_status") != "approved":
        raise HTTPException(
            status_code=403,
            detail="Only administrator-approved NGOs can request or claim donations.",
        )

    async with _RESERVATION_LOCKS[donation_id]:
        donation = await db["donations"].find_one({"_id": donation_id})
        if not donation:
            raise HTTPException(status_code=404, detail="Donation not found.")
        if not donation.get("fssai_compliant"):
            raise HTTPException(status_code=400, detail="This donation failed FSSAI safety validation and cannot be claimed.")
        if donation["status"] not in ("available", "requested"):
            raise HTTPException(status_code=409, detail=f"Donation is currently '{donation['status']}' and unavailable.")

        avail_qty = float(
            donation["remaining_quantity"]
            if donation.get("remaining_quantity") is not None
            else donation["quantity"]
        )
        if avail_qty <= 0:
            raise HTTPException(status_code=409, detail="No remaining quantity left to claim.")

        existing = await db["donation_requests"].find_one(
            {"donation_id": donation_id, "ngo_id": current_user["id"], "status": "pending"}
        )
        if existing:
            raise HTTPException(status_code=409, detail="You already have a pending request for this donation.")

        now = utc_now()
        req_id = new_id("req")
        req_qty = round(min(float(payload.requested_quantity), avail_qty), 2)
        req_doc = {
            "_id": req_id,
            "donation_id": donation_id,
            "donor_id": donation["donor_id"],
            "ngo_id": current_user["id"],
            "ngo_name": ngo_profile.get("organization_name", current_user["full_name"]),
            "requested_quantity": req_qty,
            "notes": sanitize_text(payload.notes, 400),
            "self_pickup": payload.self_pickup,
            "status": "pending",
            "created_at": now,
            "updated_at": now,
        }
        await db["donation_requests"].insert_one(req_doc)
        await db["donations"].update_one(
            {"_id": donation_id, "status": "available"},
            {"$set": {"status": "requested", "updated_at": now}},
        )

    await create_notification(
        user_id=donation["donor_id"],
        notif_type="ngo_request",
        title_en=f"NGO Request: {req_doc['ngo_name']}",
        title_ta=f"NGO கோரிக்கை: {req_doc['ngo_name']}",
        message_en=f"{req_doc['ngo_name']} requested {req_doc['requested_quantity']} {donation['quantity_unit']} of {donation['food_name']}.",
        message_ta=f"{req_doc['ngo_name']} {req_doc['requested_quantity']} {donation['quantity_unit']} உணவு கோரியுள்ளது.",
        related_id=donation_id,
    )
    await log_audit(current_user["id"], "ngo", "donation_requested", "donation", donation_id, {"request_id": req_id})
    await realtime_hub.send_to_user(donation["donor_id"], "request_updated", {"request_id": req_id, "donation_id": donation_id})
    await realtime_hub.send_to_roles(["ngo", "admin"], "donation_updated", {"donation_id": donation_id, "action": "requested"})
    return {"request": sanitize_doc(req_doc)}


@router.get("/requests/incoming")
async def list_incoming_requests(
    current_user: dict[str, Any] = Depends(require_roles("donor", "admin")),
) -> dict[str, Any]:
    db = get_db()
    q = {} if current_user["role"] == "admin" else {"donor_id": current_user["id"]}
    reqs = await db["donation_requests"].find(q).sort("created_at", -1).to_list(length=100)
    enriched = []
    for r in reqs:
        d = await db["donations"].find_one({"_id": r["donation_id"]})
        item = sanitize_doc(r) or {}
        if d:
            item["food_name"] = d.get("food_name")
            item["quantity_unit"] = d.get("quantity_unit")
            item["collection_deadline"] = d.get("collection_deadline")
        enriched.append(item)
    return {"requests": enriched}


@router.post("/requests/{request_id}/decide")
async def decide_donation_request(
    request_id: str,
    payload: DonationRequestDecision,
    current_user: dict[str, Any] = Depends(require_roles("donor", "admin")),
) -> dict[str, Any]:
    db = get_db()
    req_peek = await db["donation_requests"].find_one({"_id": request_id})
    if not req_peek:
        raise HTTPException(status_code=404, detail="Donation request not found.")
    if current_user["role"] != "admin" and req_peek["donor_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Unauthorized.")

    donation_id = req_peek["donation_id"]

    async with _RESERVATION_LOCKS[donation_id]:
        req = await db["donation_requests"].find_one({"_id": request_id})
        if not req or req["status"] != "pending":
            raise HTTPException(status_code=409, detail="This request has already been processed.")

        now = utc_now()
        donation = await db["donations"].find_one({"_id": donation_id})
        if not donation:
            raise HTTPException(status_code=404, detail="Parent donation not found.")

        if payload.action == "reject":
            res_req = await db["donation_requests"].update_one(
                {"_id": request_id, "status": "pending"},
                {"$set": {"status": "rejected", "decision_notes": sanitize_text(payload.notes, 300), "updated_at": now}},
            )
            if res_req.modified_count == 0:
                raise HTTPException(status_code=409, detail="Request already processed.")

            other_pending = await db["donation_requests"].count_documents(
                {"donation_id": donation_id, "status": "pending"}
            )
            if other_pending == 0 and donation["status"] == "requested":
                await db["donations"].update_one(
                    {"_id": donation_id, "status": "requested"},
                    {"$set": {"status": "available", "updated_at": now}},
                )
            await create_notification(
                user_id=req["ngo_id"],
                notif_type="request_rejected",
                title_en="Donation Request Declined",
                title_ta="தானக் கோரிக்கை நிராகரிக்கப்பட்டது",
                message_en=f"Your request for {donation['food_name']} was declined by the donor.",
                message_ta=f"{donation['food_name']} கோரிக்கையை நன்கொடையாளர் நிராகரித்தார்.",
                related_id=donation_id,
            )
            await realtime_hub.send_to_user(req["ngo_id"], "request_updated", {"request_id": request_id, "status": "rejected"})
            await realtime_hub.send_to_roles(["ngo", "admin"], "donation_updated", {"donation_id": donation_id})
            return {"message": "Request rejected."}

        # Atomic reservation check & decrement
        if donation["status"] not in ("available", "requested"):
            raise HTTPException(status_code=409, detail="Donation is no longer available for reservation.")

        current_remaining = float(
            donation["remaining_quantity"]
            if donation.get("remaining_quantity") is not None
            else donation["quantity"]
        )
        req_qty = float(req["requested_quantity"])
        if req_qty > current_remaining or current_remaining <= 0:
            raise HTTPException(
                status_code=409,
                detail="Insufficient remaining quantity; another NGO has already claimed this food.",
            )

        new_remaining = round(max(0.0, current_remaining - req_qty), 2)
        new_reserved = round(float(donation.get("reserved_quantity", 0.0)) + req_qty, 2)
        next_status = "accepted" if new_remaining <= 0 else "available"

        # Conditional update on donation ensuring atomic state guard
        don_filter: dict[str, Any] = {
            "_id": donation_id,
            "status": {"$in": ["available", "requested"]},
        }
        if donation.get("remaining_quantity") is not None:
            don_filter["remaining_quantity"] = {"$gte": req_qty}

        ngo_profile = await db["ngo_profiles"].find_one({"user_id": req["ngo_id"]})
        volunteer_doc = None
        if payload.volunteer_id:
            volunteer_doc = await db["users"].find_one({"_id": payload.volunteer_id, "role": "volunteer"})
        else:
            vp = await db["volunteer_profiles"].find_one({"verification_status": "approved", "is_available": True})
            if vp:
                volunteer_doc = await db["users"].find_one({"_id": vp["user_id"]})

        assigned_vol_id = str(volunteer_doc["_id"]) if (volunteer_doc and not req.get("self_pickup")) else None
        assigned_vol_name = volunteer_doc.get("full_name") if (volunteer_doc and not req.get("self_pickup")) else None

        don_update_res = await db["donations"].update_one(
            don_filter,
            {
                "$set": {
                    "status": next_status,
                    "remaining_quantity": new_remaining,
                    "reserved_quantity": new_reserved,
                    "assigned_ngo_id": req["ngo_id"],
                    "assigned_ngo_name": req["ngo_name"],
                    "assigned_volunteer_id": assigned_vol_id,
                    "updated_at": now,
                },
                "$addToSet": {"assigned_ngo_ids": req["ngo_id"]},
            },
        )
        if don_update_res.modified_count == 0:
            raise HTTPException(
                status_code=409,
                detail="Donation reservation conflict; please refresh and retry.",
            )

        await db["donation_requests"].update_one(
            {"_id": request_id, "status": "pending"},
            {"$set": {"status": "accepted", "decision_notes": sanitize_text(payload.notes, 300), "updated_at": now}},
        )

        # If zero quantity remains, auto-reject competing pending requests
        if new_remaining <= 0:
            competing = await db["donation_requests"].find(
                {"donation_id": donation_id, "_id": {"$ne": request_id}, "status": "pending"}
            ).to_list(length=50)
            await db["donation_requests"].update_many(
                {"donation_id": donation_id, "_id": {"$ne": request_id}, "status": "pending"},
                {"$set": {"status": "rejected", "decision_notes": "Claimed by another NGO", "updated_at": now}},
            )
            for c_req in competing:
                await create_notification(
                    user_id=c_req["ngo_id"],
                    notif_type="request_rejected",
                    title_en="Donation Already Claimed",
                    title_ta="உணவு தானம் ஏற்கனவே பெறப்பட்டது",
                    message_en=f"{donation['food_name']} has been fully claimed.",
                    message_ta=f"{donation['food_name']} முழுமையாக ஒதுக்கப்பட்டுவிட்டது.",
                    related_id=donation_id,
                )

    task_id = new_id("tsk")
    task_status = "assigned" if assigned_vol_id else "pending"
    task_doc = {
        "_id": task_id,
        "donation_id": donation_id,
        "donor_id": donation["donor_id"],
        "donor_name": donation["donor_name"],
        "ngo_id": req["ngo_id"],
        "ngo_name": req["ngo_name"],
        "volunteer_id": assigned_vol_id,
        "volunteer_name": assigned_vol_name,
        "pickup_address": donation["pickup_address"],
        "pickup_lat": donation["latitude"],
        "pickup_lon": donation["longitude"],
        "destination_address": ngo_profile["address"] if ngo_profile else "NGO Location",
        "dest_lat": ngo_profile["latitude"] if ngo_profile else 13.0827,
        "dest_lon": ngo_profile["longitude"] if ngo_profile else 80.2707,
        "food_name": donation["food_name"],
        "quantity": req_qty,
        "quantity_unit": donation["quantity_unit"],
        "status": task_status,
        "temperature_at_pickup_c": donation.get("storage_temperature_c"),
        "beneficiaries_served": None,
        "notes": sanitize_text(payload.notes, 300) or "Handle with FSSAI hygiene standards.",
        "created_at": now,
        "updated_at": now,
    }
    await db["collection_tasks"].insert_one(task_doc)

    await create_notification(
        user_id=req["ngo_id"],
        notif_type="donation_accepted",
        title_en=f"Donation Confirmed: {donation['food_name']}",
        title_ta=f"தானம் உறுதி செய்யப்பட்டது: {donation['food_name']}",
        message_en=f"Pickup confirmed from {donation['donor_name']} ({req_qty} {donation['quantity_unit']}). Exact address unlocked.",
        message_ta=f"{donation['donor_name']} இடமிருந்து உணவு உறுதி செய்யப்பட்டது.",
        related_id=donation_id,
    )
    if assigned_vol_id:
        await create_notification(
            user_id=assigned_vol_id,
            notif_type="volunteer_assignment",
            title_en=f"New Pickup Assigned: {donation['food_name']}",
            title_ta=f"புதிய சேகரிப்பு பணி: {donation['food_name']}",
            message_en=f"Collect from {donation['area_zone']} and deliver to {req['ngo_name']}.",
            message_ta=f"{donation['area_zone']} பகுதியிலிருந்து {req['ngo_name']} நிறுவனத்திற்கு வழங்கவும்.",
            related_id=task_id,
        )

    await log_audit(
        current_user["id"],
        current_user["role"],
        "donation_request_accepted",
        "donation",
        donation_id,
        {"ngo_id": req["ngo_id"], "task_id": task_id, "remaining_quantity": new_remaining},
    )

    await realtime_hub.send_to_roles(["ngo", "volunteer", "admin"], "donation_updated", {"donation_id": donation_id, "status": next_status})
    await realtime_hub.send_to_user(donation["donor_id"], "donation_updated", {"donation_id": donation_id, "status": next_status})
    await realtime_hub.send_to_user(req["ngo_id"], "request_updated", {"request_id": request_id, "status": "accepted"})
    await realtime_hub.send_to_roles(["volunteer", "admin"], "task_updated", {"task_id": task_id, "status": task_status})
    await realtime_hub.broadcast_public("impact_updated", {"donation_id": donation_id})

    return {"message": "Request accepted and collection task created.", "task": sanitize_doc(task_doc)}
