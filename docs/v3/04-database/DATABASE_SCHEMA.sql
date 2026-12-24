CREATE EXTENSION IF NOT EXISTS vector;
CREATE OR REPLACE FUNCTION public.fn_v3_evaluation_run_immutable()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
            BEGIN
                RAISE EXCEPTION 'BR-015 violation: v3_evaluation_runs records are immutable.';
            END;
            $function$
;
CREATE OR REPLACE FUNCTION public.fn_v3_question_version_immutable_content()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
            BEGIN
                IF NEW.question_id IS DISTINCT FROM OLD.question_id
                   OR NEW.version_number IS DISTINCT FROM OLD.version_number
                   OR NEW.question_type IS DISTINCT FROM OLD.question_type
                   OR NEW.language IS DISTINCT FROM OLD.language
                   OR NEW.stem IS DISTINCT FROM OLD.stem
                   OR NEW.stimulus IS DISTINCT FROM OLD.stimulus
                   OR NEW.response_payload IS DISTINCT FROM OLD.response_payload
                   OR NEW.explanation IS DISTINCT FROM OLD.explanation
                   OR NEW.content_sha256 IS DISTINCT FROM OLD.content_sha256
                THEN
                    RAISE EXCEPTION 'BR-014 violation: v3_question_versions content is immutable; INSERT a new version instead.';
                END IF;
                RETURN NEW;
            END;
            $function$
;
CREATE OR REPLACE FUNCTION public.v31_protect_history()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
                  BEGIN RAISE EXCEPTION 'Immutable history'; END; $function$
;
--
-- PostgreSQL database dump
--



-- Dumped from database version 17.12 (Debian 17.12-1.pgdg13+1)
-- Dumped by pg_dump version 17.12 (Debian 17.12-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: v3_audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_audit_logs (
    id bigint NOT NULL,
    actor_user_id character varying(64),
    actor_role character varying(32) NOT NULL,
    action character varying(96) NOT NULL,
    resource_type character varying(64) NOT NULL,
    resource_id character varying(64) NOT NULL,
    subject_id character varying(64),
    before_state jsonb,
    after_state jsonb,
    metadata_json jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_audit_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.v3_audit_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: v3_audit_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.v3_audit_logs_id_seq OWNED BY public.v3_audit_logs.id;


--
-- Name: v3_bank_entries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_bank_entries (
    id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    question_id character varying(64) NOT NULL,
    approved_version_id character varying(64) NOT NULL,
    evaluation_run_id character varying(64) NOT NULL,
    human_review_id character varying(64) NOT NULL,
    status character varying(24) NOT NULL,
    suspended_reason text,
    activated_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_v3_bank_status CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'SUSPENDED'::character varying, 'ARCHIVED'::character varying])::text[])))
);


--
-- Name: v3_blind_attempts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_blind_attempts (
    evaluation_id character varying(64) NOT NULL,
    version_id character varying(64) NOT NULL,
    job_id character varying(64) NOT NULL,
    input_json jsonb NOT NULL,
    result_json jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_chapters; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_chapters (
    id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    order_index integer NOT NULL,
    title character varying(255) NOT NULL
);


--
-- Name: v3_chunks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_chunks (
    id character varying(96) NOT NULL,
    document_version_id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    parent_chunk_id character varying(96),
    chunk_level character varying(16) NOT NULL,
    section_id character varying(96) NOT NULL,
    heading_path jsonb NOT NULL,
    content text NOT NULL,
    token_count integer NOT NULL,
    block_ids jsonb NOT NULL,
    source_span_ids jsonb NOT NULL,
    page_numbers jsonb NOT NULL,
    embedding_profile character varying(128) NOT NULL,
    embedding public.vector(1024),
    CONSTRAINT ck_v3_chunks_level CHECK (((chunk_level)::text = ANY ((ARRAY['PARENT'::character varying, 'CHILD'::character varying])::text[])))
);


--
-- Name: v3_clos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_clos (
    id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    code character varying(32) NOT NULL,
    description text NOT NULL,
    bloom_target_min integer NOT NULL,
    bloom_target_max integer NOT NULL,
    keywords_json jsonb NOT NULL,
    is_official boolean NOT NULL,
    CONSTRAINT ck_v3_clo_bloom CHECK (((bloom_target_min >= 1) AND (bloom_target_max <= 6) AND (bloom_target_min <= bloom_target_max)))
);


--
-- Name: v3_criterion_results; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_criterion_results (
    id character varying(64) NOT NULL,
    evaluation_run_id character varying(64) NOT NULL,
    criterion_id character varying(16) NOT NULL,
    group_id character varying(4) NOT NULL,
    verdict character varying(20) NOT NULL,
    ordinal_score double precision,
    severity character varying(16) NOT NULL,
    dedup_cluster character varying(64) NOT NULL,
    stage character varying(64) NOT NULL,
    evidence_refs jsonb NOT NULL,
    reason text NOT NULL,
    blocks_hard_gate boolean NOT NULL,
    CONSTRAINT ck_v3_crit_verdict CHECK (((verdict)::text = ANY ((ARRAY['PASS'::character varying, 'FAIL'::character varying, 'UNKNOWN'::character varying, 'NOT_APPLICABLE'::character varying])::text[])))
);


--
-- Name: v3_document_versions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_document_versions (
    id character varying(64) NOT NULL,
    document_id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    version_number integer NOT NULL,
    sha256_hash character varying(64) NOT NULL,
    object_key character varying(512) NOT NULL,
    byte_size bigint NOT NULL,
    parse_status character varying(32) NOT NULL,
    parser_engine character varying(128) NOT NULL,
    canonical_json jsonb,
    section_coverage_ratio double precision NOT NULL,
    is_revoked boolean NOT NULL,
    revoked_at timestamp with time zone,
    revoked_reason text,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_documents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_documents (
    id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    owner_user_id character varying(64) NOT NULL,
    title character varying(512) NOT NULL,
    file_name character varying(512) NOT NULL,
    mime_type character varying(128) NOT NULL,
    current_version_id character varying(64),
    status character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_v3_documents_status CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'REVOKED'::character varying, 'ARCHIVED'::character varying])::text[])))
);


--
-- Name: v3_evaluation_batches; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_evaluation_batches (
    evaluation_id character varying(64) NOT NULL,
    batch_index character varying(48) NOT NULL,
    request_sha256 character varying(64) NOT NULL,
    response_sha256 character varying(64) NOT NULL,
    response_json jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL
);


