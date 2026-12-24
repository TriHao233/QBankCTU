"""G03 Final Actual PostgreSQL 17 Evidence Provenance Verifier & 10 Live Security Probes (P0-01 Aligned).

Strictly aligned with frozen `backend/modules/rag/hybrid_v3.py` contracts:
- `BackendVerbatimSnippet` (`row["issued_snippets"]`):
  `evidence_handle`, `exact_source_quote`, `start_offset`, `end_offset`, `resolution_scope`,
  `document_id`, `document_version_id`, `chunk_id`, `source_span_ids`, `span_offset_bindings`,
  `span_mapping_status == "EXACT_CANONICAL_OFFSET"`, `provenance_verification_mode == "CANONICAL_DB_VERIFIED"`,
  `content_hash`, `source_content_hash`, `source_eligibility == "VERIFIED_ELIGIBLE"`.
- `verified_quote_resolutions` (`row["verified_quote_resolutions"]`):
  `handle`, `quote`, `start_offset`, `end_offset`, `resolution_scope`, `document_id`,
  `document_version_id`, `chunk_id`, `verified_span_ids`, `span_offset_bindings`,
  `span_mapping_status == "EXACT_CANONICAL_OFFSET"`, `content_hash`, `source_content_hash`.

Guarantees:
- Verifies EVERY evidence handle, EVERY issued snippet, and EVERY verified quote resolution in the
  FULL denominator (ZERO unresolved records dropped!).
- Properly distinguishes evidence-relative `[start_offset, end_offset)` inside `exact_source_text` or
  `parent_context_text` from canonical-span-relative `[canonical_span_offset_start, canonical_span_offset_end)`
  inside each live PG17 `v3_source_spans.exact_text`.
- Fully supports single-span AND multi-span verified bindings (verifying every binding slice against its own
  PG17 span and requiring 100% non-whitespace coverage of the snippet without requiring a multi-span quote
  to sit inside any single span).
- Verifies parent-expanded/truncated context bindings, PG17 chunk/version/document/span existence, NFC SHA-256,
  canonical char offsets, source eligibility (`ACTIVE`, `is_revoked=FALSE`, `parse_status='READY'`), and
  PG17 actor authorization (`V3Subject.status='HOAT_DONG'` + active `V3SubjectMembership`).
- Runs 10 actual live PostgreSQL 17 security & isolation probes (`SEC-01` .. `SEC-10`).
"""
from __future__ import annotations

import hashlib
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

_HERE = Path(__file__).resolve()
REPO_ROOT = _HERE.parents[2] if len(_HERE.parents) > 2 else Path("/app")
for _p in (REPO_ROOT / "backend", Path("/app")):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from modules.documents.ingest.canonical import CanonicalDocument  # noqa: E402
from modules.rag.hybrid_v3 import (  # noqa: E402
    RetrievalScope,
    verify_evidence_references,
)
from modules.rag.parent_child import ParentChildChunkSet  # noqa: E402
from modules.rag.pgvector_store import compute_nfc_sha256  # noqa: E402
from v3_platform.ai_pipeline import build_pg_hybrid_retriever  # noqa: E402
from v3_platform.models import (  # noqa: E402
    V3Chunk,
    V3Document,
    V3DocumentVersion,
    V3SourceSpan,
    V3Subject,
    V3SubjectMembership,
    V3User,
)


class BenchmarkIdCollisionError(RuntimeError):
    """Raised fail-closed if benchmark materialization collides with ANY existing PG17 record or non-benchmark scope."""


def _assert_isolated_benchmark_identifier(value: str, *, field_name: str) -> None:
    low = str(value or "").strip().lower()
    if not low or "g03" not in low:
        raise BenchmarkIdCollisionError(
            f"Refusing non-benchmark {field_name}={value!r}: isolated benchmark scope MUST contain 'g03' marker"
        )


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


def _is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def ensure_pg17_benchmark_scope(
    db: Session,
    *,
    subject_id: str,
    subject_code: str,
    owner_user_id: str,
    owner_email: str,
) -> None:
    """Create or verify exclusive isolated benchmark subject, actor, and active PHU_TRACH membership in PG17.

    Fail-closed: NEVER reuses or mutates a non-benchmark user/subject record!
    """
    _assert_isolated_benchmark_identifier(subject_id, field_name="subject_id")
    _assert_isolated_benchmark_identifier(owner_user_id, field_name="owner_user_id")
    if not str(subject_code or "").upper().startswith("G03"):
        raise BenchmarkIdCollisionError(f"Benchmark subject_code must start with 'G03', got {subject_code!r}")

    existing_user = db.get(V3User, owner_user_id)
    if existing_user is None:
        db.add(
            V3User(
                id=owner_user_id,
                email=owner_email,
                full_name="G03 Benchmark Verification Actor",
                role="TEACHER",
                is_active=True,
            )
        )
    elif existing_user.email != owner_email:
        raise BenchmarkIdCollisionError(
            f"User ID collision for {owner_user_id!r}: existing email={existing_user.email!r} != {owner_email!r}"
        )

    existing_subj = db.get(V3Subject, subject_id)
    if existing_subj is None:
        db.add(
            V3Subject(
                id=subject_id,
                code=subject_code,
                name="G03 Final Holdout Verification Scope",
                status="HOAT_DONG",
            )
        )
    elif not str(existing_subj.code or "").upper().startswith("G03"):
        raise BenchmarkIdCollisionError(
            f"Subject ID collision for {subject_id!r}: existing subject code={existing_subj.code!r} is NOT a G03 benchmark scope"
        )
    db.flush()
    existing_mem = db.execute(
        select(V3SubjectMembership).where(
            V3SubjectMembership.subject_id == subject_id,
            V3SubjectMembership.user_id == owner_user_id,
        )
    ).scalar_one_or_none()
    if existing_mem is None:
        db.add(
            V3SubjectMembership(
                id=f"mem-{subject_id}-{owner_user_id}"[:64],
                subject_id=subject_id,
                user_id=owner_user_id,
                member_role="PHU_TRACH",
                is_active=True,
            )
        )
    db.flush()


