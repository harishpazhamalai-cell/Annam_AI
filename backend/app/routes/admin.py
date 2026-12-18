import csv
import io
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.database.mongodb import get_db
from app.middleware.auth import get_current_user, require_roles
from app.schemas.operations import (
    AdminVerificationDecision,
    ReportCreateRequest,
    ReportResolveRequest,
)
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification
from app.services.realtime_service import realtime_hub
from app.utils.helpers import new_id, sanitize_doc, sanitize_text, utc_now

router = APIRouter(prefix="/admin", tags=["Admin & Compliance"])


@router.get("/overview")
async def admin_overview(
    current_user: dict[str, Any] = Depends(require_roles("admin")),
) -> dict[str, Any]:
    db = get_db()
    users = await db["users"].find({}).to_list(length=500)
    ngos = await db["ngo_profiles"].find({}).to_list(length=200)
    donors = await db["donor_profiles"].find({}).to_list(length=200)
    volunteers = await db["volunteer_profiles"].find({}).to_list(length=200)
    donations = await db["donations"].find({}).sort("created_at", -1).to_list(length=500)
    tasks = await db["collection_tasks"].find({}).sort("updated_at", -1).to_list(length=200)
    reports = await db["impact_reports"].find({}).to_list(length=24)
    complaints = await db["audit_logs"].find({"action": "abuse_report_created"}).sort("created_at", -1).to_list(length=50)
    audit_logs = await db["audit_logs"].find({}).sort("created_at", -1).to_list(length=50)

    total_qty = sum(float(d.get("quantity", 0)) for d in donations)
    completed_count = sum(1 for d in donations if d.get("status") in ("completed", "delivered"))
    pending_approvals = sum(1 for u in users if u.get("verification_status") == "pending")
    active_tasks = sum(1 for t in tasks if t.get("status") in ("pending", "assigned", "picked_up"))

    return {
        "kpis": {
            "total_users": len(users),
            "total_donors": sum(1 for u in users if u.get("role") == "donor"),
            "total_ngos": sum(1 for u in users if u.get("role") == "ngo"),
            "total_volunteers": sum(1 for u in users if u.get("role") == "volunteer"),
            "total_donations": len(donations),
            "food_quantity_donated": round(total_qty, 1),
            "completed_distributions": completed_count,
            "pending_approvals": pending_approvals,
            "active_collection_tasks": active_tasks,
        },
        "users": [sanitize_doc(u) for u in users],
        "ngos": [sanitize_doc(n) for n in ngos],
        "donors": [sanitize_doc(d) for d in donors],
        "volunteers": [sanitize_doc(v) for v in volunteers],
        "donations": [sanitize_doc(d) for d in donations],
        "tasks": [sanitize_doc(t) for t in tasks],
        "impact_series": [sanitize_doc(r) for r in reports],
        "complaints": [sanitize_doc(c) for c in complaints],
        "audit_logs": [sanitize_doc(a) for a in audit_logs],
    }


