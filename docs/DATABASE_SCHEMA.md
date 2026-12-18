# Annam AI — Supabase PostgreSQL Database Schema

Annam AI uses **Supabase (PostgreSQL 17)** as its primary production database (`supabase/schema.sql`) across **13 relational + JSONB tables** with foreign keys, indexes, and Row Level Security (RLS), alongside **Supabase Storage** (`annam-uploads` bucket) for food donation photos and NGO verification documents.

## Setup Step (One-Time in Supabase Dashboard)
1. Open your Supabase project (`https://supabase.com/dashboard`) -> **SQL Editor** -> **New Query**.
2. Paste the contents of [supabase/schema.sql](../supabase/schema.sql) and click **Run**.
3. Restart your backend (`uvicorn app.main:app`) — it automatically detects all 13 tables (`db_mode: "supabase_postgres"`), creates the `annam-uploads` Storage bucket if needed, and seeds initial accounts (`harish@annamai.org`, `donor@annamai.org`, `ngo@annamai.org`, etc.) if `users` is empty.

## Tables (13)
1. `users` — Core user accounts, roles (`donor`, `ngo`, `volunteer`, `admin`), verification & suspension status, bcrypt `password_hash`, language (`en` | `ta`).
2. `donor_profiles` — Restaurant/hotel/bakery profiles (`user_id` FK -> `users.id`), FSSAI license, GPS coordinates.
3. `ngo_profiles` — NGO registration, beneficiary count, daily meal demand, JSONB requirements/dietary arrays, cold storage, documents.
4. `volunteer_profiles` — Vehicle type, availability, GPS coordinates, completed deliveries counter.
5. `donations` — Food listings, `original_quantity` & `remaining_quantity`, FSSAI timestamps/temp, privacy-masked coordinates, `assigned_ngo_ids` JSONB array.
6. `donation_requests` — NGO claims (`pending`, `accepted`, `rejected`, `cancelled`).
7. `matches` — Pre-computed 0–100 AI NGO match scores & explanations.
8. `collection_tasks` — Volunteer pickup/dropoff routes and status progression (`pending` -> `assigned` -> `picked_up` -> `delivered` -> `completed`).
9. `notifications` — Bilingual (`title_en`/`title_ta`) real-time alerts pushed via WebSocket + stored in Supabase.
10. `food_safety_records` — FSSAI safety evaluations, allergens, temperature records, flags.
11. `impact_reports` — Monthly historical rescue & CO₂ impact series.
12. `audit_logs` — Immutable compliance & abuse report audit trail.
13. `ai_predictions` — Persisted CV classification & RandomForest demand prediction history.