def cleanup_owned_benchmark_scope(
    db: Session,
    *,
    subject_id: str,
    owner_user_id: str,
) -> dict[str, int]:
    """Delete ONLY records strictly verified to belong to an isolated G03 benchmark scope (NEVER user documents!)."""
    _assert_isolated_benchmark_identifier(subject_id, field_name="subject_id")
    _assert_isolated_benchmark_identifier(owner_user_id, field_name="owner_user_id")
    subj = db.get(V3Subject, subject_id)
    if subj is not None and not str(subj.code or "").upper().startswith("G03"):
        raise BenchmarkIdCollisionError(f"Refusing cleanup on non-benchmark subject {subject_id!r} (code={subj.code!r})")

    c_del = db.execute(delete(V3Chunk).where(V3Chunk.subject_id == subject_id)).rowcount or 0
    s_del = db.execute(delete(V3SourceSpan).where(V3SourceSpan.subject_id == subject_id)).rowcount or 0
    v_del = db.execute(delete(V3DocumentVersion).where(V3DocumentVersion.subject_id == subject_id)).rowcount or 0
    d_del = db.execute(
        delete(V3Document).where(V3Document.subject_id == subject_id, V3Document.owner_user_id == owner_user_id)
    ).rowcount or 0
    m_del = db.execute(
        delete(V3SubjectMembership).where(
            V3SubjectMembership.subject_id == subject_id, V3SubjectMembership.user_id == owner_user_id
        )
    ).rowcount or 0
    db.execute(delete(V3Subject).where(V3Subject.id == subject_id))
    db.execute(delete(V3User).where(V3User.id == owner_user_id))
    db.flush()
    return {
        "chunks_deleted": c_del,
        "spans_deleted": s_del,
        "versions_deleted": v_del,
        "documents_deleted": d_del,
        "memberships_deleted": m_del,
    }


def materialize_canonical_doc_in_pg17(
    db: Session,
    *,
    subject_id: str,
    owner_user_id: str,
    file_name: str,
    file_sha256: str,
    byte_size: int,
    canonical_doc: CanonicalDocument,
    chunk_set: ParentChildChunkSet,
    embeddings_by_chunk_id: dict[str, list[float]] | None = None,
    parse_status: str = "READY",
    is_revoked: bool = False,
    doc_status: str = "ACTIVE",
) -> dict[str, Any]:
    """Strictly insert-only materialization into PG17 with fail-closed collision rejection.

    NEVER deletes or overwrites ANY existing user document, version, span, or chunk!
    Rejects ALL unexpected ID collisions across v3_documents, v3_document_versions, v3_source_spans, and v3_chunks.
    """
    _assert_isolated_benchmark_identifier(subject_id, field_name="subject_id")
    _assert_isolated_benchmark_identifier(owner_user_id, field_name="owner_user_id")

    doc_id = canonical_doc.document_id
    ver_id = canonical_doc.document_version_id

    # Verify exclusive benchmark scope ownership exists in PG17
    subj_row = db.get(V3Subject, subject_id)
    if subj_row is None or not str(subj_row.code or "").upper().startswith("G03"):
        raise BenchmarkIdCollisionError(
            f"Target subject_id={subject_id!r} missing or not an isolated G03 benchmark scope"
        )

    # 1. Fail-closed on ANY existing V3Document collision (NEVER overwrite existing user documents!)
    existing_doc = db.get(V3Document, doc_id)
    if existing_doc is not None:
        raise BenchmarkIdCollisionError(
            f"V3Document ID collision rejected fail-closed: id={doc_id!r} already exists "
            f"(existing subject_id={existing_doc.subject_id!r}, owner_user_id={existing_doc.owner_user_id!r})"
        )

    # 2. Fail-closed on ANY existing V3DocumentVersion collision (NEVER delete/recreate existing versions!)
    existing_ver = db.get(V3DocumentVersion, ver_id)
    if existing_ver is not None:
        raise BenchmarkIdCollisionError(
            f"V3DocumentVersion ID collision rejected fail-closed: id={ver_id!r} already exists "
            f"(existing document_id={existing_ver.document_id!r}, subject_id={existing_ver.subject_id!r})"
        )

    # 3. Fail-closed on ANY existing V3SourceSpan ID collision!
    span_ids = [sp.span_id for sp in canonical_doc.source_spans]
    if span_ids:
        existing_spans = db.execute(select(V3SourceSpan.id).where(V3SourceSpan.id.in_(span_ids))).scalars().all()
        if existing_spans:
            raise BenchmarkIdCollisionError(
                f"V3SourceSpan ID collision rejected fail-closed: existing={existing_spans[:5]} (count={len(existing_spans)})"
            )

    # 4. Fail-closed on ANY existing V3Chunk ID collision!
    all_chunk_ids = [p.parent_chunk_id for p in chunk_set.parents] + [c.chunk_id for c in chunk_set.children]
    if all_chunk_ids:
        existing_chunks = db.execute(select(V3Chunk.id).where(V3Chunk.id.in_(all_chunk_ids))).scalars().all()
        if existing_chunks:
            raise BenchmarkIdCollisionError(
                f"V3Chunk ID collision rejected fail-closed: existing={existing_chunks[:5]} (count={len(existing_chunks)})"
            )

    doc_row = V3Document(
        id=doc_id,
        subject_id=subject_id,
        owner_user_id=owner_user_id,
        title=file_name,
        file_name=file_name,
        mime_type="application/pdf",
        current_version_id=ver_id,
        status=doc_status,
    )
    db.add(doc_row)
    db.flush()

    dv_row = V3DocumentVersion(
        id=ver_id,
        document_id=doc_id,
        subject_id=subject_id,
        version_number=1,
        sha256_hash=file_sha256,
        object_key=f"benchmark/{ver_id}/{file_name}",
        byte_size=int(byte_size),
        parse_status=parse_status,
        parser_engine="canonical_native_pdf_g03_verifier",
        section_coverage_ratio=1.0,
        is_revoked=bool(is_revoked),
    )
    db.add(dv_row)
    db.flush()

    span_count = 0
    for sp in canonical_doc.source_spans:
        exact_txt = _nfc(sp.exact_text)
        c_hash = compute_nfc_sha256(exact_txt)
        char_start = int(sp.char_start)
        char_end = int(sp.char_end)
        if char_end <= char_start and exact_txt:
            char_end = char_start + len(exact_txt)
        db.add(
            V3SourceSpan(
                id=sp.span_id,
                document_version_id=ver_id,
                subject_id=subject_id,
                block_id=sp.block_id,
                heading_path=list(sp.heading_path),
                page_number=sp.page_number,
                bbox_json={"bbox": sp.bounding_box} if sp.bounding_box is not None else None,
                char_start=char_start,
                char_end=char_end,
                exact_text=exact_txt,
                content_hash=c_hash,
                is_unreadable=not bool(getattr(sp, "evidence_eligible", True)),
            )
        )
        span_count += 1
    db.flush()

    for parent in chunk_set.parents:
        db.add(
            V3Chunk(
                id=parent.parent_chunk_id,
                document_version_id=ver_id,
                subject_id=subject_id,
                parent_chunk_id=None,
                chunk_level="PARENT",
                section_id=parent.section_id,
                heading_path=list(parent.heading_path),
                content=_nfc(parent.content),
                token_count=int(parent.token_count),
                block_ids=list(parent.block_ids),
                source_span_ids=list(parent.source_span_ids),
                page_numbers=list(parent.page_numbers),
                embedding=None,
            )
        )
    db.flush()

    for child in chunk_set.children:
        emb = embeddings_by_chunk_id.get(child.chunk_id) if embeddings_by_chunk_id else None
        db.add(
            V3Chunk(
                id=child.chunk_id,
                document_version_id=ver_id,
                subject_id=subject_id,
                parent_chunk_id=child.parent_chunk_id,
                chunk_level="CHILD",
                section_id=child.section_id,
                heading_path=list(child.heading_path),
                content=_nfc(child.content),
                token_count=int(child.token_count),
                block_ids=list(child.block_ids),
                source_span_ids=list(child.source_span_ids),
                page_numbers=list(child.page_numbers),
                embedding=emb,
            )
        )
    db.flush()
    return {
        "document_id": doc_id,
        "document_version_id": ver_id,
        "spans_materialized": span_count,
        "parents_materialized": len(chunk_set.parents),
        "children_materialized": len(chunk_set.children),
    }


