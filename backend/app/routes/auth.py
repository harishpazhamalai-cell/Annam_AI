from typing import Any

import jwt
from fastapi import APIRouter, Depends, HTTPException, status

from app.database.mongodb import get_db
from app.middleware.auth import get_current_user
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification
from app.utils.helpers import new_id, sanitize_doc, utc_now
from app.utils.security import (
    create_access_token,
    create_reset_token,
    decode_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


async def _load_role_profile(db: Any, user: dict[str, Any]) -> dict[str, Any] | None:
    uid = user.get("id") or user.get("_id")
    role = user.get("role")
    if role == "donor":
        return sanitize_doc(await db["donor_profiles"].find_one({"user_id": uid}))
    if role == "ngo":
        return sanitize_doc(await db["ngo_profiles"].find_one({"user_id": uid}))
    if role == "volunteer":
        return sanitize_doc(await db["volunteer_profiles"].find_one({"user_id": uid}))
    return None


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest) -> dict[str, Any]:
    db = get_db()
    email = payload.email.lower().strip()
    existing = await db["users"].find_one({"email": email})
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    now = utc_now()
    user_id = new_id("usr")
    # NGOs and Volunteers start as pending verification; Donors start pending or approved?
    # Let's require admin verification for NGOs (per spec: "Only approved NGOs should be allowed to claim donations")
    # and allow donors/volunteers to register with pending verification (or immediate basic donor access while flagged).
    # Keeping NGO verification_status="pending" ensures admin approval gate works authentically!
    verification_status = "pending" if payload.role in ("ngo", "volunteer") else "approved"

    user_doc = {
        "_id": user_id,
        "full_name": payload.full_name.strip(),
        "email": email,
        "password_hash": hash_password(payload.password),
        "phone": payload.phone.strip(),
        "role": payload.role,
        "verification_status": verification_status,
        "is_suspended": False,
        "city": payload.city.strip(),
        "preferred_language": payload.preferred_language,
        "created_at": now,
        "updated_at": now,
    }
    await db["users"].insert_one(user_doc)

    if payload.role == "donor":
        await db["donor_profiles"].insert_one(
            {
                "_id": new_id("dp"),
                "user_id": user_id,
                "organization_name": payload.organization_name or payload.full_name,
                "donor_type": payload.donor_type or "restaurant",
                "fssai_license": "",
                "city": payload.city,
                "area_zone": payload.city,
                "address": payload.address or f"{payload.city}",
                "latitude": payload.latitude,
                "longitude": payload.longitude,
                "verification_status": verification_status,
                "created_at": now,
                "updated_at": now,
            }
        )
    elif payload.role == "ngo":
        await db["ngo_profiles"].insert_one(
            {
                "_id": new_id("ngo"),
                "user_id": user_id,
                "organization_name": payload.organization_name or payload.full_name,
                "registration_number": payload.registration_number or "",
                "city": payload.city,
                "area_zone": payload.city,
                "address": payload.address or f"{payload.city}",
                "latitude": payload.latitude,
                "longitude": payload.longitude,
                "service_radius_km": 15.0,
                "beneficiary_count": payload.beneficiary_count or 50,
                "daily_demand_meals": float(payload.beneficiary_count or 50),
                "food_requirements": payload.food_requirements or ["cooked_meals", "fresh_produce"],
                "dietary_preferences": ["veg", "non_veg", "vegan"],
                "cold_storage_available": False,
                "transport_available": True,
                "operating_hours": "07:00 - 21:00",
                "verification_status": "pending",
                "verification_documents": [],
                "created_at": now,
                "updated_at": now,
            }
        )
    elif payload.role == "volunteer":
        await db["volunteer_profiles"].insert_one(
            {
                "_id": new_id("vp"),
                "user_id": user_id,
                "vehicle_type": payload.vehicle_type or "two_wheeler",
                "city": payload.city,
                "area_zone": payload.city,
                "latitude": payload.latitude,
                "longitude": payload.longitude,
                "is_available": True,
                "verification_status": "pending",
                "completed_deliveries": 0,
                "created_at": now,
                "updated_at": now,
            }
        )

    await log_audit(user_id, payload.role, "user_registered", "user", user_id, {"email": email})
    await create_notification(
        user_id=user_id,
        notif_type="account_registered",
        title_en="Welcome to Annam AI",
        title_ta="அன்னம் AI-க்கு நல்வரவு",
        message_en=(
            "Your account is active."
            if verification_status == "approved"
            else "Your account is pending administrator verification before claiming or delivering donations."
        ),
        message_ta=(
            "உங்கள் கணக்கு செயலில் உள்ளது."
            if verification_status == "approved"
            else "உங்கள் கணக்கு நிர்வாகி சரிபார்ப்புக்காகக் காத்திருக்கிறது."
        ),
        email_to=email,
    )

    token = create_access_token(user_id, payload.role)
    safe_user = sanitize_doc(user_doc) or {}
    profile = await _load_role_profile(db, safe_user)
    return {"access_token": token, "token_type": "bearer", "user": safe_user, "profile": profile}


