from datetime import datetime, timedelta, timezone
import cv2
import numpy as np
from fastapi.testclient import TestClient
from app.config.settings import settings
from app.main import app

settings.APP_ENV = "test"


def test_full_realtime_platform_workflow():
    with TestClient(app) as client:
        # 1. Health & Public Impact
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["app"] == "Annam AI"
        assert "realtime" in h.json()

        imp = client.get("/api/public/impact")
        assert imp.status_code == 200
        assert imp.json()["stats"]["verified_ngos"] >= 2

        # 2. Auth guards (401 unauthenticated, 401 bad login)
        assert client.get("/api/donations").status_code == 401
        assert (
            client.post("/api/auth/login", json={"email": "donor@annamai.org", "password": "wrong"}).status_code == 401
        )

        # Registration & duplicate check
        reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Test Kitchen",
                "email": "test.kitchen@annamai.org",
                "password": "Password@123",
                "phone": "+91 98400 12345",
                "role": "donor",
                "city": "Chennai",
            },
        )
        assert reg.status_code == 201
        dup = client.post(
            "/api/auth/register",
            json={
                "full_name": "Test Kitchen",
                "email": "test.kitchen@annamai.org",
                "password": "Password@123",
                "phone": "+91 98400 12345",
                "role": "donor",
            },
        )
        assert dup.status_code == 409

        # Login Donor, NGOs, Admin
        r_login = client.post("/api/auth/login", json={"email": "donor@annamai.org", "password": "Password@123"})
        assert r_login.status_code == 200
        donor_token = r_login.json()["access_token"]
        donor_headers = {"Authorization": f"Bearer {donor_token}"}

        n_login = client.post("/api/auth/login", json={"email": "ngo@annamai.org", "password": "Password@123"})
        ngo1_token = n_login.json()["access_token"]
        ngo1_headers = {"Authorization": f"Bearer {ngo1_token}"}

        n2_login = client.post("/api/auth/login", json={"email": "seva@annamai.org", "password": "Password@123"})
        ngo2_headers = {"Authorization": f"Bearer {n2_login.json()['access_token']}"}

        a_login = client.post("/api/auth/login", json={"email": "harish@annamai.org", "password": "harish0404"})
        assert a_login.status_code == 200
        admin_headers = {"Authorization": f"Bearer {a_login.json()['access_token']}"}

        # RBAC check: NGO cannot access admin overview
        assert client.get("/api/admin/overview", headers=ngo1_headers).status_code == 403

        # 3. AI Image Classification + Invalid File Validation + Persisted History
        bad_cls = client.post(
            "/api/ai/classify-image",
            files={"file": ("not_an_image.png", b"not-valid-image-bytes", "image/png")},
            headers=donor_headers,
        )
        assert bad_cls.status_code == 400

        dummy_img = np.full((120, 120, 3), (40, 160, 220), dtype=np.uint8)
        ok, buf = cv2.imencode(".png", dummy_img)
        assert ok
        cls_res = client.post(
            "/api/ai/classify-image",
            files={"file": ("rice_meal.png", buf.tobytes(), "image/png")},
            data={"hint_text": "sambar rice"},
            headers=donor_headers,
        )
        assert cls_res.status_code == 200
        cls_json = cls_res.json()
        assert "suggested_category" in cls_json
        assert "food_safety_disclaimer" in cls_json
        assert "prediction_id" in cls_json

        # 4. FSSAI Safety Gate (unhygienic listing gets flagged_unsafe)
        now = datetime.now(timezone.utc)
        unsafe_res = client.post(
            "/api/donations",
            json={
                "food_name": "Unsafe Unconfirmed Item",
                "food_category": "cooked_meals",
                "food_type": "veg",
                "quantity": 20,
                "quantity_unit": "meals",
                "prepared_at": (now - timedelta(hours=10)).isoformat(),
                "collection_deadline": (now + timedelta(hours=2)).isoformat(),
                "storage_requirement": "ambient",
                "storage_temperature_c": 28.0,
                "hygiene_confirmed": False,
                "is_properly_labeled": False,
                "pickup_address": "Test Street",
                "city": "Chennai",
                "latitude": 13.05,
                "longitude": 80.25,
            },
            headers=donor_headers,
        )
        assert unsafe_res.status_code == 201
        assert unsafe_res.json()["donation"]["status"] == "flagged_unsafe"

        # 5. Create Safe Donation & Test Search/Filter + Real-Time WebSocket Events
        with client.websocket_connect(f"/api/ws?token={donor_token}") as ws_donor:
            conn_msg = ws_donor.receive_json()
            assert conn_msg["type"] == "connected"
            ws_donor.send_text("ping")
            assert ws_donor.receive_json()["type"] == "pong"

            c_res = client.post(
                "/api/donations",
                json={
                    "food_name": "Fresh Vegetable Pulao & Curd",
                    "food_category": "cooked_meals",
                    "food_type": "veg",
                    "quantity": 85,
                    "quantity_unit": "meals",
                    "prepared_at": (now - timedelta(minutes=30)).isoformat(),
                    "collection_deadline": (now + timedelta(hours=4)).isoformat(),
                    "storage_requirement": "hot_hold_60c",
                    "storage_temperature_c": 63.0,
                    "allergens": ["dairy"],
                    "is_properly_labeled": True,
                    "hygiene_confirmed": True,
                    "pickup_address": "12 Cathedral Road, Gopalapuram, Chennai",
                    "area_zone": "Gopalapuram",
                    "city": "Chennai",
                    "latitude": 13.052,
                    "longitude": 80.256,
                },
                headers=donor_headers,
            )
            assert c_res.status_code == 201
            donation_id = c_res.json()["donation"]["id"]
            assert c_res.json()["donation"]["remaining_quantity"] == 85
            assert len(c_res.json()["matches"]) >= 1

            # Verify donor WS received donation_updated
            ev = ws_donor.receive_json()
            assert ev["type"] == "donation_updated"

        # Search & Sanitization check
        search_res = client.get("/api/donations?search=Pulao&food_type=veg&only_compliant=true", headers=ngo1_headers)
        assert search_res.status_code == 200
        assert any(d["id"] == donation_id for d in search_res.json()["donations"])

        nosql_probe = client.get("/api/donations?search=$ne", headers=ngo1_headers)
        assert nosql_probe.status_code == 200

        # 6. Pending NGO blocked (403)
        p_login = client.post("/api/auth/login", json={"email": "pending.ngo@annamai.org", "password": "Password@123"})
        pending_headers = {"Authorization": f"Bearer {p_login.json()['access_token']}"}
        assert (
            client.post(f"/api/donations/{donation_id}/request", json={"requested_quantity": 20}, headers=pending_headers).status_code
            == 403
        )

        # 7. Two Approved NGOs request full quantity; Donor accepts NGO1 -> NGO2 auto-rejected & double-accept blocked (409)
        detail_before = client.get(f"/api/donations/{donation_id}", headers=ngo1_headers)
        assert detail_before.json()["donation"].get("address_masked") is True

        req1 = client.post(
            f"/api/donations/{donation_id}/request",
            json={"requested_quantity": 85, "notes": "NGO 1 full pickup"},
            headers=ngo1_headers,
        )
        assert req1.status_code == 201
        req1_id = req1.json()["request"]["id"]

        req2 = client.post(
            f"/api/donations/{donation_id}/request",
            json={"requested_quantity": 85, "notes": "NGO 2 competing pickup"},
            headers=ngo2_headers,
        )
        assert req2.status_code == 201
        req2_id = req2.json()["request"]["id"]

        dec1 = client.post(
            f"/api/donations/requests/{req1_id}/decide",
            json={"action": "accept", "notes": "Confirmed for NGO 1"},
            headers=donor_headers,
        )
        assert dec1.status_code == 200
        task_id = dec1.json()["task"]["id"]

        # Competing request 2 cannot be accepted anymore (409 Conflict)
        dec2 = client.post(
            f"/api/donations/requests/{req2_id}/decide",
            json={"action": "accept"},
            headers=donor_headers,
        )
        assert dec2.status_code == 409

        # Address unlocked for NGO 1 after acceptance
        detail_after = client.get(f"/api/donations/{donation_id}", headers=ngo1_headers)
        assert detail_after.json()["donation"].get("address_masked") is not True
        assert detail_after.json()["donation"]["remaining_quantity"] == 0

        # 8. Volunteer task status progression & Map route
        route_res = client.get(
            "/api/maps/route?origin_lat=13.052&origin_lon=80.256&dest_lat=13.0339&dest_lon=80.2676",
            headers=ngo1_headers,
        )
        assert route_res.status_code == 200
        assert route_res.json()["distance_km"] > 0

        for next_status in ("picked_up", "delivered", "completed"):
            st = client.patch(
                f"/api/volunteers/tasks/{task_id}/status",
                json={"status": next_status, "beneficiaries_served": 85},
                headers=admin_headers,
            )
            assert st.status_code == 200
            assert st.json()["task"]["status"] == next_status

        # 9. Admin Overview, Demand Forecast, AI History & CSV Export
        ov = client.get("/api/admin/overview", headers=admin_headers)
        assert ov.status_code == 200
        assert ov.json()["kpis"]["total_donations"] >= 5

        fc = client.get("/api/ai/demand-forecast", headers=admin_headers)
        assert fc.status_code == 200
        assert len(fc.json()["forecasts"]) > 0

        hist = client.get("/api/ai/history", headers=admin_headers)
        assert hist.status_code == 200
        assert len(hist.json()["history"]) >= 2

        csv_res = client.get("/api/admin/export/csv", headers=admin_headers)
        assert csv_res.status_code == 200
        assert "remaining_quantity" in csv_res.text


def test_supabase_adapter_query_translation():
    from app.database.supabase_adapter import _build_query_params, _to_pg_doc, _from_pg_doc

    pg = _to_pg_doc({"_id": "don_1", "food_name": "Rice", "assigned_ngo_ids": ["ngo_1"]})
    assert pg["id"] == "don_1" and "_id" not in pg
    back = _from_pg_doc(pg)
    assert back is not None and back["_id"] == "don_1"

    params = dict(_build_query_params({"_id": "don_1", "status": {"$in": ["available", "requested"]}, "assigned_ngo_ids": "ngo_1"}))
    assert params["id"] == "eq.don_1"
    assert params["status"] == "in.(available,requested)"
    assert params["assigned_ngo_ids"] == 'cs.["ngo_1"]'