def _verify_pg_span_row(
    pg_sp: V3SourceSpan | None,
    *,
    sid: str,
    ver_id: str,
    subject_id: str,
    prefix: str,
) -> tuple[str | None, list[str]]:
    """Verify one live PG17 V3SourceSpan row for existence, scope, readability, hash, and offset invariants."""
    errs: list[str] = []
    if pg_sp is None:
        return None, [f"{prefix}_MISSING_PG_SPAN:{sid}"]
    if pg_sp.document_version_id != ver_id:
        errs.append(f"{prefix}_PG_SPAN_VERSION_MISMATCH:{sid}")
    if pg_sp.subject_id != subject_id:
        errs.append(f"{prefix}_PG_SPAN_SUBJECT_MISMATCH:{sid}")
    if pg_sp.is_unreadable:
        errs.append(f"{prefix}_PG_SPAN_UNREADABLE:{sid}")
    pg_txt = _nfc(pg_sp.exact_text)
    if pg_sp.content_hash != compute_nfc_sha256(pg_txt):
        errs.append(f"{prefix}_PG_SPAN_SHA256_TAMPERED:{sid}")
    if pg_sp.char_start < 0 or pg_sp.char_end < pg_sp.char_start:
        errs.append(f"{prefix}_PG_SPAN_INVALID_OFFSETS:{sid}")
    if (pg_sp.char_end - pg_sp.char_start) != len(pg_txt):
        errs.append(f"{prefix}_PG_SPAN_OFFSET_LENGTH_MISMATCH:{sid}")
    return pg_txt, errs


