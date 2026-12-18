import asyncio
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.database.mongodb import get_db
from app.middleware.auth import require_roles
from app.schemas.operations import VolunteerTaskStatusUpdate
from app.services.audit_service import log_audit
from app.services.location_service import calculate_route
from app.services.notification_service import create_notification
from app.services.realtime_service import realtime_hub
from app.utils.helpers import sanitize_doc, sanitize_text, utc_now

router = APIRouter(prefix="/volunteers", tags=["Volunteers"])

_TASK_LOCKS: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

VALID_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"assigned"},
    "assigned": {"picked_up"},
    "picked_up": {"delivered", "completed"},
    "delivered": {"completed"},
    "completed": set(),
}


@router.get("/dashboard")
async def volunteer_dashboard(
    current_user: dict[str, Any] = Depends(require_roles("volunteer")),
) -> dict[str, Any]:
    db = get_db()
    uid = current_user["id"]
    profile = await db["volunteer_profiles"].find_one({"user_id": uid})

    available_raw = await db["collection_tasks"].find({"status": "pending", "volunteer_id": None}).to_list(length=50)
    available_tasks = []
    for t in available_raw:
        clean = sanitize_doc(t) or {}
        clean["pickup_address"] = f"{t.get('donor_name', 'Verified Donor')} (Exact street address revealed on task claim)"
        available_tasks.append(clean)

    my_tasks_raw = await db["collection_tasks"].find({"volunteer_id": uid}).sort("updated_at", -1).to_list(length=100)
    my_tasks = []
    for t in my_tasks_raw:
        clean = sanitize_doc(t) or {}
        clean["route"] = await calculate_route(
            float(t.get("pickup_lat", 13.04)),
            float(t.get("pickup_lon", 80.23)),
            float(t.get("dest_lat", 13.03)),
            float(t.get("dest_lon", 80.26)),
        )
        my_tasks.append(clean)

    return {
        "profile": sanitize_doc(profile),
        "available_tasks": available_tasks,
        "my_tasks": my_tasks,
    }


@router.post("/tasks/{task_id}/claim")
async def claim_task(
    task_id: str,
    current_user: dict[str, Any] = Depends(require_roles("volunteer")),
) -> dict[str, Any]:
    db = get_db()
    uid = current_user["id"]
    vp = await db["volunteer_profiles"].find_one({"user_id": uid})
    if not vp or vp.get("verification_status") != "approved":
        raise HTTPException(
            status_code=403,
            detail="Only administrator-verified volunteers can claim pickup tasks.",
        )

    async with _TASK_LOCKS[task_id]:
        task = await db["collection_tasks"].find_one({"_id": task_id})
        if not task:
            raise HTTPException(status_code=404, detail="Collection task not found.")

        now = utc_now()
        res = await db["collection_tasks"].update_one(
            {"_id": task_id, "status": "pending", "volunteer_id": None},
            {
                "$set": {
                    "volunteer_id": uid,
                    "volunteer_name": current_user["full_name"],
                    "status": "assigned",
                    "updated_at": now,
                }
            },
        )
        if res.modified_count == 0:
            raise HTTPException(status_code=409, detail="Task was already claimed by another volunteer.")

    await db["donations"].update_one(
        {"_id": task["donation_id"]},
        {"$set": {"assigned_volunteer_id": uid, "updated_at": now}},
    )
    await create_notification(
        user_id=task["donor_id"],
        notif_type="volunteer_assignment",
        title_en=f"Volunteer Assigned: {current_user['full_name']}",
        title_ta=f"தன்னார்வலர் நியமிக்கப்பட்டார்: {current_user['full_name']}",
        message_en=f"{current_user['full_name']} will pick up {task['food_name']}.",
        message_ta=f"{current_user['full_name']} {task['food_name']} உணவை சேகரிக்க வருகிறார்.",
        related_id=task["donation_id"],
    )
    await log_audit(uid, "volunteer", "task_claimed", "collection_task", task_id)
    await realtime_hub.send_to_roles(["volunteer", "admin"], "task_updated", {"task_id": task_id, "status": "assigned"})
    await realtime_hub.send_to_user(task["donor_id"], "donation_updated", {"donation_id": task["donation_id"]})
    await realtime_hub.send_to_user(task["ngo_id"], "donation_updated", {"donation_id": task["donation_id"]})

    updated = await db["collection_tasks"].find_one({"_id": task_id})
    return {"task": sanitize_doc(updated)}


@router.patch("/tasks/{task_id}/status")
async def update_task_status(
    task_id: str,
    payload: VolunteerTaskStatusUpdate,
    current_user: dict[str, Any] = Depends(require_roles("volunteer", "admin")),
) -> dict[str, Any]:
    db = get_db()
    async with _TASK_LOCKS[task_id]:
        task = await db["collection_tasks"].find_one({"_id": task_id})
        if not task:
            raise HTTPException(status_code=404, detail="Task not found.")
        if current_user["role"] != "admin" and task.get("volunteer_id") != current_user["id"]:
            raise HTTPException(status_code=403, detail="Unauthorized.")

        cur_status = task["status"]
        if payload.status not in VALID_TRANSITIONS.get(cur_status, set()):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status transition from '{cur_status}' to '{payload.status}'.",
            )

        now = utc_now()
        updates: dict[str, Any] = {"status": payload.status, "updated_at": now}
        if payload.notes:
            updates["notes"] = sanitize_text(payload.notes, 400)
        if payload.temperature_at_pickup_c is not None:
            updates["temperature_at_pickup_c"] = payload.temperature_at_pickup_c
        if payload.beneficiaries_served is not None:
            updates["beneficiaries_served"] = payload.beneficiaries_served

        res = await db["collection_tasks"].update_one(
            {"_id": task_id, "status": cur_status},
            {"$set": updates},
        )
        if res.modified_count == 0:
            raise HTTPException(status_code=409, detail="Concurrent task update detected; please retry.")

    await db["donations"].update_one(
        {"_id": task["donation_id"]},
        {"$set": {"status": payload.status, "updated_at": now}},
    )

    if payload.status == "completed" and task.get("volunteer_id"):
        await db["volunteer_profiles"].update_one(
            {"user_id": task["volunteer_id"]},
            {"$inc": {"completed_deliveries": 1}, "$set": {"updated_at": now}},
        )

    for target_uid in (task["donor_id"], task["ngo_id"]):
        await create_notification(
            user_id=target_uid,
            notif_type=f"task_{payload.status}",
            title_en=f"Delivery Update: {payload.status.replace('_', ' ').title()}",
            title_ta=f"விநியோக நிலை: {payload.status}",
            message_en=f"{task['food_name']} is now '{payload.status.replace('_', ' ')}'.",
            message_ta=f"{task['food_name']} நிலை '{payload.status}' என மாற்றப்பட்டது.",
            related_id=task["donation_id"],
        )

    await log_audit(
        current_user["id"],
        current_user["role"],
        f"task_status_{payload.status}",
        "collection_task",
        task_id,
    )
    await realtime_hub.send_to_roles(["admin", "volunteer"], "task_updated", {"task_id": task_id, "status": payload.status})
    await realtime_hub.send_to_user(task["donor_id"], "donation_updated", {"donation_id": task["donation_id"], "status": payload.status})
    await realtime_hub.send_to_user(task["ngo_id"], "donation_updated", {"donation_id": task["donation_id"], "status": payload.status})
    if payload.status == "completed":
        await realtime_hub.broadcast_public("impact_updated", {"donation_id": task["donation_id"]})

    updated = await db["collection_tasks"].find_one({"_id": task_id})
    return {"task": sanitize_doc(updated)}
