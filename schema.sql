-- ═══════════════════════════════════════════════════════════
--  OncoLens — Supabase SQL Schema (v2 — Doctor/Patient)
--  Run this in the Supabase SQL Editor (Dashboard → SQL Editor)
-- ═══════════════════════════════════════════════════════════

-- 1. profiles table (linked to auth.users via trigger)
CREATE TABLE IF NOT EXISTS public.profiles (
    id                UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email             TEXT,
    role              TEXT NOT NULL DEFAULT 'patient' CHECK (role IN ('patient', 'doctor', 'admin')),
    is_subscribed     BOOLEAN NOT NULL DEFAULT FALSE,
    prediction_count  INTEGER NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ DEFAULT NOW(),
    updated_at        TIMESTAMPTZ DEFAULT NOW()
);

-- 2. patients table — created by doctors before each analysis
CREATE TABLE IF NOT EXISTS public.patients (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_id       UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    full_name       TEXT NOT NULL,
    age             INTEGER CHECK (age > 0 AND age < 150),
    gender          TEXT CHECK (gender IN ('Male', 'Female', 'Other', 'Prefer not to say')),
    phone           TEXT,
    email           TEXT,
    patient_id      TEXT,                        -- hospital / clinic ID
    medical_history TEXT,
    symptoms        TEXT,
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- 3. predictions table — links an analysis result to a patient
CREATE TABLE IF NOT EXISTS public.predictions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_id       UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    patient_id      UUID REFERENCES public.patients(id) ON DELETE SET NULL,
    label           TEXT NOT NULL,               -- 'Benign' | 'Malignant'
    confidence      NUMERIC(5,2) NOT NULL,
    is_malignant    BOOLEAN NOT NULL DEFAULT FALSE,
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Row Level Security ─────────────────────────────────────────────────────
ALTER TABLE public.profiles   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.patients   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.predictions ENABLE ROW LEVEL SECURITY;

-- profiles: users see own row
CREATE POLICY "Users can view own profile"
    ON public.profiles FOR SELECT
    USING (auth.uid() = id);

CREATE POLICY "Users can update own profile"
    ON public.profiles FOR UPDATE
    USING (auth.uid() = id);

-- patients: doctors manage their own patients
CREATE POLICY "Doctors can insert patients"
    ON public.patients FOR INSERT
    WITH CHECK (auth.uid() = doctor_id);

CREATE POLICY "Doctors can view their patients"
    ON public.patients FOR SELECT
    USING (auth.uid() = doctor_id);

CREATE POLICY "Doctors can update their patients"
    ON public.patients FOR UPDATE
    USING (auth.uid() = doctor_id);

CREATE POLICY "Doctors can delete their patients"
    ON public.patients FOR DELETE
    USING (auth.uid() = doctor_id);

-- predictions: doctors manage their own predictions
CREATE POLICY "Doctors can insert predictions"
    ON public.predictions FOR INSERT
    WITH CHECK (auth.uid() = doctor_id);

CREATE POLICY "Doctors can view their predictions"
    ON public.predictions FOR SELECT
    USING (auth.uid() = doctor_id);

-- ── Triggers ───────────────────────────────────────────────────────────────
-- Auto-create profile on signup
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER SET search_path = public
AS $$
BEGIN
    INSERT INTO public.profiles (id, email, role)
    VALUES (
        NEW.id,
        NEW.email,
        COALESCE(NEW.raw_user_meta_data->>'role', 'patient')
    );
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- updated_at auto-update
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at = NOW(); RETURN NEW; END;
$$;

DROP TRIGGER IF EXISTS set_profiles_updated_at  ON public.profiles;
DROP TRIGGER IF EXISTS set_patients_updated_at  ON public.patients;

CREATE TRIGGER set_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER set_patients_updated_at
    BEFORE UPDATE ON public.patients
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ── Admin helpers ──────────────────────────────────────────────────────────
-- Make a user admin:
-- UPDATE public.profiles SET role = 'admin' WHERE email = 'your@email.com';

-- ── Verification ───────────────────────────────────────────────────────────
-- SELECT * FROM public.profiles   LIMIT 10;
-- SELECT * FROM public.patients   LIMIT 10;
-- SELECT * FROM public.predictions LIMIT 10;