@router.post("/login")
async def login(payload: LoginRequest) -> dict[str, Any]:
    db = get_db()
    email = payload.email.lower().strip()
    user = await db["users"].find_one({"email": email})
    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if user.get("is_suspended"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended by the administrator.",
        )

    token = create_access_token(str(user["_id"]), user["role"])
    safe_user = sanitize_doc(user) or {}
    profile = await _load_role_profile(db, safe_user)
    return {"access_token": token, "token_type": "bearer", "user": safe_user, "profile": profile}


@router.get("/me")
async def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    db = get_db()
    profile = await _load_role_profile(db, current_user)
    return {"user": current_user, "profile": profile}


@router.put("/profile")
async def update_profile(
    payload: ProfileUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    uid = current_user["id"]
    now = utc_now()
    user_updates: dict[str, Any] = {"updated_at": now}
    for field in ("full_name", "phone", "city", "preferred_language"):
        val = getattr(payload, field)
        if val is not None:
            user_updates[field] = val

    await db["users"].update_one({"_id": uid}, {"$set": user_updates})

    role = current_user["role"]
    profile_updates: dict[str, Any] = {"updated_at": now}
    if role == "donor":
        for field in ("organization_name", "donor_type", "fssai_license", "city", "address", "latitude", "longitude"):
            val = getattr(payload, field)
            if val is not None:
                profile_updates[field] = val
        await db["donor_profiles"].update_one({"user_id": uid}, {"$set": profile_updates})
    elif role == "ngo":
        for field in (
            "organization_name",
            "city",
            "address",
            "latitude",
            "longitude",
            "beneficiary_count",
            "food_requirements",
            "dietary_preferences",
            "cold_storage_available",
        ):
            val = getattr(payload, field)
            if val is not None:
                profile_updates[field] = val
        await db["ngo_profiles"].update_one({"user_id": uid}, {"$set": profile_updates})
    elif role == "volunteer":
        for field in ("city", "latitude", "longitude", "vehicle_type", "is_available"):
            val = getattr(payload, field)
            if val is not None:
                profile_updates[field] = val
        await db["volunteer_profiles"].update_one({"user_id": uid}, {"$set": profile_updates})

    updated_user = sanitize_doc(await db["users"].find_one({"_id": uid})) or {}
    profile = await _load_role_profile(db, updated_user)
    return {"user": updated_user, "profile": profile}


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest) -> dict[str, Any]:
    db = get_db()
    email = payload.email.lower().strip()
    user = await db["users"].find_one({"email": email})
    if not user:
        return {
            "message": "If an account with that email exists, a password reset token has been generated.",
            "dev_reset_token": None,
        }
    reset_token = create_reset_token(str(user["_id"]), email)
    await create_notification(
        user_id=str(user["_id"]),
        notif_type="password_reset",
        title_en="Password Reset Requested",
        title_ta="கடவுச்சொல் மீட்டமைப்பு கோரிக்கை",
        message_en="Use the reset token provided to set a new password within 30 minutes.",
        message_ta="30 நிமிடங்களுக்குள் புதிய கடவுச்சொல்லை அமைக்கவும்.",
        email_to=email,
    )
    return {
        "message": "Password reset instructions prepared. In development mode, use the reset token below.",
        "dev_reset_token": reset_token,
    }


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest) -> dict[str, Any]:
    try:
        decoded = decode_token(payload.token)
        if decoded.get("type") != "password_reset":
            raise HTTPException(status_code=400, detail="Invalid reset token.")
        uid = decoded.get("sub")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=400, detail="Reset token has expired.")
    except jwt.PyJWTError:
        raise HTTPException(status_code=400, detail="Invalid reset token.")

    db = get_db()
    await db["users"].update_one(
        {"_id": uid},
        {"$set": {"password_hash": hash_password(payload.new_password), "updated_at": utc_now()}},
    )
    await log_audit(str(uid), "user", "password_reset_completed", "user", str(uid))
    return {"message": "Password has been reset successfully. Please sign in with your new password."}
