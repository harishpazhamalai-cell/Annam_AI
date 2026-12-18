from datetime import timedelta
import logging

from app.ai.matching_engine import compute_match_score
from app.database.mongodb import get_db
from app.services.safety_service import evaluate_food_safety, upsert_safety_record
from app.utils.helpers import new_id, to_iso, utc_now
from app.utils.security import hash_password

logger = logging.getLogger("annam_ai.seed")


async def seed_initial_data() -> None:
    db = get_db()
    existing_count = await db["users"].count_documents({})
    if existing_count > 0:
        return

    now = utc_now()
    pwd_hash = hash_password("Password@123")

    # 1. Users
    donor1_id = "usr_donor_1"
    donor2_id = "usr_donor_2"
    ngo1_id = "usr_ngo_1"
    ngo2_id = "usr_ngo_2"
    ngo3_id = "usr_ngo_3"
    vol1_id = "usr_vol_1"
    vol2_id = "usr_vol_2"
    admin_id = "usr_admin_1"

    users = [
        {
            "_id": donor1_id,
            "full_name": "Arvind Krishnan",
            "email": "donor@annamai.org",
            "password_hash": pwd_hash,
            "phone": "+91 98401 11223",
            "role": "donor",
            "verification_status": "approved",
            "is_suspended": False,
            "city": "Chennai",
            "preferred_language": "en",
            "created_at": now - timedelta(days=30),
            "updated_at": now,
        },
        {
            "_id": donor2_id,
            "full_name": "Meenakshi Sundaram",
            "email": "bakery@annamai.org",
            "password_hash": pwd_hash,
            "phone": "+91 98402 33445",
            "role": "donor",
            "verification_status": "approved",
            "is_suspended": False,
            "city": "Chennai",
            "preferred_language": "ta",
            "created_at": now - timedelta(days=25),
            "updated_at": now,
        },
        {
            "_id": ngo1_id,
            "full_name": "Lakshmi Narayanan",
            "email": "ngo@annamai.org",
            "password_hash": pwd_hash,
            "phone": "+91 98403 55667",
            "role": "ngo",
            "verification_status": "approved",
            "is_suspended": False,
            "city": "Chennai",
            "preferred_language": "en",
            "created_at": now - timedelta(days=40),
            "updated_at": now,
        },
        {
            "_id": ngo2_id,
            "full_name": "Senthil Kumar",
            "email": "seva@annamai.org",
            "password_hash": pwd_hash,
            "phone": "+91 98404 77889",
            "role": "ngo",
            "verification_status": "approved",
            "is_suspended": False,
            "city": "Chennai",
            "preferred_language": "ta",
            "created_at": now - timedelta(days=35),
            "updated_at": now,
        },
        {
            "_id": ngo3_id,
            "full_name": "Divya Bharathi",
            "email": "pending.ngo@annamai.org",
            "password_hash": pwd_hash,
            "phone": "+91 98405 99001",
            "role": "ngo",
            "verification_status": "pending",
            "is_suspended": False,
            "city": "Chennai",
            "preferred_language": "en",
            "created_at": now - timedelta(days=2),
            "updated_at": now,
        },
        {
            "_id": vol1_id,
            "full_name": "Karthik Subramanian",
            "email": "volunteer@annamai.org",
            "password_hash": pwd_hash,
            "phone": "+91 98406 22110",
            "role": "volunteer",
            "verification_status": "approved",
            "is_suspended": False,
            "city": "Chennai",
            "preferred_language": "en",
            "created_at": now - timedelta(days=20),
            "updated_at": now,
        },
        {
            "_id": vol2_id,
            "full_name": "Priya Natarajan",
            "email": "volunteer2@annamai.org",
            "password_hash": pwd_hash,
            "phone": "+91 98407 44332",
            "role": "volunteer",
            "verification_status": "approved",
            "is_suspended": False,
            "city": "Chennai",
            "preferred_language": "ta",
            "created_at": now - timedelta(days=18),
            "updated_at": now,
        },
        {
            "_id": admin_id,
            "full_name": "Harish Pazhamalai",
            "email": "harish@annamai.org",
            "password_hash": hash_password("harish0404"),
            "phone": "+91 9342891834",
            "role": "admin",
            "verification_status": "approved",
            "is_suspended": False,
            "city": "Chennai",
            "preferred_language": "en",
            "created_at": now - timedelta(days=60),
            "updated_at": now,
        },
    ]
    await db["users"].insert_many(users)

    # 2. Profiles
    await db["donor_profiles"].insert_many(
        [
            {
                "_id": "dp_1",
                "user_id": donor1_id,
                "organization_name": "Grand Annam Heritage Hotel",
                "donor_type": "hotel",
                "fssai_license": "12423008001924",
                "city": "Chennai",
                "area_zone": "T. Nagar",
                "address": "42 GN Chetty Road, T. Nagar, Chennai 600017",
                "latitude": 13.0418,
                "longitude": 80.2341,
                "verification_status": "approved",
                "created_at": now,
                "updated_at": now,
            },
            {
                "_id": "dp_2",
                "user_id": donor2_id,
                "organization_name": "Sunrise Artisanal Bakery & Cafe",
                "donor_type": "bakery",
                "fssai_license": "12423008004511",
                "city": "Chennai",
                "area_zone": "Adyar",
                "address": "18 Sardar Patel Road, Adyar, Chennai 600020",
                "latitude": 13.0067,
                "longitude": 80.2565,
                "verification_status": "approved",
                "created_at": now,
                "updated_at": now,
            },
        ]
    )

    ngos = [
        {
            "_id": "ngo_1",
            "user_id": ngo1_id,
            "organization_name": "Karuna Community Kitchen & Shelter",
            "registration_number": "TN/NGO/2019/04821",
            "city": "Chennai",
            "area_zone": "Mylapore",
            "address": "15 Luz Church Road, Mylapore, Chennai 600004",
            "latitude": 13.0339,
            "longitude": 80.2676,
            "service_radius_km": 18.0,
            "beneficiary_count": 220,
            "daily_demand_meals": 250.0,
            "food_requirements": ["cooked_meals", "bakery_pastries", "fresh_produce", "dairy_beverages"],
            "dietary_preferences": ["veg", "non_veg", "vegan"],
            "cold_storage_available": True,
            "transport_available": True,
            "operating_hours": "06:00 - 22:30",
            "verification_status": "approved",
            "verification_documents": ["/uploads/sample_ngo_certificate.pdf"],
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": "ngo_2",
            "user_id": ngo2_id,
            "organization_name": "Nambikkai Children's Home",
            "registration_number": "TN/SOC/2021/01944",
            "city": "Chennai",
            "area_zone": "Anna Nagar",
            "address": "74 2nd Avenue, Anna Nagar, Chennai 600040",
            "latitude": 13.0850,
            "longitude": 80.2101,
            "service_radius_km": 15.0,
            "beneficiary_count": 160,
            "daily_demand_meals": 180.0,
            "food_requirements": ["cooked_meals", "bakery_pastries", "snacks_sweets", "packaged_dry_goods"],
            "dietary_preferences": ["veg", "vegan"],
            "cold_storage_available": False,
            "transport_available": True,
            "operating_hours": "07:00 - 21:00",
            "verification_status": "approved",
            "verification_documents": ["/uploads/sample_trust_deed.pdf"],
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": "ngo_3",
            "user_id": ngo3_id,
            "organization_name": "Udhavi Youth & Elder Care Trust",
            "registration_number": "TN/TR/2025/09912",
            "city": "Chennai",
            "area_zone": "Tambaram",
            "address": "9 GST Road, Tambaram West, Chennai 600045",
            "latitude": 12.9249,
            "longitude": 80.1000,
            "service_radius_km": 20.0,
            "beneficiary_count": 110,
            "daily_demand_meals": 120.0,
            "food_requirements": ["cooked_meals", "fresh_produce"],
            "dietary_preferences": ["veg"],
            "cold_storage_available": False,
            "transport_available": False,
            "operating_hours": "08:00 - 20:00",
            "verification_status": "pending",
            "verification_documents": [],
            "created_at": now,
            "updated_at": now,
        },
    ]
    await db["ngo_profiles"].insert_many(ngos)

    await db["volunteer_profiles"].insert_many(
        [
            {
                "_id": "vp_1",
                "user_id": vol1_id,
                "vehicle_type": "two_wheeler",
                "city": "Chennai",
                "area_zone": "T. Nagar",
                "latitude": 13.0450,
                "longitude": 80.2420,
                "is_available": True,
                "verification_status": "approved",
                "completed_deliveries": 19,
                "created_at": now,
                "updated_at": now,
            },
            {
                "_id": "vp_2",
                "user_id": vol2_id,
                "vehicle_type": "refrigerated_van",
                "city": "Chennai",
                "area_zone": "Adyar",
                "latitude": 13.0120,
                "longitude": 80.2580,
                "is_available": True,
                "verification_status": "approved",
                "completed_deliveries": 34,
                "created_at": now,
                "updated_at": now,
            },
        ]
    )

    # 3. Donations
    don1_id = "don_101"
    don2_id = "don_102"
    don3_id = "don_103"
    don4_id = "don_104"
    don5_id = "don_105"

    donations = [
        {
            "_id": don1_id,
            "donor_id": donor1_id,
            "donor_name": "Grand Annam Heritage Hotel",
            "food_name": "South Indian Sambar Rice & Vegetable Poriyal Trays",
            "food_category": "cooked_meals",
            "food_type": "veg",
            "quantity": 120.0,
            "quantity_unit": "meals",
            "prepared_at": to_iso(now - timedelta(hours=1)),
            "collection_deadline": to_iso(now + timedelta(hours=4)),
            "storage_requirement": "hot_hold_60c",
            "storage_temperature_c": 64.0,
            "allergens": ["mustard", "sesame"],
            "is_properly_labeled": True,
            "hygiene_confirmed": True,
            "safety_notes": "Packed in sanitized stainless steel gastronorm containers.",
            "pickup_address": "42 GN Chetty Road, T. Nagar, Chennai 600017",
            "area_zone": "T. Nagar",
            "city": "Chennai",
            "latitude": 13.0418,
            "longitude": 80.2341,
            "additional_instructions": "Use Hotel Service Gate B near loading bay.",
            "image_url": "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=800&q=80",
            "status": "available",
            "assigned_ngo_id": None,
            "assigned_volunteer_id": None,
            "fssai_compliant": True,
            "risk_level": "low",
            "safety_flags": [],
            "created_at": now - timedelta(minutes=45),
            "updated_at": now - timedelta(minutes=45),
        },
        {
            "_id": don2_id,
            "donor_id": donor2_id,
            "donor_name": "Sunrise Artisanal Bakery & Cafe",
            "food_name": "Whole-Wheat Bread Loaves & Vegetable Puffs",
            "food_category": "bakery_pastries",
            "food_type": "veg",
            "quantity": 45.0,
            "quantity_unit": "kg",
            "prepared_at": to_iso(now - timedelta(hours=4)),
            "collection_deadline": to_iso(now + timedelta(hours=14)),
            "storage_requirement": "ambient",
            "storage_temperature_c": 24.0,
            "allergens": ["gluten", "dairy"],
            "is_properly_labeled": True,
            "hygiene_confirmed": True,
            "safety_notes": "Individually sealed food-grade paper bags with bake time label.",
            "pickup_address": "18 Sardar Patel Road, Adyar, Chennai 600020",
            "area_zone": "Adyar",
            "city": "Chennai",
            "latitude": 13.0067,
            "longitude": 80.2565,
            "additional_instructions": "Ask for Bakery Shift Lead at main counter.",
            "image_url": "https://images.unsplash.com/photo-1509440159596-0249088772ff?auto=format&fit=crop&w=800&q=80",
            "status": "requested",
            "assigned_ngo_id": None,
            "assigned_volunteer_id": None,
            "fssai_compliant": True,
            "risk_level": "low",
            "safety_flags": [],
            "created_at": now - timedelta(hours=2),
            "updated_at": now - timedelta(minutes=20),
        },
        {
            "_id": don3_id,
            "donor_id": donor1_id,
            "donor_name": "Grand Annam Heritage Hotel",
            "food_name": "Fresh Cut Fruits & Cold-Pressed Mango Yogurt Cups",
            "food_category": "dairy_beverages",
            "food_type": "veg",
            "quantity": 65.0,
            "quantity_unit": "packets",
            "prepared_at": to_iso(now - timedelta(hours=2)),
            "collection_deadline": to_iso(now + timedelta(hours=8)),
            "storage_requirement": "refrigerated_4c",
            "storage_temperature_c": 4.0,
            "allergens": ["dairy"],
            "is_properly_labeled": True,
            "hygiene_confirmed": True,
            "safety_notes": "Stored continuously in walk-in chiller at 4°C.",
            "pickup_address": "42 GN Chetty Road, T. Nagar, Chennai 600017",
            "area_zone": "T. Nagar",
            "city": "Chennai",
            "latitude": 13.0418,
            "longitude": 80.2341,
            "additional_instructions": "Requires insulated ice-box or cold-chain carrier.",
            "image_url": "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=800&q=80",
            "status": "accepted",
            "assigned_ngo_id": ngo1_id,
            "assigned_ngo_name": "Karuna Community Kitchen & Shelter",
            "assigned_volunteer_id": vol2_id,
            "fssai_compliant": True,
            "risk_level": "low",
            "safety_flags": [],
            "created_at": now - timedelta(hours=3),
            "updated_at": now - timedelta(minutes=30),
        },
        {
            "_id": don4_id,
            "donor_id": donor1_id,
            "donor_name": "Grand Annam Heritage Hotel",
            "food_name": "Wedding Feast Vegetable Biryani & Raita",
            "food_category": "cooked_meals",
            "food_type": "veg",
            "quantity": 200.0,
            "quantity_unit": "meals",
            "prepared_at": to_iso(now - timedelta(days=2, hours=5)),
            "collection_deadline": to_iso(now - timedelta(days=2)),
            "storage_requirement": "hot_hold_60c",
            "storage_temperature_c": 62.0,
            "allergens": ["dairy", "cashew"],
            "is_properly_labeled": True,
            "hygiene_confirmed": True,
            "safety_notes": "Completed successful distribution to 200 shelter residents.",
            "pickup_address": "42 GN Chetty Road, T. Nagar, Chennai 600017",
            "area_zone": "T. Nagar",
            "city": "Chennai",
            "latitude": 13.0418,
            "longitude": 80.2341,
            "additional_instructions": "Banquet hall rear entrance.",
            "image_url": "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=800&q=80",
            "status": "completed",
            "assigned_ngo_id": ngo1_id,
            "assigned_ngo_name": "Karuna Community Kitchen & Shelter",
            "assigned_volunteer_id": vol1_id,
            "fssai_compliant": True,
            "risk_level": "low",
            "safety_flags": [],
            "created_at": now - timedelta(days=2, hours=6),
            "updated_at": now - timedelta(days=2),
        },
        {
            "_id": don5_id,
            "donor_id": donor2_id,
            "donor_name": "Sunrise Artisanal Bakery & Cafe",
            "food_name": "Yesterday's Unrefrigerated Cream Pastries (Auto-Flagged)",
            "food_category": "dairy_beverages",
            "food_type": "veg",
            "quantity": 18.0,
            "quantity_unit": "boxes",
            "prepared_at": to_iso(now - timedelta(hours=18)),
            "collection_deadline": to_iso(now + timedelta(hours=2)),
            "storage_requirement": "ambient",
            "storage_temperature_c": 26.0,
            "allergens": ["dairy", "eggs", "gluten"],
            "is_properly_labeled": True,
            "hygiene_confirmed": True,
            "safety_notes": "Left at room temperature overnight.",
            "pickup_address": "18 Sardar Patel Road, Adyar, Chennai 600020",
            "area_zone": "Adyar",
            "city": "Chennai",
            "latitude": 13.0067,
            "longitude": 80.2565,
            "additional_instructions": "Safety flagged sample listing.",
            "image_url": "https://images.unsplash.com/photo-1551024601-bec78aea704b?auto=format&fit=crop&w=800&q=80",
            "status": "flagged_unsafe",
            "assigned_ngo_id": None,
            "assigned_volunteer_id": None,
            "fssai_compliant": False,
            "risk_level": "high",
            "safety_flags": [
                "Food age (18.0h) exceeds FSSAI recommended safe window (3h) for ambient"
            ],
            "created_at": now - timedelta(hours=1),
            "updated_at": now - timedelta(hours=1),
        },
    ]

    for d in donations:
        if d["_id"] in (don1_id, don2_id, don3_id):
            ev = evaluate_food_safety(
                d["food_category"],
                d["storage_requirement"],
                d["prepared_at"],
                d["collection_deadline"],
                d["storage_temperature_c"],
                d["hygiene_confirmed"],
                d["is_properly_labeled"],
            )
            d["fssai_compliant"] = ev["fssai_compliant"]
            d["risk_level"] = ev["risk_level"]
            d["safety_flags"] = ev["safety_flags"]

    await db["donations"].insert_many(donations)

    for d in donations:
        await upsert_safety_record(
            d["_id"],
            d["donor_id"],
            {
                "fssai_compliant": d["fssai_compliant"],
                "risk_level": d["risk_level"],
                "safety_flags": d["safety_flags"],
                "max_safe_window_hours": 6.0,
                "human_verified": d["hygiene_confirmed"],
            },
            d["allergens"],
            d["storage_requirement"],
            d["storage_temperature_c"],
            d["safety_notes"],
        )

    # 4. Pre-compute AI Matches
    match_docs = []
    for d in donations[:2]:
        for ngo in ngos:
            score_res = compute_match_score(d, ngo)
            if score_res:
                score_res["_id"] = new_id("mat")
                score_res["created_at"] = now
                match_docs.append(score_res)
    if match_docs:
        await db["matches"].insert_many(match_docs)

    # 5. Donation Request for don2
    await db["donation_requests"].insert_one(
        {
            "_id": "req_101",
            "donation_id": don2_id,
            "donor_id": donor2_id,
            "ngo_id": ngo2_id,
            "ngo_name": "Nambikkai Children's Home",
            "requested_quantity": 45.0,
            "notes": "Perfect for evening snacks for 160 children.",
            "self_pickup": False,
            "status": "pending",
            "created_at": now - timedelta(minutes=25),
            "updated_at": now - timedelta(minutes=25),
        }
    )

    # 6. Collection Tasks
    await db["collection_tasks"].insert_many(
        [
            {
                "_id": "tsk_101",
                "donation_id": don3_id,
                "donor_id": donor1_id,
                "donor_name": "Grand Annam Heritage Hotel",
                "ngo_id": ngo1_id,
                "ngo_name": "Karuna Community Kitchen & Shelter",
                "volunteer_id": vol2_id,
                "volunteer_name": "Priya Natarajan",
                "pickup_address": "42 GN Chetty Road, T. Nagar, Chennai 600017",
                "pickup_lat": 13.0418,
                "pickup_lon": 80.2341,
                "destination_address": "15 Luz Church Road, Mylapore, Chennai 600004",
                "dest_lat": 13.0339,
                "dest_lon": 80.2676,
                "food_name": "Fresh Cut Fruits & Cold-Pressed Mango Yogurt Cups",
                "quantity": 65.0,
                "quantity_unit": "packets",
                "status": "assigned",
                "temperature_at_pickup_c": 4.0,
                "beneficiaries_served": None,
                "notes": "Cold-chain van assigned for insulated transit.",
                "created_at": now - timedelta(minutes=30),
                "updated_at": now - timedelta(minutes=30),
            },
            {
                "_id": "tsk_102",
                "donation_id": don4_id,
                "donor_id": donor1_id,
                "donor_name": "Grand Annam Heritage Hotel",
                "ngo_id": ngo1_id,
                "ngo_name": "Karuna Community Kitchen & Shelter",
                "volunteer_id": vol1_id,
                "volunteer_name": "Karthik Subramanian",
                "pickup_address": "42 GN Chetty Road, T. Nagar, Chennai 600017",
                "pickup_lat": 13.0418,
                "pickup_lon": 80.2341,
                "destination_address": "15 Luz Church Road, Mylapore, Chennai 600004",
                "dest_lat": 13.0339,
                "dest_lon": 80.2676,
                "food_name": "Wedding Feast Vegetable Biryani & Raita",
                "quantity": 200.0,
                "quantity_unit": "meals",
                "status": "completed",
                "temperature_at_pickup_c": 61.5,
                "beneficiaries_served": 200,
                "notes": "Delivered warm within 25 minutes.",
                "created_at": now - timedelta(days=2, hours=4),
                "updated_at": now - timedelta(days=2),
            },
        ]
    )

    # 7. Notifications
    await db["notifications"].insert_many(
        [
            {
                "_id": "ntf_101",
                "user_id": ngo1_id,
                "type": "new_donation_nearby",
                "title_en": "New High-Match Donation Nearby (120 Meals)",
                "title_ta": "அருகில் புதிய உணவு தானம் கிடைக்கிறது (120 உணவுகள்)",
                "message_en": "Grand Annam Heritage Hotel listed 120 South Indian Sambar Rice meals within 4 km.",
                "message_ta": "கிராண்ட் அன்னம் ஹோட்டல் 4 கி.மீ தொலைவில் 120 சாம்பார் சாதம் உணவுகளைப் பதிவு செய்துள்ளது.",
                "related_id": don1_id,
                "is_read": False,
                "created_at": now - timedelta(minutes=40),
                "updated_at": now - timedelta(minutes=40),
            },
            {
                "_id": "ntf_102",
                "user_id": donor2_id,
                "type": "ngo_request",
                "title_en": "New NGO Request Received",
                "title_ta": "புதிய தன்னார்வ தொண்டு நிறுவன கோரிக்கை",
                "message_en": "Nambikkai Children's Home requested 45 kg of Whole-Wheat Bread & Puffs.",
                "message_ta": "நம்பிக்கை குழந்தைகள் இல்லம் 45 கிலோ ரொட்டி மற்றும் பஃப்ஸ் கேட்டுள்ளது.",
                "related_id": don2_id,
                "is_read": False,
                "created_at": now - timedelta(minutes=25),
                "updated_at": now - timedelta(minutes=25),
            },
            {
                "_id": "ntf_103",
                "user_id": vol2_id,
                "type": "volunteer_assignment",
                "title_en": "New Cold-Chain Pickup Assigned",
                "title_ta": "புதிய குளிர்பதன உணவு சேகரிப்பு பணி ஒதுக்கப்பட்டது",
                "message_en": "Pick up 65 yogurt & fruit cups from T. Nagar and deliver to Mylapore.",
                "message_ta": "தி.நகரிலிருந்து 65 தயிர் மற்றும் பழக் கோப்பைகளை மயிலாப்பூருக்கு கொண்டு செல்லவும்.",
                "related_id": "tsk_101",
                "is_read": False,
                "created_at": now - timedelta(minutes=28),
                "updated_at": now - timedelta(minutes=28),
            },
        ]
    )

    # 8. Historical Impact Reports (for Landing Page & Admin Analytics)
    await db["impact_reports"].insert_many(
        [
            {"_id": "imp_1", "period": "Jul", "meals_rescued": 1820, "kg_saved": 690, "co2_prevented_kg": 1725, "donations_count": 28},
            {"_id": "imp_2", "period": "Aug", "meals_rescued": 2340, "kg_saved": 890, "co2_prevented_kg": 2225, "donations_count": 36},
            {"_id": "imp_3", "period": "Sep", "meals_rescued": 2890, "kg_saved": 1105, "co2_prevented_kg": 2762, "donations_count": 44},
            {"_id": "imp_4", "period": "Oct", "meals_rescued": 3620, "kg_saved": 1390, "co2_prevented_kg": 3475, "donations_count": 53},
            {"_id": "imp_5", "period": "Nov", "meals_rescued": 4210, "kg_saved": 1620, "co2_prevented_kg": 4050, "donations_count": 61},
            {"_id": "imp_6", "period": "Dec", "meals_rescued": 4890, "kg_saved": 1885, "co2_prevented_kg": 4712, "donations_count": 72},
        ]
    )

    # 9. Initial Audit Log
    await db["audit_logs"].insert_one(
        {
            "_id": "aud_init",
            "actor_id": admin_id,
            "actor_role": "admin",
            "action": "platform_initialized",
            "entity_type": "system",
            "entity_id": "annam_ai",
            "details": {"seeded_users": len(users), "seeded_donations": len(donations)},
            "created_at": now,
        }
    )
    logger.info("Seeded Annam AI initial development dataset.")
