from datetime import timedelta
from typing import Any

from app.database.mongodb import get_db
from app.utils.helpers import new_id, parse_dt, utc_now

# FSSAI-inspired shelf-life windows (hours from preparation) by category & storage condition
MAX_SHELF_LIFE_HOURS: dict[str, dict[str, float]] = {
    "cooked_meals": {
        "hot_hold_60c": 6.0,
        "refrigerated_4c": 24.0,
        "frozen_minus18c": 72.0,
        "ambient": 4.0,
    },
    "bakery_pastries": {
        "ambient": 36.0,
        "refrigerated_4c": 72.0,
        "frozen_minus18c": 168.0,
        "hot_hold_60c": 12.0,
    },
    "fresh_produce": {
        "ambient": 48.0,
        "refrigerated_4c": 120.0,
        "frozen_minus18c": 240.0,
        "hot_hold_60c": 4.0,
    },
    "dairy_beverages": {
        "refrigerated_4c": 36.0,
        "frozen_minus18c": 168.0,
        "ambient": 3.0,
        "hot_hold_60c": 4.0,
    },
    "packaged_dry_goods": {
        "ambient": 720.0,
        "refrigerated_4c": 720.0,
        "frozen_minus18c": 720.0,
        "hot_hold_60c": 24.0,
    },
    "snacks_sweets": {
        "ambient": 48.0,
        "refrigerated_4c": 96.0,
        "frozen_minus18c": 240.0,
        "hot_hold_60c": 8.0,
    },
}


def evaluate_food_safety(
    food_category: str,
    storage_requirement: str,
    prepared_at_str: str,
    collection_deadline_str: str,
    storage_temperature_c: float | None,
    hygiene_confirmed: bool,
    is_properly_labeled: bool,
) -> dict[str, Any]:
    now = utc_now()
    prepared_at = parse_dt(prepared_at_str)
    deadline = parse_dt(collection_deadline_str)

    flags: list[str] = []
    if not hygiene_confirmed:
        flags.append("Donor human food-safety & hygiene confirmation missing")
    if not is_properly_labeled:
        flags.append("FSSAI food labeling & allergen declaration incomplete")
    if deadline <= now:
        flags.append("Collection deadline has already passed (expired)")
    if prepared_at > now + timedelta(minutes=15):
        flags.append("Preparation timestamp cannot be in the future")

    max_hours = MAX_SHELF_LIFE_HOURS.get(food_category, {}).get(storage_requirement, 6.0)
    age_hours = max(0.0, (now - prepared_at).total_seconds() / 3600.0)
    window_hours = (deadline - prepared_at).total_seconds() / 3600.0

    if age_hours > max_hours:
        flags.append(
            f"Food age ({age_hours:.1f}h) exceeds FSSAI recommended safe window ({max_hours:.0f}h) for {storage_requirement}"
        )
    if window_hours <= 0:
        flags.append("Collection deadline must be after preparation time")

    # Temperature danger-zone check (5C to 60C) for perishable cooked/dairy foods
    if storage_temperature_c is not None and food_category in ("cooked_meals", "dairy_beverages"):
        if storage_requirement == "hot_hold_60c" and storage_temperature_c < 58.0:
            flags.append(f"Hot-held food below 58°C ({storage_temperature_c}°C) — bacterial growth risk")
        elif storage_requirement == "refrigerated_4c" and storage_temperature_c > 8.0:
            flags.append(f"Refrigerated food above 8°C ({storage_temperature_c}°C) — cold-chain breach")
        elif storage_requirement == "frozen_minus18c" and storage_temperature_c > -10.0:
            flags.append(f"Frozen food above -10°C ({storage_temperature_c}°C)")

    is_compliant = len(flags) == 0
    risk_level = "low" if is_compliant else ("high" if any("expired" in f.lower() or "exceeds" in f.lower() for f in flags) else "medium")

    return {
        "fssai_compliant": is_compliant,
        "risk_level": risk_level,
        "safety_flags": flags,
        "max_safe_window_hours": max_hours,
        "age_hours": round(age_hours, 2),
        "human_verification_required": True,
        "human_verified": hygiene_confirmed,
        "evaluated_at": now,
    }


async def upsert_safety_record(
    donation_id: str,
    donor_id: str,
    safety_eval: dict[str, Any],
    allergens: list[str],
    storage_requirement: str,
    storage_temperature_c: float | None,
    notes: str = "",
) -> dict[str, Any]:
    db = get_db()
    now = utc_now()
    existing = await db["food_safety_records"].find_one({"donation_id": donation_id})
    doc = {
        "donation_id": donation_id,
        "donor_id": donor_id,
        "fssai_compliant": safety_eval["fssai_compliant"],
        "risk_level": safety_eval["risk_level"],
        "safety_flags": safety_eval["safety_flags"],
        "max_safe_window_hours": safety_eval["max_safe_window_hours"],
        "allergens": allergens,
        "storage_requirement": storage_requirement,
        "storage_temperature_c": storage_temperature_c,
        "human_verified": safety_eval["human_verified"],
        "notes": notes,
        "updated_at": now,
    }
    if existing:
        await db["food_safety_records"].update_one({"_id": existing["_id"]}, {"$set": doc})
        doc["_id"] = existing["_id"]
    else:
        doc["_id"] = new_id("saf")
        doc["created_at"] = now
        await db["food_safety_records"].insert_one(doc)
    return doc