--
-- Name: v3_evaluation_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_evaluation_runs (
    id character varying(64) NOT NULL,
    question_id character varying(64) NOT NULL,
    question_version_id character varying(64) NOT NULL,
    rubric_version_id character varying(64) NOT NULL,
    generator_model character varying(128) NOT NULL,
    generator_digest character varying(128) NOT NULL,
    evaluator_model character varying(128) NOT NULL,
    evaluator_digest character varying(128) NOT NULL,
    technical_status character varying(32) NOT NULL,
    decision character varying(32) NOT NULL,
    weighted_score double precision,
    hard_gate_passed boolean NOT NULL,
    hard_gate_blockers jsonb NOT NULL,
    blind_input_json jsonb NOT NULL,
    blind_result_json jsonb NOT NULL,
    blind_agrees boolean,
    evidence_report_json jsonb NOT NULL,
    raw_telemetry_json jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL,
    idempotency_key character varying(128),
    CONSTRAINT ck_v3_eval_decision CHECK (((decision)::text = ANY ((ARRAY['AI_VERIFIED'::character varying, 'NEEDS_REVISION'::character varying, 'AI_FAILED'::character varying, 'EVALUATION_INCOMPLETE'::character varying, 'EVALUATION_ERROR'::character varying])::text[]))),
    CONSTRAINT ck_v3_eval_tech_status CHECK (((technical_status)::text = ANY ((ARRAY['COMPLETED'::character varying, 'EVALUATION_INCOMPLETE'::character varying, 'EVALUATION_ERROR'::character varying])::text[])))
);


--
-- Name: v3_exam_exports; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_exam_exports (
    id character varying(64) NOT NULL,
    exam_id character varying(64) NOT NULL,
    export_format character varying(32) NOT NULL,
    compatibility_status character varying(32) NOT NULL,
    object_key character varying(512),
    sha256_hash character varying(64),
    warnings_json jsonb NOT NULL,
    created_by_user_id character varying(64) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    variant_id character varying(64),
    variant_code character varying(32) DEFAULT 'BASE'::character varying NOT NULL,
    filename character varying(255),
    mime_type character varying(128),
    byte_size bigint,
    render_version character varying(64) DEFAULT 'v3.1-binary'::character varying,
    idempotency_key character varying(128)
);


--
-- Name: v3_exam_items; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_exam_items (
    id character varying(64) NOT NULL,
    exam_id character varying(64) NOT NULL,
    order_index integer NOT NULL,
    question_id character varying(64) NOT NULL,
    question_version_id character varying(64) NOT NULL,
    content_sha256 character varying(64) NOT NULL,
    score_weight double precision NOT NULL,
    snapshot_json jsonb NOT NULL
);


