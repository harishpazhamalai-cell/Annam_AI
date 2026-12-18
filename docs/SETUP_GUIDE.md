# Annam AI — Supabase Setup, Testing & Deployment Guide

## 1. Prerequisites
- Python 3.12+ (or `uv`)
- Node.js 20+ & npm
- A Supabase project (`https://supabase.com/dashboard`)

## 2. One-Time Supabase Database Setup
1. Open your Supabase project -> **SQL Editor** -> **New Query**.
2. Copy and execute [supabase/schema.sql](../supabase/schema.sql) to create all 13 tables, indexes, and RLS policies.
3. The Storage bucket `annam-uploads` is configured for food images and NGO verification documents.

## 3. Environment Configuration
Copy `.env.example` to `.env` in both `backend/` and `frontend/`:
- `backend/.env`:
  - `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `SUPABASE_JWKS_URL`, `SUPABASE_STORAGE_BUCKET=annam-uploads`
  - `JWT_SECRET_KEY`: Set a strong random 64-char secret in production.
  - `USE_LOCAL_DB_FALLBACK=false` in production (set `true` only if you want fallback when schema is pending).
  - Optional: `GOOGLE_MAPS_API_KEY`, `SMTP_*`.
- `frontend/.env`:
  - `VITE_API_BASE_URL=/api` (locally via Vite proxy) or `https://<your-backend>/api` (on Vercel / Android)
  - `VITE_SUPABASE_URL` & `VITE_SUPABASE_PUBLISHABLE_KEY` (**never** put `SUPABASE_SECRET_KEY` in frontend!)

## 4. Running Locally & Testing
```powershell
# Backend
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend
cd frontend
npm.cmd run dev -- --host 0.0.0.0 --port 5173

# Tests & Build
cd backend
.venv\Scripts\python.exe -m pytest -v

cd frontend
npm.cmd run build
```

## 5. Seeded Login Accounts
- **Admin**: `harish@annamai.org` / `harish0404`
- **Donor / NGO / Volunteer Demo Accounts**: `donor@annamai.org`, `bakery@annamai.org`, `ngo@annamai.org`, `seva@annamai.org`, `pending.ngo@annamai.org`, `volunteer@annamai.org`, `volunteer2@annamai.org` (Password: `Password@123`)
