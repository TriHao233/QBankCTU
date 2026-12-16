-- Business flow V2: subject lifecycle, CLO axis and question AI-check flow
-- (docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md, mục 5, 7.6, 19).

-- Subject lifecycle: DE_XUAT -> HOAT_DONG | TU_CHOI; HOAT_DONG <-> NGUNG_HOAT_DONG.
ALTER TABLE subjects
    ADD COLUMN status text NOT NULL DEFAULT 'HOAT_DONG'
        CONSTRAINT ck_subjects_status CHECK (status IN ('DE_XUAT', 'HOAT_DONG', 'TU_CHOI', 'NGUNG_HOAT_DONG')),
    ADD COLUMN credits smallint CONSTRAINT ck_subjects_credits CHECK (credits IS NULL OR credits BETWEEN 1 AND 20),
    ADD COLUMN active_syllabus_version text NOT NULL DEFAULT 'default',
    ADD COLUMN proposed_by_user_id text REFERENCES users(id),
    ADD COLUMN status_reason text;
UPDATE subjects SET status = CASE WHEN is_active THEN 'HOAT_DONG' ELSE 'NGUNG_HOAT_DONG' END;
CREATE INDEX ix_subjects_status ON subjects (status);

-- CLO: type, Bloom target, syllabus version, content version and status.
ALTER TABLE learning_outcomes
    ADD COLUMN clo_type text NOT NULL DEFAULT 'KIEN_THUC'
        CONSTRAINT ck_clo_type CHECK (clo_type IN ('KIEN_THUC', 'KY_NANG', 'TU_CHU_TRACH_NHIEM')),
    ADD COLUMN bloom_target smallint CONSTRAINT ck_clo_bloom_target CHECK (bloom_target BETWEEN 1 AND 6),
    ADD COLUMN syllabus_version text NOT NULL DEFAULT 'default',
    ADD COLUMN version integer NOT NULL DEFAULT 1 CONSTRAINT ck_clo_version CHECK (version > 0),
    ADD COLUMN status text NOT NULL DEFAULT 'HIEU_LUC'
        CONSTRAINT ck_clo_status CHECK (status IN ('DE_XUAT', 'HIEU_LUC', 'TU_CHOI', 'NGUNG')),
    ADD COLUMN chapter_ids jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN plo_mappings jsonb NOT NULL DEFAULT '[]'::jsonb;
UPDATE learning_outcomes SET status = CASE WHEN is_active THEN 'HIEU_LUC' ELSE 'NGUNG' END;

-- CLO codes are unique per syllabus version, not per subject.
DO $$
DECLARE old_name text;
BEGIN
    SELECT conname INTO old_name
    FROM pg_constraint
    WHERE conrelid = 'learning_outcomes'::regclass AND contype = 'u'
      AND pg_get_constraintdef(oid) LIKE '%clo_code%';
    IF old_name IS NOT NULL THEN
        EXECUTE format('ALTER TABLE learning_outcomes DROP CONSTRAINT %I', old_name);
    END IF;
END $$;
DROP INDEX IF EXISTS uq_clo_code_casefold;
CREATE UNIQUE INDEX uq_clo_code_syllabus ON learning_outcomes
    (subject_id, syllabus_version, lower(btrim(clo_code)));

-- Questions: one primary CLO, blocking flags and AI-check labels.
ALTER TABLE questions
    ADD COLUMN primary_clo_id text REFERENCES learning_outcomes(id),
    ADD COLUMN flags jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN ai_check_required boolean NOT NULL DEFAULT false,
    ADD COLUMN ai_check_label text
        CONSTRAINT ck_questions_ai_check_label CHECK (ai_check_label IN ('AI_ERROR', 'NO_AI_RESULT')),
    ADD COLUMN revision_status text
        CONSTRAINT ck_questions_revision_status
        CHECK (revision_status IN ('DRAFT', 'AI_CHECKING', 'PENDING', 'NEEDS_REVISION'));
-- NOT VALID: enforced for new writes without failing on unexpected historical values.
ALTER TABLE questions ADD CONSTRAINT ck_questions_review_status_v2 CHECK (
    review_status IN ('DRAFT', 'AI_CHECKING', 'PENDING', 'APPROVED', 'REJECTED', 'NEEDS_REVISION')
) NOT VALID;
ALTER TABLE questions ADD CONSTRAINT ck_questions_evaluation_status_v2 CHECK (
    evaluation_status IN ('NOT_STARTED', 'QUEUED', 'PROCESSING', 'PASSED', 'FAILED', 'ERROR',
                          'CANCELLED', 'STALE', 'INSUFFICIENT_EVIDENCE', 'EVIDENCE_VALIDATION_FAILED')
) NOT VALID;

UPDATE questions q SET primary_clo_id = primary_clo.id
FROM question_versions v
CROSS JOIN LATERAL (
    SELECT lo.id
    FROM jsonb_array_elements(v.clos) WITH ORDINALITY AS item(clo, position)
    JOIN learning_outcomes lo ON lo.id = item.clo->>'id'
    ORDER BY (item.clo->>'is_primary')::boolean IS TRUE DESC, item.position
    LIMIT 1
) AS primary_clo
WHERE v.id = q.current_version_id;

CREATE INDEX ix_questions_primary_clo ON questions (primary_clo_id) WHERE lifecycle_status = 'ACTIVE';

-- Secondary CLOs are reference-only (never counted in matrices or dashboards).
CREATE TABLE question_secondary_clos (
    question_id text NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    clo_id text NOT NULL REFERENCES learning_outcomes(id),
    PRIMARY KEY (question_id, clo_id)
);
