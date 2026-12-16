-- Business flow V2: evaluator versions = model + evaluation prompt + policies A/B
-- (docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md, mục 11.3–11.5). A version is activated
-- only with an accepted gold-dataset benchmark; at most one version is ACTIVE.
CREATE TABLE evaluator_versions (
    id text PRIMARY KEY,
    code text NOT NULL,
    status text NOT NULL CONSTRAINT ck_evaluator_versions_status CHECK (status IN ('DRAFT', 'ACTIVE', 'RETIRED')),
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by_user_id text REFERENCES users(id),
    activated_at timestamptz,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL
);
CREATE UNIQUE INDEX uq_evaluator_versions_code ON evaluator_versions (code);
CREATE UNIQUE INDEX uq_evaluator_versions_active ON evaluator_versions (status) WHERE status = 'ACTIVE';