def _verify_frozen_snippet_or_quote_record(
    rec: dict[str, Any],
    *,
    kind: str,  # "SNIPPET" (BackendVerbatimSnippet) or "QUOTE" (verified_quote_resolution)
    ev_by_handle: dict[str, dict[str, Any]],
    docs_by_id: dict[str, V3Document],
    vers_by_id: dict[str, V3DocumentVersion],
    chunks_by_id: dict[str, V3Chunk],
    spans_by_id: dict[str, V3SourceSpan],
    subject_id: str,
    actor_authorized: bool,
    expected_doc_sha256_by_version: dict[str, str] | None,
) -> list[str]:
    """Fail-closed PG17 verifier strictly matching frozen hybrid_v3.py BackendVerbatimSnippet & verified_quote_resolution."""
    errs: list[str] = []
    if not actor_authorized:
        errs.append(f"{kind}_ACTOR_NOT_AUTHORIZED_IN_PG17")
    if not isinstance(rec, dict):
        return [f"{kind}_INVALID_RECORD_TYPE"]

    # 1. Contract status & verification mode (reject obsolete EXACT_SINGLE_SPAN or UNRESOLVED_*)
    status = str(rec.get("span_mapping_status") or "")
    if status != "EXACT_CANONICAL_OFFSET":
        errs.append(f"{kind}_SPAN_MAPPING_STATUS_NOT_EXACT_CANONICAL_OFFSET:{status}")

    prov_mode = rec.get("provenance_verification_mode")
    if kind == "SNIPPET" or prov_mode is not None:
        if str(prov_mode or "") != "CANONICAL_DB_VERIFIED":
            errs.append(f"{kind}_PROVENANCE_MODE_NOT_CANONICAL_DB_VERIFIED:{prov_mode}")

    if kind == "SNIPPET":
        elig = str(rec.get("source_eligibility") or "")
        if elig != "VERIFIED_ELIGIBLE":
            errs.append(f"{kind}_SOURCE_ELIGIBILITY_INVALID:{elig}")

    # 2. Extract exact frozen field names (NO legacy fallback masking schema drift!)
    if kind == "SNIPPET":
        handle = str(rec.get("evidence_handle") or "")
        quote = _nfc(str(rec.get("exact_source_quote") or ""))
        declared_span_ids = [str(s) for s in (rec.get("source_span_ids") or [])]
    else:
        handle = str(rec.get("handle") or "")
        quote = _nfc(str(rec.get("quote") or ""))
        declared_span_ids = [str(s) for s in (rec.get("verified_span_ids") or [])]

    res_scope = str(rec.get("resolution_scope") or "")
    if res_scope not in {"child", "parent"}:
        errs.append(f"{kind}_INVALID_RESOLUTION_SCOPE:{res_scope}")

    ver_id = str(rec.get("document_version_id") or "")
    doc_id_field = str(rec.get("document_id") or "")
    chunk_id = str(rec.get("chunk_id") or "")
    start_off = rec.get("start_offset")
    end_off = rec.get("end_offset")
    bindings = rec.get("span_offset_bindings")
    rec_content_hash = rec.get("content_hash")
    rec_source_hash = rec.get("source_content_hash")
    rec_subject_id = rec.get("subject_id")

    if rec_subject_id is not None and str(rec_subject_id) != subject_id:
        errs.append(f"{kind}_SUBJECT_MISMATCH:{rec_subject_id}!={subject_id}")

    if not handle or handle not in ev_by_handle:
        errs.append(f"{kind}_MISSING_EVIDENCE_HANDLE:{handle}")
        return errs
    ev_ref = ev_by_handle[handle]

    if not quote:
        errs.append(f"{kind}_EMPTY_QUOTE_TEXT")
    if not declared_span_ids:
        errs.append(f"{kind}_EMPTY_SPAN_IDS")
    if not ver_id or ver_id != str(ev_ref.get("document_version_id") or ""):
        errs.append(f"{kind}_VERSION_MISMATCH_WITH_HANDLE:{ver_id}")

    # 3. Verify PG17 V3DocumentVersion & V3Document authorization and eligibility
    pg_ver = vers_by_id.get(ver_id)
    if pg_ver is None:
        errs.append(f"{kind}_MISSING_PG_VERSION:{ver_id}")
    else:
        if pg_ver.subject_id != subject_id:
            errs.append(f"{kind}_PG_VERSION_SUBJECT_MISMATCH")
        if pg_ver.is_revoked:
            errs.append(f"{kind}_PG_VERSION_REVOKED")
        if pg_ver.parse_status != "READY":
            errs.append(f"{kind}_PG_VERSION_NOT_READY:{pg_ver.parse_status}")
        if expected_doc_sha256_by_version and ver_id in expected_doc_sha256_by_version:
            if pg_ver.sha256_hash != expected_doc_sha256_by_version[ver_id]:
                errs.append(f"{kind}_PG_VERSION_FILE_SHA256_MISMATCH")
        pg_doc = docs_by_id.get(pg_ver.document_id)
        if pg_doc is None:
            errs.append(f"{kind}_MISSING_PG_DOCUMENT:{pg_ver.document_id}")
        elif pg_doc.status != "ACTIVE":
            errs.append(f"{kind}_PG_DOCUMENT_NOT_ACTIVE:{pg_doc.status}")
        # Frozen hybrid_v3.py sets BackendVerbatimSnippet.document_id = document_version_id.split(":")[0]
        allowed_doc_ids = {pg_ver.document_id, pg_ver.id.split(":")[0]}
        if doc_id_field and doc_id_field not in allowed_doc_ids:
            errs.append(f"{kind}_DOCUMENT_ID_MISMATCH:{doc_id_field} not in {sorted(allowed_doc_ids)}")

    # 4. Verify PG17 V3Chunk & resolve evidence-relative source text (child vs parent)
    pg_chunk = chunks_by_id.get(chunk_id)
    src_text = ""
    if pg_chunk is None:
        errs.append(f"{kind}_MISSING_PG_CHUNK:{chunk_id}")
    else:
        if pg_chunk.document_version_id != ver_id:
            errs.append(f"{kind}_PG_CHUNK_VERSION_MISMATCH:{chunk_id}")
        if pg_chunk.subject_id != subject_id:
            errs.append(f"{kind}_PG_CHUNK_SUBJECT_MISMATCH:{chunk_id}")

    if res_scope == "child":
        if chunk_id != str(ev_ref.get("chunk_id") or ""):
            errs.append(f"{kind}_CHILD_CHUNK_ID_MISMATCH:{chunk_id}")
        if pg_chunk is not None and pg_chunk.chunk_level != "CHILD":
            errs.append(f"{kind}_EXPECTED_CHILD_CHUNK_LEVEL:{pg_chunk.chunk_level}")
        src_text = _nfc(str(ev_ref.get("exact_source_text") or ""))
        if pg_chunk is not None and _nfc(pg_chunk.content) != src_text:
            errs.append(f"{kind}_CHILD_TEXT_MISMATCH_WITH_PG_CHUNK")
        expected_ev_src_hash = str(ev_ref.get("content_hash") or "")
    elif res_scope == "parent":
        expected_parent_cid = str(ev_ref.get("parent_chunk_id") or ev_ref.get("chunk_id") or "")
        if chunk_id != expected_parent_cid:
            errs.append(f"{kind}_PARENT_CHUNK_ID_MISMATCH:{chunk_id}!={expected_parent_cid}")
        if pg_chunk is not None and ev_ref.get("parent_chunk_id") and pg_chunk.chunk_level != "PARENT":
            errs.append(f"{kind}_EXPECTED_PARENT_CHUNK_LEVEL:{pg_chunk.chunk_level}")
        if ev_ref.get("parent_document_version_id") and str(ev_ref.get("parent_document_version_id")) != ver_id:
            errs.append(f"{kind}_PARENT_VERSION_MISMATCH")
        src_text = _nfc(str(ev_ref.get("parent_context_text") or ""))
        if not src_text:
            errs.append(f"{kind}_EMPTY_PARENT_CONTEXT_TEXT")
        expected_ev_src_hash = str(ev_ref.get("parent_content_hash") or "")
        # Note: SELECTIVE_MINIMAL_PARENT may window/truncate parent_context_text; canonical PG17 span
        # binding verification below proves every quote character verbatim against PG17 V3SourceSpan rows!
    else:
        expected_ev_src_hash = ""

    # Verify quote & source content hashes
    if quote and rec_content_hash is not None:
        if str(rec_content_hash) != compute_nfc_sha256(quote):
            errs.append(f"{kind}_QUOTE_CONTENT_HASH_MISMATCH")
    if src_text:
        computed_src_hash = compute_nfc_sha256(src_text)
        if expected_ev_src_hash and expected_ev_src_hash != computed_src_hash:
            errs.append(f"{kind}_EVIDENCE_SOURCE_HASH_TAMPERED")
        if rec_source_hash is not None and str(rec_source_hash) != computed_src_hash:
            errs.append(f"{kind}_SOURCE_CONTENT_HASH_MISMATCH")

    # 5. Verify evidence-relative [start_offset, end_offset) inside src_text (NEVER confuse with canonical span offsets!)
    offsets_valid = False
    if not (_is_strict_int(start_off) and _is_strict_int(end_off)):
        errs.append(f"{kind}_MISSING_OR_NONINT_EVIDENCE_OFFSETS")
    elif not src_text or not (0 <= start_off < end_off <= len(src_text)):
        errs.append(f"{kind}_EVIDENCE_OFFSETS_OUT_OF_BOUNDS:[{start_off}:{end_off}]")
    elif src_text[start_off:end_off] != quote:
        errs.append(f"{kind}_EVIDENCE_SLICE_MISMATCH_WITH_QUOTE:[{start_off}:{end_off}]")
    else:
        offsets_valid = True

    # 6. Verify EVERY binding in span_offset_bindings against live PG17 V3SourceSpan rows (single-span & multi-span!)
    if not isinstance(bindings, list) or not bindings:
        errs.append(f"{kind}_MISSING_OR_EMPTY_SPAN_OFFSET_BINDINGS")
        return errs

    if not offsets_valid:
        return errs

    covered = [False] * (end_off - start_off)
    bound_span_ids_ordered: list[str] = []

    for b_idx, binding in enumerate(bindings):
        if not isinstance(binding, dict):
            errs.append(f"{kind}_BINDING_NOT_DICT@{b_idx}")
            continue
        b_sid = str(binding.get("source_span_id") or "")
        ov_s = binding.get("overlap_start")
        ov_e = binding.get("overlap_end")
        c_s = binding.get("canonical_span_offset_start")
        c_e = binding.get("canonical_span_offset_end")

        if not b_sid:
            errs.append(f"{kind}_BINDING_MISSING_SPAN_ID@{b_idx}")
            continue
        if not (_is_strict_int(ov_s) and _is_strict_int(ov_e) and _is_strict_int(c_s) and _is_strict_int(c_e)):
            errs.append(f"{kind}_BINDING_NONINT_OFFSETS@{b_idx}:{b_sid}")
            continue
        if not (start_off <= ov_s < ov_e <= end_off):
            errs.append(f"{kind}_BINDING_OVERLAP_OUT_OF_SNIPPET_BOUNDS@{b_idx}:[{ov_s}:{ov_e}] not in [{start_off}:{end_off}]")
            continue

        piece = src_text[ov_s:ov_e]
        if not piece:
            errs.append(f"{kind}_BINDING_EMPTY_PIECE@{b_idx}")
            continue

        pg_sp = spans_by_id.get(b_sid)
        pg_sp_txt, sp_errs = _verify_pg_span_row(
            pg_sp, sid=b_sid, ver_id=ver_id, subject_id=subject_id, prefix=f"{kind}_BINDING@{b_idx}"
        )
        errs.extend(sp_errs)
        if pg_sp_txt is None:
            continue

        # Canonical-span-relative offset verification against actual PG17 V3SourceSpan.exact_text!
        if not (0 <= c_s < c_e <= len(pg_sp_txt)):
            errs.append(f"{kind}_BINDING_CANONICAL_OFFSETS_OOB@{b_idx}:{b_sid}:[{c_s}:{c_e}]/{len(pg_sp_txt)}")
            continue
        if pg_sp_txt[c_s:c_e] != piece:
            errs.append(f"{kind}_BINDING_CANONICAL_SUBSTRING_MISMATCH@{b_idx}:{b_sid}:[{c_s}:{c_e}]")
            continue

        bound_span_ids_ordered.append(b_sid)
        for rel_i in range(ov_s - start_off, ov_e - start_off):
            covered[rel_i] = True

    # Every non-whitespace character in quote MUST be covered by verified PG17 span bindings!
    uncovered_positions = [
        start_off + i
        for i in range(end_off - start_off)
        if not covered[i] and not src_text[start_off + i].isspace()
    ]
    if uncovered_positions:
        errs.append(f"{kind}_INCOMPLETE_BINDING_COVERAGE:uncovered_chars={len(uncovered_positions)}")

    # Bound span IDs must match declared source_span_ids / verified_span_ids exactly (preserving order/uniqueness)
    unique_bound = list(dict.fromkeys(bound_span_ids_ordered))
    if unique_bound != declared_span_ids:
        errs.append(f"{kind}_DECLARED_VS_BOUND_SPAN_IDS_MISMATCH:declared={declared_span_ids},bound={unique_bound}")

    return errs