@router.patch("/users/{user_id}/verification")
async def decide_user_verification(
    user_id: str,
    payload: AdminVerificationDecision,
    current_user: dict[str, Any] = Depends(require_roles("admin")),
) -> dict[str, Any]:
    db = get_db()
    user = await db["users"].find_one({"_id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.get("role") == "admin" and user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot modify your own admin status.")

    now = utc_now()
    is_suspended = payload.status == "suspended"
    await db["users"].update_one(
        {"_id": user_id},
        {
            "$set": {
                "verification_status": payload.status,
                "is_suspended": is_suspended,
                "updated_at": now,
            }
        },
    )

    role = user.get("role")
    profile_col = {"donor": "donor_profiles", "ngo": "ngo_profiles", "volunteer": "volunteer_profiles"}.get(role)
    if profile_col:
        await db[profile_col].update_one(
            {"user_id": user_id},
            {"$set": {"verification_status": payload.status, "updated_at": now}},
        )

    clean_notes = sanitize_text(payload.notes, 400)
    await create_notification(
        user_id=user_id,
        notif_type="verification_update",
        title_en=f"Account Status: {payload.status.title()}",
        title_ta=f"கணக்கு நிலை: {payload.status}",
        message_en=clean_notes or f"Your {role} account status was updated to '{payload.status}'.",
        message_ta=clean_notes or f"உங்கள் {role} கணக்கு நிலை '{payload.status}' என மாற்றப்பட்டது.",
        email_to=user.get("email"),
    )
    await log_audit(
        current_user["id"],
        "admin",
        f"user_verification_{payload.status}",
        "user",
        user_id,
        {"notes": clean_notes},
    )
    await realtime_hub.send_to_user(user_id, "account_updated", {"verification_status": payload.status, "is_suspended": is_suspended})
    await realtime_hub.send_to_roles(["admin"], "account_updated", {"user_id": user_id, "verification_status": payload.status})

    updated = await db["users"].find_one({"_id": user_id})
    return {"user": sanitize_doc(updated)}


@router.patch("/donations/{donation_id}/flag")
async def admin_flag_donation(
    donation_id: str,
    flag_unsafe: bool = True,
    reason: str = "Flagged by administrator during safety review",
    current_user: dict[str, Any] = Depends(require_roles("admin")),
) -> dict[str, Any]:
    db = get_db()
    d = await db["donations"].find_one({"_id": donation_id})
    if not d:
        raise HTTPException(status_code=404, detail="Donation not found.")
    now = utc_now()
    clean_reason = sanitize_text(reason, 300)
    updates = (
        {
            "status": "flagged_unsafe",
            "fssai_compliant": False,
            "risk_level": "high",
            "safety_flags": list(set(d.get("safety_flags", []) + [clean_reason])),
            "updated_at": now,
        }
        if flag_unsafe
        else {
            "status": "available",
            "fssai_compliant": True,
            "risk_level": "low",
            "safety_flags": [],
            "updated_at": now,
        }
    )
    await db["donations"].update_one({"_id": donation_id}, {"$set": updates})
    await log_audit(current_user["id"], "admin", "donation_safety_toggled", "donation", donation_id, {"flag_unsafe": flag_unsafe})
    await realtime_hub.send_to_roles(["ngo", "admin"], "donation_updated", {"donation_id": donation_id, "flag_unsafe": flag_unsafe})
    await realtime_hub.send_to_user(d["donor_id"], "donation_updated", {"donation_id": donation_id, "flag_unsafe": flag_unsafe})
    updated = await db["donations"].find_one({"_id": donation_id})
    return {"donation": sanitize_doc(updated)}


@router.post("/reports")
async def submit_report(
    payload: ReportCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    now = utc_now()
    doc = {
        "_id": new_id("rep"),
        "actor_id": current_user["id"],
        "actor_role": current_user["role"],
        "action": "abuse_report_created",
        "entity_type": payload.target_type,
        "entity_id": sanitize_text(payload.target_id, 80),
        "details": {"reason": sanitize_text(payload.reason, 500), "status": "open"},
        "created_at": now,
    }
    await db["audit_logs"].insert_one(doc)
    await realtime_hub.send_to_roles(["admin"], "report_created", {"report_id": doc["_id"]})
    return {"report": sanitize_doc(doc)}


@router.post("/reports/{report_id}/resolve")
async def resolve_report(
    report_id: str,
    payload: ReportResolveRequest,
    current_user: dict[str, Any] = Depends(require_roles("admin")),
) -> dict[str, Any]:
    db = get_db()
    rep = await db["audit_logs"].find_one({"_id": report_id})
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found.")

    await db["audit_logs"].update_one(
        {"_id": report_id},
        {
            "$set": {
                "details.status": payload.status,
                "details.resolution_notes": sanitize_text(payload.resolution_notes, 500),
                "details.resolved_by": current_user["id"],
            }
        },
    )
    if payload.suspend_target and rep.get("entity_type") in ("user", "ngo", "volunteer"):
        await db["users"].update_one(
            {"_id": rep["entity_id"]},
            {"$set": {"is_suspended": True, "verification_status": "suspended", "updated_at": utc_now()}},
        )
        await realtime_hub.send_to_user(rep["entity_id"], "account_updated", {"is_suspended": True})
    await log_audit(current_user["id"], "admin", "abuse_report_resolved", "report", report_id)
    return {"message": "Report updated."}


@router.get("/export/csv")
async def export_analytics_csv(
    current_user: dict[str, Any] = Depends(require_roles("admin")),
) -> StreamingResponse:
    db = get_db()
    donations = await db["donations"].find({}).sort("created_at", -1).to_list(length=500)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "donation_id",
        "donor_name",
        "food_name",
        "category",
        "food_type",
        "quantity",
        "remaining_quantity",
        "unit",
        "city",
        "area_zone",
        "status",
        "fssai_compliant",
        "assigned_ngo",
        "created_at",
    ])
    for d in donations:
        writer.writerow([
            d.get("_id"),
            d.get("donor_name"),
            d.get("food_name"),
            d.get("food_category"),
            d.get("food_type"),
            d.get("quantity"),
            d.get("remaining_quantity", d.get("quantity")),
            d.get("quantity_unit"),
            d.get("city"),
            d.get("area_zone"),
            d.get("status"),
            d.get("fssai_compliant"),
            d.get("assigned_ngo_name") or "",
            d.get("created_at"),
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=annam_ai_donations_report.csv"},
    )
