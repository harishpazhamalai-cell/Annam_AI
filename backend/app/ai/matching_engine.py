from typing import Any

from app.services.location_service import haversine_km
from app.utils.helpers import parse_dt, to_iso, utc_now

WEIGHTS = {
    "distance": 30.0,
    "quantity_fit": 20.0,
    "category_diet": 20.0,
    "urgency_deadline": 15.0,
    "storage_transport": 15.0,
}


def compute_match_score(
    donation: dict[str, Any],
    ngo_profile: dict[str, Any],
) -> dict[str, Any] | None:
    """
    Score a donation <-> NGO pair on a 0-100 scale.
    Returns None if safety compliance fails or the NGO is not approved.
    """
    if ngo_profile.get("verification_status") != "approved":
        return None
    if not donation.get("fssai_compliant", False):
        return None
    if donation.get("status") not in ("available", "requested"):
        return None

    now = utc_now()
    deadline = parse_dt(donation["collection_deadline"])
    hours_left = (deadline - now).total_seconds() / 3600.0
    if hours_left <= 0:
        return None

    # 1. Geographic distance (30 pts)
    d_lat = float(donation.get("latitude", 13.0827))
    d_lon = float(donation.get("longitude", 80.2707))
    n_lat = float(ngo_profile.get("latitude", 13.0827))
    n_lon = float(ngo_profile.get("longitude", 80.2707))
    distance_km = haversine_km(d_lat, d_lon, n_lat, n_lon)
    service_radius = float(ngo_profile.get("service_radius_km", 15.0))

    if distance_km <= 2.0:
        dist_score = WEIGHTS["distance"]
    elif distance_km <= service_radius:
        ratio = 1.0 - (distance_km - 2.0) / max(1.0, service_radius)
        dist_score = WEIGHTS["distance"] * max(0.35, ratio)
    elif distance_km <= service_radius * 2.0:
        dist_score = WEIGHTS["distance"] * 0.2
    else:
        dist_score = 0.0

    # 2. Quantity & beneficiary capacity fit (20 pts)
    qty = float(donation.get("quantity", 0))
    daily_demand = float(ngo_profile.get("daily_demand_meals") or ngo_profile.get("beneficiary_count", 60))
    if daily_demand <= 0:
        daily_demand = 60.0
    qty_ratio = min(qty, daily_demand) / max(qty, daily_demand, 1.0)
    if qty <= daily_demand * 1.15:
        qty_score = WEIGHTS["quantity_fit"] * (0.55 + 0.45 * qty_ratio)
    else:
        # Excess supply above NGO capacity still useful if split, slightly penalized
        qty_score = WEIGHTS["quantity_fit"] * 0.65

    # 3. Category & dietary requirements (20 pts)
    food_cat = donation.get("food_category", "cooked_meals")
    food_type = donation.get("food_type", "veg")
    ngo_reqs = ngo_profile.get("food_requirements", [])
    ngo_diets = ngo_profile.get("dietary_preferences", ["veg", "non_veg", "vegan"])

    cat_points = 11.0 if (not ngo_reqs or food_cat in ngo_reqs) else 3.0
    if food_type == "non_veg" and "non_veg" not in ngo_diets:
        diet_points = 0.0
        diet_compatible = False
    elif food_type in ngo_diets or food_type == "vegan":
        diet_points = 9.0
        diet_compatible = True
    else:
        diet_points = 5.0
        diet_compatible = True

    if not diet_compatible:
        # Respect strict dietary restriction (e.g., veg-only shelters)
        return None
    cat_diet_score = cat_points + diet_points

    # 4. Urgency & collection deadline compatibility (15 pts)
    if hours_left <= 3.0:
        urgency_score = WEIGHTS["urgency_deadline"] if distance_km <= service_radius else 6.0
    elif hours_left <= 8.0:
        urgency_score = WEIGHTS["urgency_deadline"] * 0.9
    else:
        urgency_score = WEIGHTS["urgency_deadline"] * 0.75

    # 5. Storage & transport suitability (15 pts)
    storage_req = donation.get("storage_requirement", "ambient")
    has_cold = bool(ngo_profile.get("cold_storage_available", False))
    has_transport = bool(ngo_profile.get("transport_available", True))
    if storage_req in ("refrigerated_4c", "frozen_minus18c"):
        storage_pts = 10.0 if has_cold else 2.5
    else:
        storage_pts = 10.0
    transport_pts = 5.0 if has_transport else 2.5
    storage_transport_score = storage_pts + transport_pts

    total = round(
        min(
            100.0,
            dist_score + qty_score + cat_diet_score + urgency_score + storage_transport_score,
        ),
        1,
    )

    reasons: list[str] = []
    if distance_km <= 5.0:
        reasons.append(f"Nearby location ({distance_km} km away)")
    else:
        reasons.append(f"{distance_km} km within {service_radius:.0f} km service radius")

    if not ngo_reqs or food_cat in ngo_reqs:
        reasons.append(f"Matches NGO requirement for {food_cat.replace('_', ' ')}")
    reasons.append(f"Dietary fit ({food_type.replace('_', '-')})")
    reasons.append(
        f"Serves ~{min(int(qty), int(daily_demand))} of {int(daily_demand)} daily beneficiaries"
    )
    if storage_req in ("refrigerated_4c", "frozen_minus18c"):
        reasons.append("Cold-chain equipped NGO" if has_cold else "Needs insulated transport (no NGO cold storage)")
    if hours_left <= 4.0:
        reasons.append(f"High urgency: {hours_left:.1f}h remaining before deadline")

    return {
        "donation_id": str(donation.get("_id", donation.get("id"))),
        "ngo_id": str(ngo_profile.get("user_id")),
        "ngo_profile_id": str(ngo_profile.get("_id", ngo_profile.get("id"))),
        "ngo_name": ngo_profile.get("organization_name", "Verified NGO"),
        "ngo_city": ngo_profile.get("city", ""),
        "beneficiary_count": int(ngo_profile.get("beneficiary_count", 50)),
        "requested_quantity": round(min(qty, daily_demand), 1),
        "match_score": total,
        "distance_km": distance_km,
        "hours_until_deadline": round(hours_left, 1),
        "collection_deadline": to_iso(deadline),
        "explanation": "; ".join(reasons),
        "score_breakdown": {
            "distance": round(dist_score, 1),
            "quantity_fit": round(qty_score, 1),
            "category_diet": round(cat_diet_score, 1),
            "urgency_deadline": round(urgency_score, 1),
            "storage_transport": round(storage_transport_score, 1),
        },
        "requires_confirmation": True,
    }
