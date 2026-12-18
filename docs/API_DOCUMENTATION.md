# Annam AI — REST API Documentation

Base URL (local development): `http://localhost:8000/api`
Interactive Swagger UI: `http://localhost:8000/docs`

All authenticated routes expect `Authorization: Bearer <access_token>`.

## 1. Public & Health
- `GET /api/health` — Returns runtime telemetry (`db_mode`, `ai_cv_mode`, `ai_demand_mode`, `maps_mode`, `storage_mode`, `email_mode`).
- `GET /api/public/impact` — Returns live meals rescued, verified NGOs, active donors, CO₂ prevented, and monthly impact chart series.

## 2. Authentication & Profile (`/api/auth`)
- `POST /api/auth/register` — Register `donor`, `ngo`, or `volunteer` account.
- `POST /api/auth/login` — Authenticate and receive JWT `access_token`, `user`, and role `profile`.
- `GET /api/auth/me` — Get current user & role profile.
- `PUT /api/auth/profile` — Update user profile, coordinates, organization details, and language (`en` | `ta`).
- `POST /api/auth/forgot-password` — Generate 30-minute password reset token.
- `POST /api/auth/reset-password` — Reset password using reset token.

## 3. Donations & Requests (`/api/donations`)
- `POST /api/donations/upload-image` (`donor`, `admin`) — Upload food photo (JPEG/PNG/WEBP, max 5 MB) to Cloudinary or local `/uploads`.
- `POST /api/donations` (`donor`, `admin`) — Create donation, evaluate FSSAI safety rules, store safety record, compute AI NGO matches, and notify top matches.
- `GET /api/donations` — List donations (`?mine=true`, `?status=`, `?city=`, `?category=`, `?food_type=`). Masks exact street addresses & GPS unless user is authorized participant.
- `GET /api/donations/{donation_id}` — Detailed view with requests, matches, and safety record.
- `PUT /api/donations/{donation_id}` (`donor`, `admin`) — Update eligible donation and re-run FSSAI safety evaluation.
- `POST /api/donations/{donation_id}/cancel` (`donor`, `admin`) — Cancel pending donation.
- `POST /api/donations/{donation_id}/request` (`ngo`, approved only) — Request available FSSAI-compliant donation.
- `GET /api/donations/requests/incoming` (`donor`, `admin`) — List incoming NGO requests.
- `POST /api/donations/requests/{request_id}/decide` (`donor`, `admin`) — `accept` or `reject` NGO request; acceptance creates a volunteer `collection_task`.

## 4. NGOs (`/api/ngos`)
- `GET /api/ngos/dashboard` (`ngo`) — Returns NGO profile, AI-recommended donations, nearby donations, requests, and assigned donations.
- `PUT /api/ngos/requirements` (`ngo`) — Update beneficiary count, daily meal demand, food categories, cold storage, and transport.
- `POST /api/ngos/upload-document` (`ngo`) — Upload NGO registration/trust verification document (PDF/image).
- `POST /api/ngos/donations/{donation_id}/confirm-receipt` (`ngo`) — Confirm safe receipt and mark distribution `completed`.

## 5. Volunteers (`/api/volunteers`)
- `GET /api/volunteers/dashboard` (`volunteer`) — Returns volunteer profile, unassigned pickup tasks (addresses masked until claimed), and assigned tasks with calculated routes.
- `POST /api/volunteers/tasks/{task_id}/claim` (`volunteer`, approved only) — Claim pending pickup task.
- `PATCH /api/volunteers/tasks/{task_id}/status` (`volunteer`, `admin`) — Advance status (`assigned` → `picked_up` → `delivered` → `completed`) with pickup temperature and beneficiaries served.

## 6. AI & Machine Learning (`/api/ai`)
- `POST /api/ai/classify-image` — Analyzes uploaded food image via YOLO (if weights configured) or OpenCV + Scikit-learn CV classifier fallback. Always includes mandatory safety disclaimer.
- `GET /api/ai/match/{donation_id}` — Computes 0–100 weighted NGO recommendations with distance, capacity, dietary, urgency, and storage breakdown. Never auto-assigns.
- `GET /api/ai/demand-forecast` — Runs Scikit-learn `RandomForestRegressor` zone-level demand prediction against live donation supply to report shortages.

## 7. Maps, Notifications & Admin
- `GET /api/maps/overview` — Returns masked/authorized donation pins and verified NGO pins.
- `GET /api/maps/route?origin_lat=&origin_lon=&dest_lat=&dest_lon=` — Google Maps Directions API or OpenStreetMap/Haversine fallback route.
- `GET /api/notifications` | `PATCH /api/notifications/{id}/read` | `POST /api/notifications/read-all`
- `GET /api/admin/overview` (`admin`) — Platform KPIs, users, NGOs, donors, volunteers, donations, tasks, impact series, complaints, audit logs.
- `PATCH /api/admin/users/{user_id}/verification` (`admin`) — Approve, reject, or suspend users.
- `PATCH /api/admin/donations/{donation_id}/flag` (`admin`) — Toggle FSSAI safety flags.
- `POST /api/admin/reports` | `POST /api/admin/reports/{id}/resolve`
- `GET /api/admin/export/csv` (`admin`) — Download donations analytics CSV.
