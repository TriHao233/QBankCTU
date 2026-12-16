-- Business flow V2: two roles (Admin, Teacher) and subject membership.
-- Reviewer accounts become Teachers; review rights move from the Reviewer role
-- (reviews.manage + review_subject_ids) to the questions.review_subject permission
-- plus PHU_TRACH membership of a subject.

CREATE TABLE subject_members (
    subject_id text NOT NULL REFERENCES subjects(id),
    user_id text NOT NULL REFERENCES users(id),
    member_role text NOT NULL CHECK (member_role IN ('PHU_TRACH', 'THAM_GIA')),
    assigned_by_user_id text REFERENCES users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (subject_id, user_id)
);
CREATE INDEX ix_subject_members_user ON subject_members (user_id, member_role);

-- Subject creators keep responsibility for the subjects they created.
INSERT INTO subject_members (subject_id, user_id, member_role, created_at, updated_at)
SELECT s.id, s.owner_id, 'PHU_TRACH', s.created_at, now()
FROM subjects s
JOIN users u ON u.id = s.owner_id
WHERE s.owner_id IS NOT NULL AND u.role <> 'Admin'
ON CONFLICT DO NOTHING;

-- Former subject specialists (Reviewer scope) lead the subjects they reviewed.
INSERT INTO subject_members (subject_id, user_id, member_role)
SELECT scope.subject_id, u.id, 'PHU_TRACH'
FROM users u
CROSS JOIN LATERAL jsonb_array_elements_text(u.review_subject_ids) AS scope(subject_id)
JOIN subjects s ON s.id = scope.subject_id
WHERE u.role <> 'Admin'
ON CONFLICT (subject_id, user_id) DO UPDATE SET member_role = 'PHU_TRACH', updated_at = now();

-- Permission vocabulary V2.
CREATE FUNCTION pg_temp.v2_permissions(items jsonb) RETURNS jsonb LANGUAGE sql AS $$
    SELECT coalesce(jsonb_agg(DISTINCT mapped), '[]'::jsonb)
    FROM (
        SELECT CASE value
            WHEN 'reviews.manage' THEN 'questions.review_subject'
            WHEN 'catalog.subjects.manage_own' THEN 'catalog.subjects.propose'
            ELSE value
        END AS mapped
        FROM jsonb_array_elements_text(coalesce(items, '[]'::jsonb)) AS value
        WHERE value NOT IN ('documents.manage_all', 'questions.manage_all', 'admin.ai_review')
    ) AS converted
$$;

-- Reviewer defaults were reviews.manage + questions.export_moodle, both now part of
-- the Teacher defaults, so a converted Reviewer keeps no stale grant/revoke.
UPDATE users SET
    role = 'Teacher',
    permission_grants = '[]'::jsonb,
    permission_revokes = '[]'::jsonb,
    permissions = '[]'::jsonb,
    updated_at = now()
WHERE role = 'Reviewer';

UPDATE users SET
    permission_grants = pg_temp.v2_permissions(permission_grants),
    permission_revokes = pg_temp.v2_permissions(permission_revokes),
    permissions = pg_temp.v2_permissions(permissions)
WHERE role = 'Teacher';

UPDATE users SET permission_grants = '[]'::jsonb, permission_revokes = '[]'::jsonb, permissions = '[]'::jsonb
WHERE role = 'Admin';

-- Teachers who already authored questions or uploaded documents in a subject keep
-- access to that work as participants.
INSERT INTO subject_members (subject_id, user_id, member_role)
SELECT DISTINCT q.subject_id, q.created_by_user_id, 'THAM_GIA'
FROM questions q
JOIN users u ON u.id = q.created_by_user_id AND u.role = 'Teacher'
WHERE q.subject_id IS NOT NULL
ON CONFLICT DO NOTHING;

INSERT INTO subject_members (subject_id, user_id, member_role)
SELECT DISTINCT ds.subject_id, d.uploaded_by_user_id, 'THAM_GIA'
FROM documents d
JOIN document_subjects ds ON ds.document_id = d.id
JOIN users u ON u.id = d.uploaded_by_user_id AND u.role = 'Teacher'
ON CONFLICT DO NOTHING;

DO $$
DECLARE old_name text;
BEGIN
    SELECT conname INTO old_name
    FROM pg_constraint
    WHERE conrelid = 'users'::regclass AND contype = 'c'
      AND pg_get_constraintdef(oid) LIKE '%Reviewer%';
    IF old_name IS NOT NULL THEN
        EXECUTE format('ALTER TABLE users DROP CONSTRAINT %I', old_name);
    END IF;
END $$;
ALTER TABLE users ADD CONSTRAINT ck_users_role_v2 CHECK (role IN ('Admin', 'Teacher'));

-- review_subject_ids is no longer read; kept until the V2 cutover is verified.
COMMENT ON COLUMN users.review_subject_ids IS 'Deprecated by subject_members (migration 0022)';
COMMENT ON COLUMN subjects.owner_id IS 'Deprecated by subject_members (migration 0022)';
