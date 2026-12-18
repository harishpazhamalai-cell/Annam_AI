-- ============================================================================
-- Annam AI — Complete Supabase PostgreSQL Schema (13 Tables + Indexes + RLS)
-- Run this script once in your Supabase Dashboard -> SQL Editor -> New Query
-- ============================================================================

-- 1. Users
CREATE TABLE IF NOT EXISTS public.users (
    id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    phone TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('donor', 'ngo', 'volunteer', 'admin')),
    verification_status TEXT NOT NULL DEFAULT 'pending' CHECK (verification_status IN ('pending', 'approved', 'rejected', 'suspended')),
    is_suspended BOOLEAN NOT NULL DEFAULT FALSE,
    city TEXT NOT NULL DEFAULT 'Chennai',
    preferred_language TEXT NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en', 'ta')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_email ON public.users (email);
CREATE INDEX IF NOT EXISTS idx_users_role_status ON public.users (role, verification_status);

-- 2. Donor Profiles
CREATE TABLE IF NOT EXISTS public.donor_profiles (
    id TEXT PRIMARY KEY,
    user_id TEXT UNIQUE NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    organization_name TEXT NOT NULL,
    donor_type TEXT NOT NULL DEFAULT 'restaurant',
    fssai_license TEXT DEFAULT '',
    city TEXT NOT NULL DEFAULT 'Chennai',
    area_zone TEXT DEFAULT '',
    address TEXT DEFAULT '',
    latitude DOUBLE PRECISION NOT NULL DEFAULT 13.0827,
    longitude DOUBLE PRECISION NOT NULL DEFAULT 80.2707,
    verification_status TEXT NOT NULL DEFAULT 'approved',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. NGO Profiles
CREATE TABLE IF NOT EXISTS public.ngo_profiles (
    id TEXT PRIMARY KEY,
    user_id TEXT UNIQUE NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    organization_name TEXT NOT NULL,
    registration_number TEXT DEFAULT '',
    city TEXT NOT NULL DEFAULT 'Chennai',
    area_zone TEXT DEFAULT '',
    address TEXT DEFAULT '',
    latitude DOUBLE PRECISION NOT NULL DEFAULT 13.0827,
    longitude DOUBLE PRECISION NOT NULL DEFAULT 80.2707,
    service_radius_km DOUBLE PRECISION NOT NULL DEFAULT 15.0,
    beneficiary_count INTEGER NOT NULL DEFAULT 50,
    daily_demand_meals DOUBLE PRECISION NOT NULL DEFAULT 50.0,
    food_requirements JSONB NOT NULL DEFAULT '[]'::jsonb,
    dietary_preferences JSONB NOT NULL DEFAULT '["veg","non_veg","vegan"]'::jsonb,
    cold_storage_available BOOLEAN NOT NULL DEFAULT FALSE,
    transport_available BOOLEAN NOT NULL DEFAULT TRUE,
    operating_hours TEXT DEFAULT '07:00 - 21:00',
    verification_status TEXT NOT NULL DEFAULT 'pending',
    verification_documents JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ngo_profiles_status ON public.ngo_profiles (verification_status);

-- 4. Volunteer Profiles
CREATE TABLE IF NOT EXISTS public.volunteer_profiles (
    id TEXT PRIMARY KEY,
    user_id TEXT UNIQUE NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    vehicle_type TEXT NOT NULL DEFAULT 'two_wheeler',
    city TEXT NOT NULL DEFAULT 'Chennai',
    area_zone TEXT DEFAULT '',
    latitude DOUBLE PRECISION NOT NULL DEFAULT 13.0827,
    longitude DOUBLE PRECISION NOT NULL DEFAULT 80.2707,
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    verification_status TEXT NOT NULL DEFAULT 'pending',
    completed_deliveries INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Donations
CREATE TABLE IF NOT EXISTS public.donations (
    id TEXT PRIMARY KEY,
    donor_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    donor_name TEXT NOT NULL,
    food_name TEXT NOT NULL,
    food_category TEXT NOT NULL,
    food_type TEXT NOT NULL DEFAULT 'veg',
    quantity DOUBLE PRECISION NOT NULL,
    original_quantity DOUBLE PRECISION,
    remaining_quantity DOUBLE PRECISION,
    reserved_quantity DOUBLE PRECISION NOT NULL DEFAULT 0,
    quantity_unit TEXT NOT NULL DEFAULT 'meals',
    prepared_at TIMESTAMPTZ NOT NULL,
    collection_deadline TIMESTAMPTZ NOT NULL,
    storage_requirement TEXT NOT NULL,
    storage_temperature_c DOUBLE PRECISION,
    allergens JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_properly_labeled BOOLEAN NOT NULL DEFAULT TRUE,
    hygiene_confirmed BOOLEAN NOT NULL DEFAULT TRUE,
    safety_notes TEXT DEFAULT '',
    pickup_address TEXT NOT NULL,
    area_zone TEXT DEFAULT '',
    city TEXT NOT NULL DEFAULT 'Chennai',
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    additional_instructions TEXT DEFAULT '',
    image_url TEXT,
    ai_classification JSONB,
    status TEXT NOT NULL DEFAULT 'available',
    assigned_ngo_id TEXT,
    assigned_ngo_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    assigned_ngo_name TEXT,
    assigned_volunteer_id TEXT,
    fssai_compliant BOOLEAN NOT NULL DEFAULT TRUE,
    risk_level TEXT NOT NULL DEFAULT 'low',
    safety_flags JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_donations_donor_created ON public.donations (donor_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_donations_status_deadline ON public.donations (status, collection_deadline);
CREATE INDEX IF NOT EXISTS idx_donations_city_cat ON public.donations (city, food_category);
CREATE INDEX IF NOT EXISTS idx_donations_assigned_ngo ON public.donations (assigned_ngo_id);

-- 6. Donation Requests
CREATE TABLE IF NOT EXISTS public.donation_requests (
    id TEXT PRIMARY KEY,
    donation_id TEXT NOT NULL REFERENCES public.donations(id) ON DELETE CASCADE,
    donor_id TEXT NOT NULL,
    ngo_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    ngo_name TEXT NOT NULL,
    requested_quantity DOUBLE PRECISION NOT NULL,
    notes TEXT DEFAULT '',
    self_pickup BOOLEAN NOT NULL DEFAULT FALSE,
    status TEXT NOT NULL DEFAULT 'pending',
    decision_notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_requests_donation_ngo ON public.donation_requests (donation_id, ngo_id);
CREATE INDEX IF NOT EXISTS idx_requests_ngo ON public.donation_requests (ngo_id);

-- 7. Matches
CREATE TABLE IF NOT EXISTS public.matches (
    id TEXT PRIMARY KEY,
    donation_id TEXT NOT NULL REFERENCES public.donations(id) ON DELETE CASCADE,
    ngo_id TEXT NOT NULL,
    ngo_profile_id TEXT,
    ngo_name TEXT NOT NULL,
    ngo_city TEXT DEFAULT '',
    beneficiary_count INTEGER DEFAULT 50,
    requested_quantity DOUBLE PRECISION NOT NULL,
    match_score DOUBLE PRECISION NOT NULL,
    distance_km DOUBLE PRECISION NOT NULL,
    hours_until_deadline DOUBLE PRECISION NOT NULL,
    collection_deadline TIMESTAMPTZ,
    explanation TEXT DEFAULT '',
    score_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    requires_confirmation BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_matches_donation_score ON public.matches (donation_id, match_score DESC);

-- 8. Collection Tasks
CREATE TABLE IF NOT EXISTS public.collection_tasks (
    id TEXT PRIMARY KEY,
    donation_id TEXT NOT NULL REFERENCES public.donations(id) ON DELETE CASCADE,
    donor_id TEXT NOT NULL,
    donor_name TEXT NOT NULL,
    ngo_id TEXT NOT NULL,
    ngo_name TEXT NOT NULL,
    volunteer_id TEXT,
    volunteer_name TEXT,
    pickup_address TEXT NOT NULL,
    pickup_lat DOUBLE PRECISION NOT NULL,
    pickup_lon DOUBLE PRECISION NOT NULL,
    destination_address TEXT NOT NULL,
    dest_lat DOUBLE PRECISION NOT NULL,
    dest_lon DOUBLE PRECISION NOT NULL,
    food_name TEXT NOT NULL,
    quantity DOUBLE PRECISION NOT NULL,
    quantity_unit TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    temperature_at_pickup_c DOUBLE PRECISION,
    beneficiaries_served INTEGER,
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tasks_volunteer_status ON public.collection_tasks (volunteer_id, status);
CREATE INDEX IF NOT EXISTS idx_tasks_donation ON public.collection_tasks (donation_id);

-- 9. Notifications
CREATE TABLE IF NOT EXISTS public.notifications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    type TEXT NOT NULL,
    title_en TEXT NOT NULL,
    title_ta TEXT NOT NULL,
    message_en TEXT NOT NULL,
    message_ta TEXT NOT NULL,
    related_id TEXT,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    email_status JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_user_created ON public.notifications (user_id, created_at DESC);

-- 10. Food Safety Records
CREATE TABLE IF NOT EXISTS public.food_safety_records (
    id TEXT PRIMARY KEY,
    donation_id TEXT NOT NULL REFERENCES public.donations(id) ON DELETE CASCADE,
    donor_id TEXT NOT NULL,
    fssai_compliant BOOLEAN NOT NULL DEFAULT TRUE,
    risk_level TEXT NOT NULL DEFAULT 'low',
    safety_flags JSONB NOT NULL DEFAULT '[]'::jsonb,
    max_safe_window_hours DOUBLE PRECISION NOT NULL DEFAULT 6.0,
    allergens JSONB NOT NULL DEFAULT '[]'::jsonb,
    storage_requirement TEXT NOT NULL,
    storage_temperature_c DOUBLE PRECISION,
    human_verified BOOLEAN NOT NULL DEFAULT TRUE,
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_safety_donation ON public.food_safety_records (donation_id);

-- 11. Impact Reports
CREATE TABLE IF NOT EXISTS public.impact_reports (
    id TEXT PRIMARY KEY,
    period TEXT NOT NULL,
    meals_rescued INTEGER NOT NULL DEFAULT 0,
    kg_saved DOUBLE PRECISION NOT NULL DEFAULT 0,
    co2_prevented_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
    donations_count INTEGER NOT NULL DEFAULT 0
);

-- 12. Audit Logs
CREATE TABLE IF NOT EXISTS public.audit_logs (
    id TEXT PRIMARY KEY,
    actor_id TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_created ON public.audit_logs (created_at DESC);

-- 13. AI Predictions History
CREATE TABLE IF NOT EXISTS public.ai_predictions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    prediction_type TEXT NOT NULL,
    filename TEXT,
    suggested_category TEXT,
    confidence DOUBLE PRECISION,
    model_mode TEXT,
    prediction_source TEXT,
    city TEXT,
    is_fallback BOOLEAN DEFAULT FALSE,
    visual_metrics JSONB,
    top_shortage_zone TEXT,
    top_shortage_quantity DOUBLE PRECISION,
    forecasts_count INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ai_pred_user_created ON public.ai_predictions (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ai_pred_type_created ON public.ai_predictions (prediction_type, created_at DESC);

-- Enable Row Level Security across all tables (Backend uses Secret Key to enforce RBAC safely)
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.donor_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ngo_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.volunteer_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.donations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.donation_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.collection_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.food_safety_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.impact_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_predictions ENABLE ROW LEVEL SECURITY;

-- Public read access ONLY for aggregate non-PII impact_reports
DROP POLICY IF EXISTS "Public read impact reports" ON public.impact_reports;
CREATE POLICY "Public read impact reports" ON public.impact_reports
    FOR SELECT USING (true);

-- Explicit PostgREST role privileges (service_role bypasses RLS for backend API)
GRANT USAGE ON SCHEMA public TO service_role, anon, authenticated;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO service_role;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO service_role;
GRANT SELECT ON public.impact_reports TO anon, authenticated;