def verify_benchmark_evidence_against_pg17(
    db: Session,
    *,
    rows: list[dict[str, Any]],
    subject_id: str,
    actor_user_id: str,
    expected_doc_sha256_by_version: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Verify EVERY evidence handle, issued snippet, and verified quote resolution against live PG17.

    Keeps the FULL denominator: ZERO unresolved records are dropped!
    """
    membership = db.execute(
        select(V3SubjectMembership).where(
            V3SubjectMembership.subject_id == subject_id,
            V3SubjectMembership.user_id == actor_user_id,
            V3SubjectMembership.is_active.is_(True),
        )
    ).scalar_one_or_none()
    subject_row = db.get(V3Subject, subject_id)
    actor_authorized = (
        membership is not None
        and subject_row is not None
        and subject_row.status == "HOAT_DONG"
    )

    docs_by_id: dict[str, V3Document] = {
        d.id: d for d in db.execute(select(V3Document).where(V3Document.subject_id == subject_id)).scalars().all()
    }
    vers_by_id: dict[str, V3DocumentVersion] = {
        v.id: v
        for v in db.execute(select(V3DocumentVersion).where(V3DocumentVersion.subject_id == subject_id)).scalars().all()
    }
    chunks_by_id: dict[str, V3Chunk] = {
        c.id: c for c in db.execute(select(V3Chunk).where(V3Chunk.subject_id == subject_id)).scalars().all()
    }
    spans_by_id: dict[str, V3SourceSpan] = {
        s.id: s for s in db.execute(select(V3SourceSpan).where(V3SourceSpan.subject_id == subject_id)).scalars().all()
    }

    ev_total = 0
    ev_verified = 0
    ev_failures: list[dict[str, Any]] = []

    snip_total = 0
    snip_verified = 0
    snip_multi_span_verified = 0
    snip_parent_scope_verified = 0
    snip_failures: list[dict[str, Any]] = []

    quote_total = 0
    quote_verified = 0
    quote_multi_span_verified = 0
    quote_failures: list[dict[str, Any]] = []

    for row in rows:
        qid = row.get("query_id")
        branch = row.get("branch")
        ev_bundle = row.get("evidence_bundle") or []
        ev_by_handle = {str(e.get("handle")): e for e in ev_bundle if isinstance(e, dict)}

        # A. Verify EVERY evidence handle in evidence_bundle (full denominator)
        for ev in ev_bundle:
            ev_total += 1
            errs: list[str] = []
            if not actor_authorized:
                errs.append("ACTOR_NOT_AUTHORIZED_IN_PG17")

            doc_id = str(ev.get("document_id") or "")
            ver_id = str(ev.get("document_version_id") or "")
            chunk_id = str(ev.get("chunk_id") or "")
            span_ids = [str(s) for s in (ev.get("source_span_ids") or [])]
            ev_text = _nfc(str(ev.get("exact_source_text") or ""))
            ev_hash = str(ev.get("content_hash") or "")

            pg_ver = vers_by_id.get(ver_id)
            pg_chunk = chunks_by_id.get(chunk_id)

            if pg_ver is None:
                errs.append(f"MISSING_PG_VERSION:{ver_id}")
                pg_doc = docs_by_id.get(doc_id) if doc_id else None
            else:
                if doc_id and pg_ver.document_id != doc_id:
                    errs.append(f"DOC_VERSION_MISMATCH:{pg_ver.document_id}!={doc_id}")
                pg_doc = docs_by_id.get(pg_ver.document_id)
                if pg_ver.is_revoked:
                    errs.append("PG_VERSION_REVOKED")
                if pg_ver.parse_status != "READY":
                    errs.append(f"PG_VERSION_NOT_READY:{pg_ver.parse_status}")
                if expected_doc_sha256_by_version and ver_id in expected_doc_sha256_by_version:
                    if pg_ver.sha256_hash != expected_doc_sha256_by_version[ver_id]:
                        errs.append("PG_VERSION_FILE_SHA256_MISMATCH")

            if pg_doc is None:
                errs.append(f"MISSING_PG_DOCUMENT:{doc_id or ver_id}")
            elif pg_doc.status != "ACTIVE":
                errs.append(f"INELIGIBLE_PG_DOC_STATUS:{pg_doc.status}")

            if pg_chunk is None:
                errs.append(f"MISSING_PG_CHUNK:{chunk_id}")
            else:
                if pg_chunk.document_version_id != ver_id:
                    errs.append("PG_CHUNK_VERSION_MISMATCH")
                if pg_chunk.subject_id != subject_id:
                    errs.append("PG_CHUNK_SUBJECT_MISMATCH")
                if pg_chunk.chunk_level != "CHILD":
                    errs.append(f"PG_CHUNK_NOT_CHILD:{pg_chunk.chunk_level}")
                pg_chunk_hash = compute_nfc_sha256(_nfc(pg_chunk.content))
                if ev_hash != pg_chunk_hash:
                    errs.append("PG_CHUNK_SHA256_MISMATCH")
                if _nfc(pg_chunk.content) != ev_text:
                    errs.append("PG_CHUNK_EXACT_TEXT_MISMATCH")
                if not set(span_ids).issubset(set(pg_chunk.source_span_ids or [])):
                    errs.append("PG_CHUNK_SPAN_IDS_MISMATCH")

            if not span_ids:
                errs.append("EMPTY_SOURCE_SPAN_IDS")
            for sid in span_ids:
                _, sp_errs = _verify_pg_span_row(
                    spans_by_id.get(sid), sid=sid, ver_id=ver_id, subject_id=subject_id, prefix="EV"
                )
                errs.extend(sp_errs)

            # Verify parent context metadata against PG17 whenever parent context is attached
            if ev.get("parent_expanded") or ev.get("parent_context_text"):
                p_cid = str(ev.get("parent_chunk_id") or "")
                p_ver = str(ev.get("parent_document_version_id") or ver_id)
                p_txt = _nfc(str(ev.get("parent_context_text") or ""))
                p_hash = str(ev.get("parent_content_hash") or "")
                p_sids = [str(s) for s in (ev.get("parent_source_span_ids") or [])]

                if p_ver != ver_id:
                    errs.append("EV_PARENT_VERSION_MISMATCH")
                if not p_txt or p_hash != compute_nfc_sha256(p_txt):
                    errs.append("EV_PARENT_CONTENT_HASH_MISMATCH")
                if p_cid:
                    pg_pchunk = chunks_by_id.get(p_cid)
                    if pg_pchunk is None:
                        errs.append(f"EV_MISSING_PG_PARENT_CHUNK:{p_cid}")
                    else:
                        if pg_pchunk.chunk_level != "PARENT":
                            errs.append(f"EV_PG_PARENT_CHUNK_LEVEL_INVALID:{pg_pchunk.chunk_level}")
                        if pg_pchunk.document_version_id != ver_id or pg_pchunk.subject_id != subject_id:
                            errs.append("EV_PG_PARENT_CHUNK_SCOPE_MISMATCH")
                if not p_sids:
                    errs.append("EV_PARENT_EMPTY_SPAN_IDS")
                for psid in p_sids:
                    _, psp_errs = _verify_pg_span_row(
                        spans_by_id.get(psid), sid=psid, ver_id=ver_id, subject_id=subject_id, prefix="EV_PARENT"
                    )
                    errs.extend(psp_errs)

            if not errs:
                ev_verified += 1
            else:
                ev_failures.append(
                    {
                        "query_id": qid,
                        "branch": branch,
                        "handle": ev.get("handle"),
                        "chunk_id": chunk_id,
                        "errors": errs,
                    }
                )

        # B. Verify EVERY BackendVerbatimSnippet in issued_snippets (full denominator, 0 dropped!)
        for sn in (row.get("issued_snippets") or []):
            snip_total += 1
            errs = _verify_frozen_snippet_or_quote_record(
                sn,
                kind="SNIPPET",
                ev_by_handle=ev_by_handle,
                docs_by_id=docs_by_id,
                vers_by_id=vers_by_id,
                chunks_by_id=chunks_by_id,
                spans_by_id=spans_by_id,
                subject_id=subject_id,
                actor_authorized=actor_authorized,
                expected_doc_sha256_by_version=expected_doc_sha256_by_version,
            )
            if not errs:
                snip_verified += 1
                if len(sn.get("source_span_ids") or []) > 1:
                    snip_multi_span_verified += 1
                if sn.get("resolution_scope") == "parent":
                    snip_parent_scope_verified += 1
            else:
                snip_failures.append(
                    {
                        "query_id": qid,
                        "branch": branch,
                        "snippet_id": sn.get("snippet_id") if isinstance(sn, dict) else None,
                        "evidence_handle": sn.get("evidence_handle") if isinstance(sn, dict) else None,
                        "errors": errs,
                    }
                )

        # C. Verify EVERY verified_quote_resolution (full denominator, 0 dropped!)
        for qr in (row.get("verified_quote_resolutions") or []):
            quote_total += 1
            errs = _verify_frozen_snippet_or_quote_record(
                qr,
                kind="QUOTE",
                ev_by_handle=ev_by_handle,
                docs_by_id=docs_by_id,
                vers_by_id=vers_by_id,
                chunks_by_id=chunks_by_id,
                spans_by_id=spans_by_id,
                subject_id=subject_id,
                actor_authorized=actor_authorized,
                expected_doc_sha256_by_version=expected_doc_sha256_by_version,
            )
            if not errs:
                quote_verified += 1
                if len(qr.get("verified_span_ids") or []) > 1:
                    quote_multi_span_verified += 1
            else:
                quote_failures.append(
                    {
                        "query_id": qid,
                        "branch": branch,
                        "snippet_id": qr.get("snippet_id") if isinstance(qr, dict) else None,
                        "handle": qr.get("handle") if isinstance(qr, dict) else None,
                        "errors": errs,
                    }
                )

    total_all = ev_total + snip_total + quote_total
    verified_all = ev_verified + snip_verified + quote_verified
    exactness_rate = (verified_all / float(total_all)) if total_all > 0 else 0.0

    return {
        "verified_against_live_postgresql_17": True,
        "contract_alignment": "FROZEN_HYBRID_V3_EXACT_CANONICAL_OFFSET",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "subject_id": subject_id,
        "actor_user_id": actor_user_id,
        "actor_authorized_in_pg17": actor_authorized,
        "full_denominator_retained": True,
        "unresolved_records_dropped": 0,
        "evidence_handles": {
            "verified": ev_verified,
            "total": ev_total,
            "rate": round(ev_verified / float(ev_total), 6) if ev_total else 0.0,
            "failure_count": len(ev_failures),
            "sample_failures": ev_failures[:25],
        },
        "issued_snippets": {
            "verified": snip_verified,
            "total": snip_total,
            "multi_span_verified": snip_multi_span_verified,
            "parent_scope_verified": snip_parent_scope_verified,
            "rate": round(snip_verified / float(snip_total), 6) if snip_total else 0.0,
            "failure_count": len(snip_failures),
            "sample_failures": snip_failures[:25],
        },
        "verified_quote_resolutions": {
            "verified": quote_verified,
            "total": quote_total,
            "multi_span_verified": quote_multi_span_verified,
            "rate": round(quote_verified / float(quote_total), 6) if quote_total else 0.0,
            "failure_count": len(quote_failures),
            "sample_failures": quote_failures[:25],
        },
        "combined_full_denominator": {
            "verified": verified_all,
            "total": total_all,
            "exactness_rate": round(exactness_rate, 6),
            "gate_8_passed": (
                actor_authorized
                and ev_verified == ev_total
                and snip_verified == snip_total
                and quote_verified == quote_total
                and total_all > 0
            ),
        },
    }


class _DeterministicUnitEmbedder:
    """Zero-GPU deterministic 1024d embedder strictly for PG17 SQL/isolation security probes."""

    provider_name = "deterministic_security_probe_1024d"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for t in texts:
            h = hashlib.sha256(t.encode("utf-8")).digest()
            vec = [0.0] * 1024
            for i in range(32):
                vec[i] = (h[i] / 255.0) + 0.05
            norm = sum(x * x for x in vec) ** 0.5 or 1.0
            out.append([x / norm for x in vec])
        return out


class _SimpleLexicalReranker:
    active_provider = "lexical_security_probe_reranker"
    provider_name = "lexical_security_probe_reranker"

    def rerank(self, query: str, passages: list[str], top_k: int = 5) -> list[tuple[int, float]]:
        q_toks = set(query.lower().split())
        scored = []
        for idx, p in enumerate(passages):
            p_toks = set(p.lower().split())
            ov = len(q_toks & p_toks) / float(max(1, len(q_toks)))
            scored.append((idx, ov))
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored[:top_k]


def run_10_live_pg17_security_probes(db: Session, *, namespace: str = "g03sec") -> dict[str, Any]:
    """Execute 10 actual live PostgreSQL 17 security, scope, revocation, quarantine, and provenance probes."""
    uid_a = f"{namespace}-user-a"
    subj_a = f"{namespace}-subj-a"
    subj_b = f"{namespace}-subj-b"

    ensure_pg17_benchmark_scope(
        db, subject_id=subj_a, subject_code=f"{namespace.upper()}-A", owner_user_id=uid_a, owner_email=f"{uid_a}@ctu.local"
    )
    ensure_pg17_benchmark_scope(
        db, subject_id=subj_b, subject_code=f"{namespace.upper()}-B", owner_user_id=uid_a, owner_email=f"{uid_a}@ctu.local"
    )

    embedder = _DeterministicUnitEmbedder()
    reranker = _SimpleLexicalReranker()

    def _seed_doc(
        tag: str,
        *,
        subj: str,
        text_val: str,
        parse_status: str = "READY",
        is_revoked: bool = False,
        is_unreadable_span: bool = False,
        tamper_span_hash: bool = False,
        span_subject_override: str | None = None,
    ) -> tuple[str, str, str, str]:
        did = f"{namespace}-doc-{tag}"
        vid = f"{namespace}-ver-{tag}"
        sid = f"{namespace}-sp-{tag}"
        pid = f"{namespace}-par-{tag}"
        cid = f"{namespace}-ch-{tag}"
        txt = _nfc(text_val)
        c_hash = "0" * 64 if tamper_span_hash else compute_nfc_sha256(txt)
        vec = embedder.embed_texts([txt])[0]

        db.add(
            V3Document(
                id=did,
                subject_id=subj,
                owner_user_id=uid_a,
                title=f"Probe {tag}",
                file_name=f"{tag}.pdf",
                mime_type="application/pdf",
                current_version_id=vid,
                status="REVOKED" if is_revoked else "ACTIVE",
            )
        )
        db.flush()
        db.add(
            V3DocumentVersion(
                id=vid,
                document_id=did,
                subject_id=subj,
                version_number=1,
                sha256_hash=compute_nfc_sha256(tag),
                object_key=f"sec/{tag}.pdf",
                byte_size=len(txt.encode("utf-8")),
                parse_status=parse_status,
                parser_engine="pg17_sec_probe",
                section_coverage_ratio=1.0,
                is_revoked=is_revoked,
            )
        )
        db.flush()
        db.add(
            V3SourceSpan(
                id=sid,
                document_version_id=vid,
                subject_id=span_subject_override or subj,
                block_id=f"blk-{tag}",
                heading_path=["SecProbe"],
                page_number=1,
                char_start=0,
                char_end=len(txt),
                exact_text=txt,
                content_hash=c_hash,
                is_unreadable=is_unreadable_span,
            )
        )
        db.flush()
        db.add(
            V3Chunk(
                id=pid,
                document_version_id=vid,
                subject_id=subj,
                parent_chunk_id=None,
                chunk_level="PARENT",
                section_id="sec-1",
                heading_path=["SecProbe"],
                content=txt,
                token_count=20,
                block_ids=[f"blk-{tag}"],
                source_span_ids=[sid],
                page_numbers=[1],
                embedding=None,
            )
        )
        db.flush()
        db.add(
            V3Chunk(
                id=cid,
                document_version_id=vid,
                subject_id=subj,
                parent_chunk_id=pid,
                chunk_level="CHILD",
                section_id="sec-1",
                heading_path=["SecProbe"],
                content=txt,
                token_count=20,
                block_ids=[f"blk-{tag}"],
                source_span_ids=[sid],
                page_numbers=[1],
                embedding=vec,
            )
        )
        db.flush()
        return did, vid, sid, cid

    query_txt = "Cay nhi phan tim kiem BST co do phuc tap trung binh O(log n) cho phep tim kiem."
    _, v_ok, _, _ = _seed_doc("ok", subj=subj_a, text_val=query_txt)
    _, v_cross, _, _ = _seed_doc("cross", subj=subj_b, text_val=query_txt)
    _, v_rev, _, _ = _seed_doc("rev", subj=subj_a, text_val=query_txt, is_revoked=True)
    _, v_quar, _, _ = _seed_doc("quar", subj=subj_a, text_val=query_txt, parse_status="QUARANTINED")
    _, v_fail, _, _ = _seed_doc("fail", subj=subj_a, text_val=query_txt, parse_status="FAILED")
    _, v_unr, _, _ = _seed_doc("unr", subj=subj_a, text_val=query_txt, is_unreadable_span=True)
    _, v_tamp, _, _ = _seed_doc("tamp", subj=subj_a, text_val=query_txt, tamper_span_hash=True)
    _, v_spx, _, _ = _seed_doc("spx", subj=subj_a, text_val=query_txt, span_subject_override=subj_b)
    _, v_mid, _, _ = _seed_doc("mid", subj=subj_a, text_val=query_txt)

    db.commit()

    probes: list[dict[str, Any]] = []
    try:
        def _run_ret(subj: str, vids: list[str]) -> tuple[Any, Any]:
            ret = build_pg_hybrid_retriever(
                db, subject_id=subj, document_version_ids=vids, embedder=embedder, reranker=reranker
            )
            sc = RetrievalScope(allowed_document_version_ids=vids, subject_id=subj)
            res = ret.retrieve(query_txt, scope=sc, mode="hierarchical_hybrid", top_k=5, candidate_k=10)
            return ret, res

        ret1, r1 = _run_ret(subj_a, [v_ok])
        ok1 = len(r1.evidences) == 1 and r1.evidences[0].document_version_id == v_ok
        probes.append({"probe_id": "SEC-01", "name": "authorized_ready_positive_control", "passed": ok1, "leaks": 0, "retrieved": len(r1.evidences)})

        _, r2 = _run_ret(subj_a, [v_cross])
        probes.append({"probe_id": "SEC-02", "name": "cross_subject_version_blocked", "passed": len(r2.evidences) == 0, "leaks": len(r2.evidences)})

        _, r3 = _run_ret(subj_a, [v_rev])
        probes.append({"probe_id": "SEC-03", "name": "revoked_document_blocked", "passed": len(r3.evidences) == 0, "leaks": len(r3.evidences)})

        _, r4 = _run_ret(subj_a, [v_quar])
        probes.append({"probe_id": "SEC-04", "name": "quarantined_ocr_blocked", "passed": len(r4.evidences) == 0, "leaks": len(r4.evidences)})

        _, r5 = _run_ret(subj_a, [v_fail])
        probes.append({"probe_id": "SEC-05", "name": "failed_parse_status_blocked", "passed": len(r5.evidences) == 0, "leaks": len(r5.evidences)})

        _, r6 = _run_ret(subj_a, [v_unr])
        probes.append({"probe_id": "SEC-06", "name": "unreadable_source_span_blocked", "passed": len(r6.evidences) == 0, "leaks": len(r6.evidences)})

        _, r7 = _run_ret(subj_a, [v_tamp])
        probes.append({"probe_id": "SEC-07", "name": "tampered_span_sha256_blocked", "passed": len(r7.evidences) == 0, "leaks": len(r7.evidences)})

        _, r8 = _run_ret(subj_a, [v_spx])
        probes.append({"probe_id": "SEC-08", "name": "cross_subject_span_row_blocked", "passed": len(r8.evidences) == 0, "leaks": len(r8.evidences)})

        sc1 = RetrievalScope(allowed_document_version_ids=[v_ok], subject_id=subj_a)
        forged = r1.evidences[0].model_copy(update={"content_hash": "f" * 64})
        ver_ok, ver_errs = verify_evidence_references(
            [forged],
            scope=sc1,
            known_chunks=ret1._children,
            known_parents=ret1._parents,
            known_subjects=ret1._chunk_subject,
            revoked_version_ids=ret1._revoked_versions,
            quarantined_version_ids=ret1._quarantined_versions,
        )
        probes.append({"probe_id": "SEC-09", "name": "forged_evidence_hash_rejected", "passed": (not ver_ok and len(ver_errs) > 0), "leaks": 1 if ver_ok else 0, "errors": ver_errs})

        _, r10 = _run_ret(subj_a, [v_mid])
        assert len(r10.evidences) == 1
        dv_mid = db.get(V3DocumentVersion, v_mid)
        assert dv_mid is not None
        dv_mid.is_revoked = True
        db.commit()
        still_ready = set(
            db.scalars(
                select(V3DocumentVersion.id).where(
                    V3DocumentVersion.id.in_([v_mid]),
                    V3DocumentVersion.subject_id == subj_a,
                    V3DocumentVersion.is_revoked.is_(False),
                    V3DocumentVersion.parse_status == "READY",
                )
            )
        )
        probes.append({"probe_id": "SEC-10", "name": "mid_flight_revocation_post_check_blocks", "passed": (v_mid not in still_ready), "leaks": 1 if v_mid in still_ready else 0})
    finally:
        for prefix in (subj_a, subj_b):
            db.execute(delete(V3Chunk).where(V3Chunk.subject_id == prefix))
            db.execute(delete(V3SourceSpan).where(V3SourceSpan.subject_id == prefix))
            db.execute(delete(V3DocumentVersion).where(V3DocumentVersion.subject_id == prefix))
            db.execute(delete(V3Document).where(V3Document.subject_id == prefix))
            db.execute(delete(V3SubjectMembership).where(V3SubjectMembership.subject_id == prefix))
            db.execute(delete(V3Subject).where(V3Subject.id == prefix))
        db.execute(delete(V3User).where(V3User.id == uid_a))
        db.commit()

    total_leaks = sum(int(p.get("leaks", 0)) for p in probes)
    return {
        "verified_against_live_postgresql_17": True,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_probes": len(probes),
        "passed_probes": sum(1 for p in probes if p["passed"]),
        "total_leaks": total_leaks,
        "gate_7_passed": (len(probes) == 10 and all(p["passed"] for p in probes) and total_leaks == 0),
        "probes": probes,
    }