--
-- Name: v3_exam_variants; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_exam_variants (
    id character varying(64) NOT NULL,
    exam_id character varying(64) NOT NULL,
    variant_code character varying(32) NOT NULL,
    variant_json jsonb NOT NULL,
    answer_key_json jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_exams; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_exams (
    id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    created_by_user_id character varying(64) NOT NULL,
    title character varying(512) NOT NULL,
    blueprint_request_json jsonb NOT NULL,
    total_score double precision NOT NULL,
    status character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_external_identities; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_external_identities (
    id character varying(64) NOT NULL,
    user_id character varying(64) NOT NULL,
    issuer character varying(512) NOT NULL,
    subject_claim character varying(255) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_extraction_issues; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_extraction_issues (
    id character varying(64) NOT NULL,
    document_version_id character varying(64) NOT NULL,
    block_id character varying(96),
    severity character varying(32) NOT NULL,
    issue_type character varying(64) NOT NULL,
    message text NOT NULL,
    resolved boolean NOT NULL
);


--
-- Name: v3_generation_plans; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_generation_plans (
    id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    document_version_id character varying(64) NOT NULL,
    created_by_user_id character varying(64) NOT NULL,
    solver_backend character varying(64) NOT NULL,
    status character varying(32) NOT NULL,
    request_json jsonb NOT NULL,
    solution_json jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_gpu_leases; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_gpu_leases (
    resource_name character varying(64) NOT NULL,
    holder_worker_id character varying(128),
    active_model character varying(128),
    fencing_token bigint NOT NULL,
    lease_expires_at timestamp with time zone,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: v3_human_reviews; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_human_reviews (
    id character varying(64) NOT NULL,
    question_id character varying(64) NOT NULL,
    question_version_id character varying(64) NOT NULL,
    evaluation_run_id character varying(64) NOT NULL,
    reviewer_user_id character varying(64) NOT NULL,
    reviewer_member_role character varying(32) NOT NULL,
    decision character varying(24) NOT NULL,
    checklist_json jsonb NOT NULL,
    comment text NOT NULL,
    rejection_reason text,
    created_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_v3_review_decision CHECK (((decision)::text = ANY ((ARRAY['APPROVE'::character varying, 'REJECT'::character varying, 'REQUEST_REVISION'::character varying])::text[])))
);


--
-- Name: v3_job_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_job_events (
    id bigint NOT NULL,
    job_id character varying(64) NOT NULL,
    event_type character varying(64) NOT NULL,
    stage character varying(64) NOT NULL,
    progress_pct integer NOT NULL,
    payload_json jsonb NOT NULL,
    is_terminal boolean NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_job_events_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.v3_job_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: v3_job_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.v3_job_events_id_seq OWNED BY public.v3_job_events.id;


--
-- Name: v3_jobs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_jobs (
    id character varying(64) NOT NULL,
    job_type character varying(64) NOT NULL,
    subject_id character varying(64),
    requested_by_user_id character varying(64) NOT NULL,
    idempotency_key character varying(128),
    status character varying(32) NOT NULL,
    payload_json jsonb NOT NULL,
    result_json jsonb,
    error_message text,
    attempt_count integer NOT NULL,
    max_attempts integer NOT NULL,
    worker_id character varying(128),
    fencing_token bigint NOT NULL,
    lease_expires_at timestamp with time zone,
    heartbeat_at timestamp with time zone,
    next_run_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    completed_at timestamp with time zone,
    CONSTRAINT ck_v3_jobs_status CHECK (((status)::text = ANY ((ARRAY['QUEUED'::character varying, 'RUNNING'::character varying, 'RETRYING'::character varying, 'PARTIALLY_COMPLETED'::character varying, 'COMPLETED'::character varying, 'FAILED'::character varying, 'CANCEL_REQUESTED'::character varying, 'CANCELLED'::character varying, 'DEAD_LETTER'::character varying])::text[])))
);


--
-- Name: v3_knowledge_units; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_knowledge_units (
    id character varying(96) NOT NULL,
    document_version_id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    section_id character varying(96) NOT NULL,
    heading_path jsonb NOT NULL,
    unit_type character varying(64) NOT NULL,
    concept character varying(512) NOT NULL,
    statement text NOT NULL,
    conditions_json jsonb NOT NULL,
    source_span_ids jsonb NOT NULL,
    advisory_clo_proposals jsonb NOT NULL,
    estimated_question_capacity integer NOT NULL,
    importance double precision NOT NULL
);


--
-- Name: v3_org_units; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_org_units (
    id character varying(64) NOT NULL,
    code character varying(64) NOT NULL,
    name character varying(255) NOT NULL,
    unit_type character varying(32) NOT NULL,
    parent_id character varying(64),
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_outbox_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_outbox_events (
    id bigint NOT NULL,
    aggregate_type character varying(64) NOT NULL,
    aggregate_id character varying(64) NOT NULL,
    event_type character varying(64) NOT NULL,
    payload_json jsonb NOT NULL,
    published_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_outbox_events_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.v3_outbox_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: v3_outbox_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.v3_outbox_events_id_seq OWNED BY public.v3_outbox_events.id;


--
-- Name: v3_plos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_plos (
    id character varying(64) NOT NULL,
    program_id character varying(64) NOT NULL,
    code character varying(32) NOT NULL,
    description text NOT NULL
);


--
-- Name: v3_programs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_programs (
    id character varying(64) NOT NULL,
    code character varying(64) NOT NULL,
    name character varying(255) NOT NULL,
    org_unit_id character varying(64),
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: v3_question_evidence; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_question_evidence (
    id character varying(64) NOT NULL,
    question_version_id character varying(64) NOT NULL,
    handle character varying(16) NOT NULL,
    source_span_id character varying(96) NOT NULL,
    exact_source_text text NOT NULL,
    content_hash character varying(64) NOT NULL
);


--
-- Name: v3_question_versions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_question_versions (
    id character varying(64) NOT NULL,
    question_id character varying(64) NOT NULL,
    version_number integer NOT NULL,
    parent_version_id character varying(64),
    question_type character varying(16) NOT NULL,
    language character varying(8) NOT NULL,
    lifecycle_status character varying(32) NOT NULL,
    stem text NOT NULL,
    stimulus text,
    response_payload jsonb NOT NULL,
    explanation text NOT NULL,
    requested_bloom integer NOT NULL,
    generated_bloom integer NOT NULL,
    evaluated_bloom integer,
    approved_bloom integer,
    knowledge_dimension character varying(32) NOT NULL,
    requested_clo_id character varying(64),
    proposed_clo_id character varying(64),
    evaluated_clo_id character varying(64),
    approved_clo_id character varying(64),
    predicted_difficulty character varying(16) NOT NULL,
    empirical_difficulty double precision,
    score_weight double precision NOT NULL,
    shuffle_locked boolean NOT NULL,
    content_sha256 character varying(64) NOT NULL,
    origin_type character varying(32) NOT NULL,
    model_name character varying(128),
    model_digest character varying(128),
    prompt_version character varying(64),
    knowledge_unit_ids jsonb NOT NULL,
    claimed_by_user_id character varying(64),
    latest_evaluation_run_id character varying(64),
    created_by_user_id character varying(64) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    idempotency_key character varying(128),
    CONSTRAINT ck_v3_qv_diff CHECK (((predicted_difficulty)::text = ANY ((ARRAY['EASY'::character varying, 'MEDIUM'::character varying, 'HARD'::character varying])::text[]))),
    CONSTRAINT ck_v3_qv_lang CHECK (((language)::text = ANY ((ARRAY['vi'::character varying, 'en'::character varying])::text[]))),
    CONSTRAINT ck_v3_qv_lifecycle CHECK (((lifecycle_status)::text = ANY ((ARRAY['DRAFT'::character varying, 'AI_EVALUATING'::character varying, 'AI_FAILED'::character varying, 'NEEDS_REVISION'::character varying, 'AI_VERIFIED'::character varying, 'HUMAN_REVIEWING'::character varying, 'COMPLETE'::character varying, 'REJECTED'::character varying, 'ARCHIVED'::character varying])::text[]))),
    CONSTRAINT ck_v3_qv_type CHECK (((question_type)::text = ANY ((ARRAY['TYPE-01'::character varying, 'TYPE-02'::character varying, 'TYPE-03'::character varying, 'TYPE-04'::character varying, 'TYPE-05'::character varying, 'TYPE-06'::character varying, 'TYPE-07'::character varying])::text[])))
);


--
-- Name: v3_questions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_questions (
    id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    document_version_id character varying(64) NOT NULL,
    author_user_id character varying(64) NOT NULL,
    current_version_id character varying(64),
    approved_version_id character varying(64),
    bank_status character varying(48) NOT NULL,
    lock_version integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    share_scope character varying(32) DEFAULT 'SUBJECT'::character varying NOT NULL,
    idempotency_key character varying(128),
    CONSTRAINT ck_v3_questions_bank_status CHECK (((bank_status)::text = ANY ((ARRAY['UNLISTED'::character varying, 'ACTIVE'::character varying, 'SUSPENDED'::character varying, 'ARCHIVED'::character varying, 'LEGACY_REQUIRES_V3_REVALIDATION'::character varying])::text[])))
);


--
-- Name: v3_rubric_versions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_rubric_versions (
    id character varying(64) NOT NULL,
    rubric_code character varying(64) NOT NULL,
    version_tag character varying(32) NOT NULL,
    weights_json jsonb NOT NULL,
    thresholds_json jsonb NOT NULL,
    criteria_count integer NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    rubric_hash character varying(64)
);


--
-- Name: v3_source_spans; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_source_spans (
    id character varying(96) NOT NULL,
    document_version_id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    block_id character varying(96) NOT NULL,
    heading_path jsonb NOT NULL,
    page_number integer,
    bbox_json jsonb,
    char_start integer NOT NULL,
    char_end integer NOT NULL,
    exact_text text NOT NULL,
    content_hash character varying(64) NOT NULL,
    is_unreadable boolean NOT NULL
);


--
-- Name: v3_subject_memberships; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_subject_memberships (
    id character varying(64) NOT NULL,
    subject_id character varying(64) NOT NULL,
    user_id character varying(64) NOT NULL,
    member_role character varying(32) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_v3_subject_member_role CHECK (((member_role)::text = ANY ((ARRAY['PHU_TRACH'::character varying, 'THAM_GIA'::character varying])::text[])))
);


--
-- Name: v3_subjects; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_subjects (
    id character varying(64) NOT NULL,
    code character varying(64) NOT NULL,
    name character varying(255) NOT NULL,
    program_id character varying(64),
    org_unit_id character varying(64),
    status character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_v3_subjects_status CHECK (((status)::text = ANY ((ARRAY['DE_XUAT'::character varying, 'HOAT_DONG'::character varying, 'NGUNG_HOAT_DONG'::character varying, 'TU_CHOI'::character varying])::text[])))
);


--
-- Name: v3_users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.v3_users (
    id character varying(64) NOT NULL,
    email character varying(255) NOT NULL,
    full_name character varying(255) NOT NULL,
    role character varying(32) NOT NULL,
    staff_code character varying(64),
    org_unit_id character varying(64),
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_v3_users_role CHECK (((role)::text = ANY ((ARRAY['ADMIN'::character varying, 'TEACHER'::character varying])::text[])))
);


--
-- Name: v3_audit_logs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_audit_logs ALTER COLUMN id SET DEFAULT nextval('public.v3_audit_logs_id_seq'::regclass);


--
-- Name: v3_job_events id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_job_events ALTER COLUMN id SET DEFAULT nextval('public.v3_job_events_id_seq'::regclass);


--
-- Name: v3_outbox_events id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_outbox_events ALTER COLUMN id SET DEFAULT nextval('public.v3_outbox_events_id_seq'::regclass);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: v3_clos uq_v3_clo_subj_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_clos
    ADD CONSTRAINT uq_v3_clo_subj_code UNIQUE (subject_id, code);


--
-- Name: v3_document_versions uq_v3_doc_ver_num; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_document_versions
    ADD CONSTRAINT uq_v3_doc_ver_num UNIQUE (document_id, version_number);


--
-- Name: v3_exam_variants uq_v3_exam_variant_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_variants
    ADD CONSTRAINT uq_v3_exam_variant_code UNIQUE (exam_id, variant_code);


--
-- Name: v3_external_identities uq_v3_ext_identity_iss_sub; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_external_identities
    ADD CONSTRAINT uq_v3_ext_identity_iss_sub UNIQUE (issuer, subject_claim);


--
-- Name: v3_plos uq_v3_plo_prog_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_plos
    ADD CONSTRAINT uq_v3_plo_prog_code UNIQUE (program_id, code);


--
-- Name: v3_question_versions uq_v3_qv_id_qid; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT uq_v3_qv_id_qid UNIQUE (id, question_id);


--
-- Name: v3_question_versions uq_v3_qv_q_vernum; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT uq_v3_qv_q_vernum UNIQUE (question_id, version_number);


--
-- Name: v3_subject_memberships uq_v3_subject_member; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_subject_memberships
    ADD CONSTRAINT uq_v3_subject_member UNIQUE (subject_id, user_id);


--
-- Name: v3_audit_logs v3_audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_audit_logs
    ADD CONSTRAINT v3_audit_logs_pkey PRIMARY KEY (id);


--
-- Name: v3_bank_entries v3_bank_entries_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_bank_entries
    ADD CONSTRAINT v3_bank_entries_pkey PRIMARY KEY (id);


--
-- Name: v3_bank_entries v3_bank_entries_question_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_bank_entries
    ADD CONSTRAINT v3_bank_entries_question_id_key UNIQUE (question_id);


--
-- Name: v3_blind_attempts v3_blind_attempts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_blind_attempts
    ADD CONSTRAINT v3_blind_attempts_pkey PRIMARY KEY (evaluation_id);


--
-- Name: v3_chapters v3_chapters_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_chapters
    ADD CONSTRAINT v3_chapters_pkey PRIMARY KEY (id);


--
-- Name: v3_chunks v3_chunks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_chunks
    ADD CONSTRAINT v3_chunks_pkey PRIMARY KEY (id);


--
-- Name: v3_clos v3_clos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_clos
    ADD CONSTRAINT v3_clos_pkey PRIMARY KEY (id);


--
-- Name: v3_criterion_results v3_criterion_results_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_criterion_results
    ADD CONSTRAINT v3_criterion_results_pkey PRIMARY KEY (id);


--
-- Name: v3_document_versions v3_document_versions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_document_versions
    ADD CONSTRAINT v3_document_versions_pkey PRIMARY KEY (id);


--
-- Name: v3_documents v3_documents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_documents
    ADD CONSTRAINT v3_documents_pkey PRIMARY KEY (id);


--
-- Name: v3_evaluation_batches v3_evaluation_batches_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_evaluation_batches
    ADD CONSTRAINT v3_evaluation_batches_pkey PRIMARY KEY (evaluation_id, batch_index);


--
-- Name: v3_evaluation_runs v3_evaluation_runs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_evaluation_runs
    ADD CONSTRAINT v3_evaluation_runs_pkey PRIMARY KEY (id);


--
-- Name: v3_exam_exports v3_exam_exports_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_exports
    ADD CONSTRAINT v3_exam_exports_pkey PRIMARY KEY (id);


--
-- Name: v3_exam_items v3_exam_items_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_items
    ADD CONSTRAINT v3_exam_items_pkey PRIMARY KEY (id);


--
-- Name: v3_exam_variants v3_exam_variants_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_variants
    ADD CONSTRAINT v3_exam_variants_pkey PRIMARY KEY (id);


--
-- Name: v3_exams v3_exams_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exams
    ADD CONSTRAINT v3_exams_pkey PRIMARY KEY (id);


--
-- Name: v3_external_identities v3_external_identities_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_external_identities
    ADD CONSTRAINT v3_external_identities_pkey PRIMARY KEY (id);


--
-- Name: v3_extraction_issues v3_extraction_issues_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_extraction_issues
    ADD CONSTRAINT v3_extraction_issues_pkey PRIMARY KEY (id);


--
-- Name: v3_generation_plans v3_generation_plans_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_generation_plans
    ADD CONSTRAINT v3_generation_plans_pkey PRIMARY KEY (id);


--
-- Name: v3_gpu_leases v3_gpu_leases_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_gpu_leases
    ADD CONSTRAINT v3_gpu_leases_pkey PRIMARY KEY (resource_name);


--
-- Name: v3_human_reviews v3_human_reviews_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_human_reviews
    ADD CONSTRAINT v3_human_reviews_pkey PRIMARY KEY (id);


--
-- Name: v3_job_events v3_job_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_job_events
    ADD CONSTRAINT v3_job_events_pkey PRIMARY KEY (id);


--
-- Name: v3_jobs v3_jobs_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_jobs
    ADD CONSTRAINT v3_jobs_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: v3_jobs v3_jobs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_jobs
    ADD CONSTRAINT v3_jobs_pkey PRIMARY KEY (id);


--
-- Name: v3_knowledge_units v3_knowledge_units_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_knowledge_units
    ADD CONSTRAINT v3_knowledge_units_pkey PRIMARY KEY (id);


--
-- Name: v3_org_units v3_org_units_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_org_units
    ADD CONSTRAINT v3_org_units_code_key UNIQUE (code);


--
-- Name: v3_org_units v3_org_units_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_org_units
    ADD CONSTRAINT v3_org_units_pkey PRIMARY KEY (id);


--
-- Name: v3_outbox_events v3_outbox_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_outbox_events
    ADD CONSTRAINT v3_outbox_events_pkey PRIMARY KEY (id);


--
-- Name: v3_plos v3_plos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_plos
    ADD CONSTRAINT v3_plos_pkey PRIMARY KEY (id);


--
-- Name: v3_programs v3_programs_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_programs
    ADD CONSTRAINT v3_programs_code_key UNIQUE (code);


--
-- Name: v3_programs v3_programs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_programs
    ADD CONSTRAINT v3_programs_pkey PRIMARY KEY (id);


--
-- Name: v3_question_evidence v3_question_evidence_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_evidence
    ADD CONSTRAINT v3_question_evidence_pkey PRIMARY KEY (id);


--
-- Name: v3_question_versions v3_question_versions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT v3_question_versions_pkey PRIMARY KEY (id);


--
-- Name: v3_questions v3_questions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_questions
    ADD CONSTRAINT v3_questions_pkey PRIMARY KEY (id);


--
-- Name: v3_rubric_versions v3_rubric_versions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_rubric_versions
    ADD CONSTRAINT v3_rubric_versions_pkey PRIMARY KEY (id);


--
-- Name: v3_rubric_versions v3_rubric_versions_version_tag_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_rubric_versions
    ADD CONSTRAINT v3_rubric_versions_version_tag_key UNIQUE (version_tag);


--
-- Name: v3_source_spans v3_source_spans_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_source_spans
    ADD CONSTRAINT v3_source_spans_pkey PRIMARY KEY (id);


--
-- Name: v3_subject_memberships v3_subject_memberships_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_subject_memberships
    ADD CONSTRAINT v3_subject_memberships_pkey PRIMARY KEY (id);


--
-- Name: v3_subjects v3_subjects_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_subjects
    ADD CONSTRAINT v3_subjects_code_key UNIQUE (code);


--
-- Name: v3_subjects v3_subjects_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_subjects
    ADD CONSTRAINT v3_subjects_pkey PRIMARY KEY (id);


--
-- Name: v3_users v3_users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_users
    ADD CONSTRAINT v3_users_pkey PRIMARY KEY (id);


--
-- Name: ix_v3_audit_logs_action; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_audit_logs_action ON public.v3_audit_logs USING btree (action);


--
-- Name: ix_v3_audit_logs_actor_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_audit_logs_actor_user_id ON public.v3_audit_logs USING btree (actor_user_id);


--
-- Name: ix_v3_audit_logs_resource_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_audit_logs_resource_id ON public.v3_audit_logs USING btree (resource_id);


--
-- Name: ix_v3_audit_logs_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_audit_logs_subject_id ON public.v3_audit_logs USING btree (subject_id);


--
-- Name: ix_v3_bank_entries_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_bank_entries_status ON public.v3_bank_entries USING btree (status);


--
-- Name: ix_v3_bank_entries_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_bank_entries_subject_id ON public.v3_bank_entries USING btree (subject_id);


--
-- Name: ix_v3_batch_request; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_batch_request ON public.v3_evaluation_batches USING btree (request_sha256);


--
-- Name: ix_v3_chapters_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_chapters_subject_id ON public.v3_chapters USING btree (subject_id);


--
-- Name: ix_v3_chunks_document_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_chunks_document_version_id ON public.v3_chunks USING btree (document_version_id);


--
-- Name: ix_v3_chunks_embedding_hnsw; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_chunks_embedding_hnsw ON public.v3_chunks USING hnsw (embedding public.vector_cosine_ops) WITH (m='16', ef_construction='64');


--
-- Name: ix_v3_chunks_parent_chunk_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_chunks_parent_chunk_id ON public.v3_chunks USING btree (parent_chunk_id);


--
-- Name: ix_v3_chunks_scope; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_chunks_scope ON public.v3_chunks USING btree (subject_id, document_version_id, chunk_level);


--
-- Name: ix_v3_chunks_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_chunks_subject_id ON public.v3_chunks USING btree (subject_id);


--
-- Name: ix_v3_clos_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_clos_subject_id ON public.v3_clos USING btree (subject_id);


--
-- Name: ix_v3_criterion_results_evaluation_run_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_criterion_results_evaluation_run_id ON public.v3_criterion_results USING btree (evaluation_run_id);


--
-- Name: ix_v3_document_versions_document_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_document_versions_document_id ON public.v3_document_versions USING btree (document_id);


--
-- Name: ix_v3_document_versions_is_revoked; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_document_versions_is_revoked ON public.v3_document_versions USING btree (is_revoked);


--
-- Name: ix_v3_document_versions_sha256_hash; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_document_versions_sha256_hash ON public.v3_document_versions USING btree (sha256_hash);


--
-- Name: ix_v3_document_versions_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_document_versions_subject_id ON public.v3_document_versions USING btree (subject_id);


--
-- Name: ix_v3_documents_owner_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_documents_owner_user_id ON public.v3_documents USING btree (owner_user_id);


--
-- Name: ix_v3_documents_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_documents_subject_id ON public.v3_documents USING btree (subject_id);


--
-- Name: ix_v3_evaluation_runs_question_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_evaluation_runs_question_id ON public.v3_evaluation_runs USING btree (question_id);


--
-- Name: ix_v3_evaluation_runs_question_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_evaluation_runs_question_version_id ON public.v3_evaluation_runs USING btree (question_version_id);


--
-- Name: ix_v3_exam_exports_exam_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_exam_exports_exam_id ON public.v3_exam_exports USING btree (exam_id);


--
-- Name: ix_v3_exam_exports_variant_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_exam_exports_variant_id ON public.v3_exam_exports USING btree (variant_id);


--
-- Name: ix_v3_exam_items_exam_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_exam_items_exam_id ON public.v3_exam_items USING btree (exam_id);


--
-- Name: ix_v3_exam_variants_exam_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_exam_variants_exam_id ON public.v3_exam_variants USING btree (exam_id);


--
-- Name: ix_v3_exams_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_exams_subject_id ON public.v3_exams USING btree (subject_id);


--
-- Name: ix_v3_external_identities_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_external_identities_user_id ON public.v3_external_identities USING btree (user_id);


--
-- Name: ix_v3_extraction_issues_document_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_extraction_issues_document_version_id ON public.v3_extraction_issues USING btree (document_version_id);


--
-- Name: ix_v3_generation_plans_document_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_generation_plans_document_version_id ON public.v3_generation_plans USING btree (document_version_id);


--
-- Name: ix_v3_generation_plans_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_generation_plans_subject_id ON public.v3_generation_plans USING btree (subject_id);


--
-- Name: ix_v3_human_reviews_question_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_human_reviews_question_id ON public.v3_human_reviews USING btree (question_id);


--
-- Name: ix_v3_human_reviews_question_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_human_reviews_question_version_id ON public.v3_human_reviews USING btree (question_version_id);


--
-- Name: ix_v3_job_events_job_seq; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_job_events_job_seq ON public.v3_job_events USING btree (job_id, id);


--
-- Name: ix_v3_jobs_claim; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_jobs_claim ON public.v3_jobs USING btree (status, next_run_at, created_at);


--
-- Name: ix_v3_jobs_job_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_jobs_job_type ON public.v3_jobs USING btree (job_type);


--
-- Name: ix_v3_jobs_requested_by_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_jobs_requested_by_user_id ON public.v3_jobs USING btree (requested_by_user_id);


--
-- Name: ix_v3_jobs_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_jobs_subject_id ON public.v3_jobs USING btree (subject_id);


--
-- Name: ix_v3_knowledge_units_document_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_knowledge_units_document_version_id ON public.v3_knowledge_units USING btree (document_version_id);


--
-- Name: ix_v3_knowledge_units_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_knowledge_units_subject_id ON public.v3_knowledge_units USING btree (subject_id);


--
-- Name: ix_v3_question_evidence_question_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_question_evidence_question_version_id ON public.v3_question_evidence USING btree (question_version_id);


--
-- Name: ix_v3_question_evidence_source_span_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_question_evidence_source_span_id ON public.v3_question_evidence USING btree (source_span_id);


--
-- Name: ix_v3_question_versions_content_sha256; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_question_versions_content_sha256 ON public.v3_question_versions USING btree (content_sha256);


--
-- Name: ix_v3_question_versions_lifecycle_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_question_versions_lifecycle_status ON public.v3_question_versions USING btree (lifecycle_status);


--
-- Name: ix_v3_question_versions_question_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_question_versions_question_id ON public.v3_question_versions USING btree (question_id);


--
-- Name: ix_v3_questions_author_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_questions_author_user_id ON public.v3_questions USING btree (author_user_id);


--
-- Name: ix_v3_questions_document_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_questions_document_version_id ON public.v3_questions USING btree (document_version_id);


--
-- Name: ix_v3_questions_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_questions_subject_id ON public.v3_questions USING btree (subject_id);


--
-- Name: ix_v3_source_spans_document_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_source_spans_document_version_id ON public.v3_source_spans USING btree (document_version_id);


--
-- Name: ix_v3_source_spans_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_source_spans_subject_id ON public.v3_source_spans USING btree (subject_id);


--
-- Name: ix_v3_subject_memberships_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_subject_memberships_subject_id ON public.v3_subject_memberships USING btree (subject_id);


--
-- Name: ix_v3_subject_memberships_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_v3_subject_memberships_user_id ON public.v3_subject_memberships USING btree (user_id);


--
-- Name: ix_v3_users_email; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_v3_users_email ON public.v3_users USING btree (email);


--
-- Name: uq_active_rubric; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_active_rubric ON public.v3_rubric_versions USING btree (rubric_code) WHERE is_active;


--
-- Name: uq_v3_eval_idem_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_v3_eval_idem_key ON public.v3_evaluation_runs USING btree (idempotency_key) WHERE (idempotency_key IS NOT NULL);


--
-- Name: uq_v3_exam_exports_idem_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_v3_exam_exports_idem_key ON public.v3_exam_exports USING btree (idempotency_key) WHERE (idempotency_key IS NOT NULL);


--
-- Name: uq_v3_questions_idem_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_v3_questions_idem_key ON public.v3_questions USING btree (idempotency_key) WHERE (idempotency_key IS NOT NULL);


--
-- Name: uq_v3_qv_idem_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_v3_qv_idem_key ON public.v3_question_versions USING btree (idempotency_key) WHERE (idempotency_key IS NOT NULL);


--
-- Name: v3_evaluation_runs trg_v3_eval_immutable; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_v3_eval_immutable BEFORE DELETE OR UPDATE ON public.v3_evaluation_runs FOR EACH ROW EXECUTE FUNCTION public.fn_v3_evaluation_run_immutable();


--
-- Name: v3_question_versions trg_v3_qv_immutable_content; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_v3_qv_immutable_content BEFORE UPDATE ON public.v3_question_versions FOR EACH ROW EXECUTE FUNCTION public.fn_v3_question_version_immutable_content();


--
-- Name: v3_blind_attempts v31_history; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER v31_history BEFORE DELETE OR UPDATE ON public.v3_blind_attempts FOR EACH ROW EXECUTE FUNCTION public.v31_protect_history();


--
-- Name: v3_criterion_results v31_history; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER v31_history BEFORE DELETE OR UPDATE ON public.v3_criterion_results FOR EACH ROW EXECUTE FUNCTION public.v31_protect_history();


--
-- Name: v3_evaluation_batches v31_history; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER v31_history BEFORE DELETE OR UPDATE ON public.v3_evaluation_batches FOR EACH ROW EXECUTE FUNCTION public.v31_protect_history();


--
-- Name: v3_evaluation_runs v31_history; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER v31_history BEFORE DELETE OR UPDATE ON public.v3_evaluation_runs FOR EACH ROW EXECUTE FUNCTION public.v31_protect_history();


--
-- Name: v3_human_reviews v31_history; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER v31_history BEFORE DELETE OR UPDATE ON public.v3_human_reviews FOR EACH ROW EXECUTE FUNCTION public.v31_protect_history();


--
-- Name: v3_bank_entries fk_v3_bank_qv_composite; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_bank_entries
    ADD CONSTRAINT fk_v3_bank_qv_composite FOREIGN KEY (approved_version_id, question_id) REFERENCES public.v3_question_versions(id, question_id) ON DELETE RESTRICT;


--
-- Name: v3_evaluation_runs fk_v3_eval_qv_composite; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_evaluation_runs
    ADD CONSTRAINT fk_v3_eval_qv_composite FOREIGN KEY (question_version_id, question_id) REFERENCES public.v3_question_versions(id, question_id) ON DELETE RESTRICT;


--
-- Name: v3_exam_exports fk_v3_exam_exports_variant_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_exports
    ADD CONSTRAINT fk_v3_exam_exports_variant_id FOREIGN KEY (variant_id) REFERENCES public.v3_exam_variants(id) ON DELETE RESTRICT;


--
-- Name: v3_exam_items fk_v3_exam_item_qv_composite; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_items
    ADD CONSTRAINT fk_v3_exam_item_qv_composite FOREIGN KEY (question_version_id, question_id) REFERENCES public.v3_question_versions(id, question_id) ON DELETE RESTRICT;


--
-- Name: v3_human_reviews fk_v3_review_qv_composite; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_human_reviews
    ADD CONSTRAINT fk_v3_review_qv_composite FOREIGN KEY (question_version_id, question_id) REFERENCES public.v3_question_versions(id, question_id) ON DELETE RESTRICT;


--
-- Name: v3_audit_logs v3_audit_logs_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_audit_logs
    ADD CONSTRAINT v3_audit_logs_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.v3_users(id);


--
-- Name: v3_bank_entries v3_bank_entries_evaluation_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_bank_entries
    ADD CONSTRAINT v3_bank_entries_evaluation_run_id_fkey FOREIGN KEY (evaluation_run_id) REFERENCES public.v3_evaluation_runs(id) ON DELETE RESTRICT;


--
-- Name: v3_bank_entries v3_bank_entries_human_review_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_bank_entries
    ADD CONSTRAINT v3_bank_entries_human_review_id_fkey FOREIGN KEY (human_review_id) REFERENCES public.v3_human_reviews(id) ON DELETE RESTRICT;


--
-- Name: v3_bank_entries v3_bank_entries_question_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_bank_entries
    ADD CONSTRAINT v3_bank_entries_question_id_fkey FOREIGN KEY (question_id) REFERENCES public.v3_questions(id) ON DELETE RESTRICT;


--
-- Name: v3_bank_entries v3_bank_entries_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_bank_entries
    ADD CONSTRAINT v3_bank_entries_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_blind_attempts v3_blind_attempts_job_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_blind_attempts
    ADD CONSTRAINT v3_blind_attempts_job_id_fkey FOREIGN KEY (job_id) REFERENCES public.v3_jobs(id);


--
-- Name: v3_blind_attempts v3_blind_attempts_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_blind_attempts
    ADD CONSTRAINT v3_blind_attempts_version_id_fkey FOREIGN KEY (version_id) REFERENCES public.v3_question_versions(id);


--
-- Name: v3_chapters v3_chapters_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_chapters
    ADD CONSTRAINT v3_chapters_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id) ON DELETE CASCADE;


--
-- Name: v3_chunks v3_chunks_document_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_chunks
    ADD CONSTRAINT v3_chunks_document_version_id_fkey FOREIGN KEY (document_version_id) REFERENCES public.v3_document_versions(id) ON DELETE CASCADE;


--
-- Name: v3_chunks v3_chunks_parent_chunk_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_chunks
    ADD CONSTRAINT v3_chunks_parent_chunk_id_fkey FOREIGN KEY (parent_chunk_id) REFERENCES public.v3_chunks(id) ON DELETE CASCADE;


--
-- Name: v3_chunks v3_chunks_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_chunks
    ADD CONSTRAINT v3_chunks_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_clos v3_clos_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_clos
    ADD CONSTRAINT v3_clos_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id) ON DELETE CASCADE;


--
-- Name: v3_criterion_results v3_criterion_results_evaluation_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_criterion_results
    ADD CONSTRAINT v3_criterion_results_evaluation_run_id_fkey FOREIGN KEY (evaluation_run_id) REFERENCES public.v3_evaluation_runs(id) ON DELETE CASCADE;


--
-- Name: v3_document_versions v3_document_versions_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_document_versions
    ADD CONSTRAINT v3_document_versions_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.v3_documents(id) ON DELETE CASCADE;


--
-- Name: v3_document_versions v3_document_versions_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_document_versions
    ADD CONSTRAINT v3_document_versions_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_documents v3_documents_owner_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_documents
    ADD CONSTRAINT v3_documents_owner_user_id_fkey FOREIGN KEY (owner_user_id) REFERENCES public.v3_users(id);


--
-- Name: v3_documents v3_documents_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_documents
    ADD CONSTRAINT v3_documents_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_evaluation_batches v3_evaluation_batches_evaluation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_evaluation_batches
    ADD CONSTRAINT v3_evaluation_batches_evaluation_id_fkey FOREIGN KEY (evaluation_id) REFERENCES public.v3_blind_attempts(evaluation_id) ON DELETE RESTRICT;


--
-- Name: v3_evaluation_runs v3_evaluation_runs_rubric_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_evaluation_runs
    ADD CONSTRAINT v3_evaluation_runs_rubric_version_id_fkey FOREIGN KEY (rubric_version_id) REFERENCES public.v3_rubric_versions(id);


--
-- Name: v3_exam_exports v3_exam_exports_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_exports
    ADD CONSTRAINT v3_exam_exports_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.v3_users(id);


--
-- Name: v3_exam_exports v3_exam_exports_exam_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_exports
    ADD CONSTRAINT v3_exam_exports_exam_id_fkey FOREIGN KEY (exam_id) REFERENCES public.v3_exams(id) ON DELETE CASCADE;


--
-- Name: v3_exam_items v3_exam_items_exam_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_items
    ADD CONSTRAINT v3_exam_items_exam_id_fkey FOREIGN KEY (exam_id) REFERENCES public.v3_exams(id) ON DELETE CASCADE;


--
-- Name: v3_exam_variants v3_exam_variants_exam_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exam_variants
    ADD CONSTRAINT v3_exam_variants_exam_id_fkey FOREIGN KEY (exam_id) REFERENCES public.v3_exams(id) ON DELETE CASCADE;


--
-- Name: v3_exams v3_exams_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exams
    ADD CONSTRAINT v3_exams_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.v3_users(id);


--
-- Name: v3_exams v3_exams_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_exams
    ADD CONSTRAINT v3_exams_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_external_identities v3_external_identities_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_external_identities
    ADD CONSTRAINT v3_external_identities_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.v3_users(id) ON DELETE CASCADE;


--
-- Name: v3_extraction_issues v3_extraction_issues_document_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_extraction_issues
    ADD CONSTRAINT v3_extraction_issues_document_version_id_fkey FOREIGN KEY (document_version_id) REFERENCES public.v3_document_versions(id) ON DELETE CASCADE;


--
-- Name: v3_generation_plans v3_generation_plans_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_generation_plans
    ADD CONSTRAINT v3_generation_plans_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.v3_users(id);


--
-- Name: v3_generation_plans v3_generation_plans_document_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_generation_plans
    ADD CONSTRAINT v3_generation_plans_document_version_id_fkey FOREIGN KEY (document_version_id) REFERENCES public.v3_document_versions(id);


--
-- Name: v3_generation_plans v3_generation_plans_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_generation_plans
    ADD CONSTRAINT v3_generation_plans_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_human_reviews v3_human_reviews_evaluation_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_human_reviews
    ADD CONSTRAINT v3_human_reviews_evaluation_run_id_fkey FOREIGN KEY (evaluation_run_id) REFERENCES public.v3_evaluation_runs(id) ON DELETE RESTRICT;


--
-- Name: v3_human_reviews v3_human_reviews_reviewer_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_human_reviews
    ADD CONSTRAINT v3_human_reviews_reviewer_user_id_fkey FOREIGN KEY (reviewer_user_id) REFERENCES public.v3_users(id) ON DELETE RESTRICT;


--
-- Name: v3_job_events v3_job_events_job_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_job_events
    ADD CONSTRAINT v3_job_events_job_id_fkey FOREIGN KEY (job_id) REFERENCES public.v3_jobs(id) ON DELETE CASCADE;


--
-- Name: v3_jobs v3_jobs_requested_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_jobs
    ADD CONSTRAINT v3_jobs_requested_by_user_id_fkey FOREIGN KEY (requested_by_user_id) REFERENCES public.v3_users(id);


--
-- Name: v3_jobs v3_jobs_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_jobs
    ADD CONSTRAINT v3_jobs_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_knowledge_units v3_knowledge_units_document_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_knowledge_units
    ADD CONSTRAINT v3_knowledge_units_document_version_id_fkey FOREIGN KEY (document_version_id) REFERENCES public.v3_document_versions(id) ON DELETE CASCADE;


--
-- Name: v3_knowledge_units v3_knowledge_units_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_knowledge_units
    ADD CONSTRAINT v3_knowledge_units_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_org_units v3_org_units_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_org_units
    ADD CONSTRAINT v3_org_units_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.v3_org_units(id);


--
-- Name: v3_plos v3_plos_program_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_plos
    ADD CONSTRAINT v3_plos_program_id_fkey FOREIGN KEY (program_id) REFERENCES public.v3_programs(id) ON DELETE CASCADE;


--
-- Name: v3_programs v3_programs_org_unit_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_programs
    ADD CONSTRAINT v3_programs_org_unit_id_fkey FOREIGN KEY (org_unit_id) REFERENCES public.v3_org_units(id);


--
-- Name: v3_question_evidence v3_question_evidence_question_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_evidence
    ADD CONSTRAINT v3_question_evidence_question_version_id_fkey FOREIGN KEY (question_version_id) REFERENCES public.v3_question_versions(id) ON DELETE RESTRICT;


--
-- Name: v3_question_evidence v3_question_evidence_source_span_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_evidence
    ADD CONSTRAINT v3_question_evidence_source_span_id_fkey FOREIGN KEY (source_span_id) REFERENCES public.v3_source_spans(id) ON DELETE RESTRICT;


--
-- Name: v3_question_versions v3_question_versions_approved_clo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT v3_question_versions_approved_clo_id_fkey FOREIGN KEY (approved_clo_id) REFERENCES public.v3_clos(id);


--
-- Name: v3_question_versions v3_question_versions_claimed_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT v3_question_versions_claimed_by_user_id_fkey FOREIGN KEY (claimed_by_user_id) REFERENCES public.v3_users(id);


--
-- Name: v3_question_versions v3_question_versions_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT v3_question_versions_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.v3_users(id);


--
-- Name: v3_question_versions v3_question_versions_evaluated_clo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT v3_question_versions_evaluated_clo_id_fkey FOREIGN KEY (evaluated_clo_id) REFERENCES public.v3_clos(id);


--
-- Name: v3_question_versions v3_question_versions_parent_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT v3_question_versions_parent_version_id_fkey FOREIGN KEY (parent_version_id) REFERENCES public.v3_question_versions(id);


--
-- Name: v3_question_versions v3_question_versions_proposed_clo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT v3_question_versions_proposed_clo_id_fkey FOREIGN KEY (proposed_clo_id) REFERENCES public.v3_clos(id);


--
-- Name: v3_question_versions v3_question_versions_question_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT v3_question_versions_question_id_fkey FOREIGN KEY (question_id) REFERENCES public.v3_questions(id) ON DELETE RESTRICT;


--
-- Name: v3_question_versions v3_question_versions_requested_clo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_question_versions
    ADD CONSTRAINT v3_question_versions_requested_clo_id_fkey FOREIGN KEY (requested_clo_id) REFERENCES public.v3_clos(id);


--
-- Name: v3_questions v3_questions_author_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_questions
    ADD CONSTRAINT v3_questions_author_user_id_fkey FOREIGN KEY (author_user_id) REFERENCES public.v3_users(id);


--
-- Name: v3_questions v3_questions_document_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_questions
    ADD CONSTRAINT v3_questions_document_version_id_fkey FOREIGN KEY (document_version_id) REFERENCES public.v3_document_versions(id);


--
-- Name: v3_questions v3_questions_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_questions
    ADD CONSTRAINT v3_questions_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_source_spans v3_source_spans_document_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_source_spans
    ADD CONSTRAINT v3_source_spans_document_version_id_fkey FOREIGN KEY (document_version_id) REFERENCES public.v3_document_versions(id) ON DELETE CASCADE;


--
-- Name: v3_source_spans v3_source_spans_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_source_spans
    ADD CONSTRAINT v3_source_spans_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id);


--
-- Name: v3_subject_memberships v3_subject_memberships_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_subject_memberships
    ADD CONSTRAINT v3_subject_memberships_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.v3_subjects(id) ON DELETE CASCADE;


--
-- Name: v3_subject_memberships v3_subject_memberships_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_subject_memberships
    ADD CONSTRAINT v3_subject_memberships_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.v3_users(id) ON DELETE CASCADE;


--
-- Name: v3_subjects v3_subjects_org_unit_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_subjects
    ADD CONSTRAINT v3_subjects_org_unit_id_fkey FOREIGN KEY (org_unit_id) REFERENCES public.v3_org_units(id);


--
-- Name: v3_subjects v3_subjects_program_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_subjects
    ADD CONSTRAINT v3_subjects_program_id_fkey FOREIGN KEY (program_id) REFERENCES public.v3_programs(id);


--
-- Name: v3_users v3_users_org_unit_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.v3_users
    ADD CONSTRAINT v3_users_org_unit_id_fkey FOREIGN KEY (org_unit_id) REFERENCES public.v3_org_units(id);


--
-- PostgreSQL database dump complete
--


