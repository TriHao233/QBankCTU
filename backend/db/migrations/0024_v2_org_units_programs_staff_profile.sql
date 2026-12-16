-- Business flow V2: organisational units, training programmes (CTĐT) with PLOs,
-- and staff profile uniqueness (docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md, mục 4.3, 5.1, 5.6).

-- Trường (SCHOOL) is a root unit; Khoa/Bộ môn (DEPARTMENT) always has a parent unit.
CREATE TABLE org_units (
    id text PRIMARY KEY,
    code text NOT NULL,
    name text NOT NULL,
    unit_type text NOT NULL CONSTRAINT ck_org_units_type CHECK (unit_type IN ('SCHOOL', 'DEPARTMENT')),
    parent_id text REFERENCES org_units(id),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    CONSTRAINT ck_org_units_parent CHECK ((unit_type = 'SCHOOL') = (parent_id IS NULL)),
    CONSTRAINT ck_org_units_not_self_parent CHECK (parent_id IS NULL OR parent_id <> id)
);
CREATE UNIQUE INDEX uq_org_units_code ON org_units (upper(btrim(code)));
CREATE INDEX ix_org_units_parent ON org_units (parent_id);

-- A programme owns its PLO list; CLO plo_mappings reference (program_id, plo_code).
CREATE TABLE programs (
    id text PRIMARY KEY,
    code text NOT NULL,
    name text NOT NULL,
    org_unit_id text REFERENCES org_units(id),
    plos jsonb NOT NULL DEFAULT '[]'::jsonb CONSTRAINT ck_programs_plos_array CHECK (jsonb_typeof(plos) = 'array'),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL
);
CREATE UNIQUE INDEX uq_programs_code ON programs (upper(btrim(code)));

-- MSCB is unique across the system; accounts without one are not constrained.
CREATE UNIQUE INDEX uq_users_staff_code ON users (upper(btrim(profile->>'staff_code')))
    WHERE coalesce(btrim(profile->>'staff_code'), '') <> '';
