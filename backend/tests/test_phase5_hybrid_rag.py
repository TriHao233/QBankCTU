"""Phase 5 Advanced Hybrid RAG tests: Parent-Child, Okapi BM25, RRF, Scope, CRAG & Ablation."""
from __future__ import annotations

import pytest

from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.models import DocumentUnit, ParsedDocument, ParseContext
from modules.documents.ingest.parsers.common import make_block
from modules.rag.bm25 import OkapiBM25Index
from modules.rag.corrective import CorrectiveEvidenceRetriever
from modules.rag.eval_metrics import LabeledRetrievalQuery, run_retrieval_ablation
from modules.rag.hybrid_v3 import (
    HybridRAGRetriever,
    RetrievalScope,
    reciprocal_rank_fusion,
)
from modules.rag.parent_child import build_parent_child_chunks


def _build_sample_pdf_canonical(doc_id: str = "doc-phy-1", ver_id: str = "ver-phy-1"):
    ctx = ParseContext(
        document_id=doc_id,
        source_file_name="thermodynamics.pdf",
        source_uri="/uploads/thermodynamics.pdf",
        mime_type="application/pdf",
        document_type="pdf",
    )
    h1 = make_block(
        ctx,
        location_key="p1:0",
        index=0,
        block_type="heading",
        content="Chương 1: Nhiệt động lực học",
        source_location={"page": 1},
        page_number=1,
        extractor="pypdf",
        extraction_method="pypdf_text",
        structured_content={"heading_level": 1},
    )
    p1 = make_block(
        ctx,
        location_key="p1:1",
        index=1,
        block_type="prose",
        content="Nguyên lý thứ nhất nhiệt động lực học phát biểu rằng độ biến thiên nội năng bằng tổng công và nhiệt lượng trao đổi.",
        source_location={"page": 1},
        page_number=1,
        extractor="pypdf",
        extraction_method="pypdf_text",
    )
    # Continuation of same section on page 2 (must NOT mechanically flush!)
    p2 = make_block(
        ctx,
        location_key="p2:0",
        index=2,
        block_type="prose",
        content="Trong hệ kín không trao đổi vật chất với môi trường ngoài, năng lượng toàn phần luôn được bảo toàn theo thời gian.",
        source_location={"page": 2},
        page_number=2,
        extractor="pypdf",
        extraction_method="pypdf_text",
    )
    f_intro = make_block(
        ctx,
        location_key="p2:1",
        index=3,
        block_type="prose",
        content="Phương trình trạng thái khí lý tưởng được viết như sau:",
        source_location={"page": 2},
        page_number=2,
        extractor="pypdf",
        extraction_method="pypdf_text",
    )
    f_block = make_block(
        ctx,
        location_key="p2:2",
        index=4,
        block_type="formula",
        content="P * V = n * R * T",
        source_location={"page": 2},
        page_number=2,
        extractor="pypdf",
        extraction_method="pypdf_text",
    )
    f_cond = make_block(
        ctx,
        location_key="p2:3",
        index=5,
        block_type="prose",
        content="Trong đó P là áp suất (Pa), V là thể tích (m3), n là số mol, R = 8.314 J/(mol.K), và T là nhiệt độ tuyệt đối (K).",
        source_location={"page": 2},
        page_number=2,
        extractor="pypdf",
        extraction_method="pypdf_text",
    )
    h2 = make_block(
        ctx,
        location_key="p3:0",
        index=6,
        block_type="heading",
        content="Chương 2: Entropy và Chu trình Carnot",
        source_location={"page": 3},
        page_number=3,
        extractor="pypdf",
        extraction_method="pypdf_text",
        structured_content={"heading_level": 1},
    )
    p3 = make_block(
        ctx,
        location_key="p3:1",
        index=7,
        block_type="prose",
        content="Hiệu suất cực đại của chu trình Carnot thuận nghịch chỉ phụ thuộc vào nhiệt độ nguồn nóng T1 và nguồn lạnh T2, bằng 1 - T2/T1.",
        source_location={"page": 3},
        page_number=3,
        extractor="pypdf",
        extraction_method="pypdf_text",
    )
    parsed = ParsedDocument(
        document_id=doc_id,
        document_type="pdf",
        source_file_name="thermodynamics.pdf",
        source_uri="/uploads/thermodynamics.pdf",
        units=[
            DocumentUnit(unit_number=1, page_number=1, raw_text=p1.content, content_blocks=[h1, p1]),
            DocumentUnit(unit_number=2, page_number=2, raw_text=p2.content, content_blocks=[p2, f_intro, f_block, f_cond]),
            DocumentUnit(unit_number=3, page_number=3, raw_text=p3.content, content_blocks=[h2, p3]),
        ],
    )
    return build_canonical_document(parsed, document_version_id=ver_id)


def test_parent_child_chunking_preserves_formula_conditions_and_cross_page_prose():
    doc = _build_sample_pdf_canonical()
    chunk_set = build_parent_child_chunks(doc, child_target_tokens=300, child_max_tokens=500)

    assert len(chunk_set.parents) >= 2
    assert len(chunk_set.children) >= 2
    # Page 1 + Page 2 prose in Chương 1 flows across page boundary without mechanical page flush
    assert any(set(c.page_numbers) >= {1, 2} for c in chunk_set.children)
    # Formula P * V = n * R * T stays bound with its condition "Trong đó P là áp suất"
    formula_chunks = [c for c in chunk_set.children if "P * V = n * R * T" in c.content]
    assert len(formula_chunks) == 1
    assert "R = 8.314" in formula_chunks[0].content
    assert formula_chunks[0].metadata["protected_unit"] is True
    # Every chunk has version & span provenance
    for c in chunk_set.children:
        assert c.document_version_id == "ver-phy-1"
        assert c.source_span_ids
        assert len(c.content_hash) == 64


def test_okapi_bm25_vietnamese_diacritics_and_folded_fallback():
    bm25 = OkapiBM25Index(k1=1.5, b=0.75)
    bm25.add_documents(
        [
            ("c1", "Định lý bảo toàn năng lượng trong nhiệt động lực học.", {"subject": "phy"}),
            ("c2", "Độ co giãn của cầu theo giá trong kinh tế vi mô.", {"subject": "econ"}),
            ("c3", "Chu trình Carnot thuận nghịch đạt hiệu suất cực đại.", {"subject": "phy"}),
        ]
    )
    # Accented Vietnamese query
    hits = bm25.search("Định lý năng lượng", top_k=2)
    assert hits[0]["id"] == "c1"
    # Unaccented Vietnamese query with 'd' matching 'đ'
    hits_folded = bm25.search("dinh ly bao toan nang luong", top_k=2)
    assert hits_folded[0]["id"] == "c1"
    # Scope filter restricts results
    scoped = bm25.search("Định lý năng lượng", top_k=5, filters={"subject": "econ"})
    assert scoped == []


def test_exact_rrf_formula():
    ranked = reciprocal_rank_fusion([["A", "B", "C"], ["B", "A"]], k=60)
    score_map = dict(ranked)
    assert score_map["A"] == pytest.approx(1 / 61 + 1 / 62, rel=1e-6)
    assert score_map["B"] == pytest.approx(1 / 62 + 1 / 61, rel=1e-6)
    assert score_map["C"] == pytest.approx(1 / 63, rel=1e-6)


def test_hybrid_retriever_scope_isolation_and_server_side_evidence_handles():
    doc_phy = _build_sample_pdf_canonical("doc-phy-1", "ver-phy-1")
    doc_other = _build_sample_pdf_canonical("doc-secret-2", "ver-secret-2")
    cs_phy = build_parent_child_chunks(doc_phy)
    cs_other = build_parent_child_chunks(doc_other)

    retriever = HybridRAGRetriever()
    retriever.index_chunk_set(cs_phy, subject_id="subj-phy")
    retriever.index_chunk_set(cs_other, subject_id="subj-secret")

    scope = RetrievalScope(allowed_document_version_ids=["ver-phy-1"], subject_id="subj-phy")
    res = retriever.retrieve("Hiệu suất chu trình Carnot T1 T2", scope=scope, mode="hierarchical_hybrid", top_k=3)

    assert len(res.evidences) >= 1
    assert res.evidences[0].handle == "E1"
    assert "Carnot" in res.evidences[0].exact_source_text
    # Zero cross-document or cross-subject leakage!
    assert all(ev.document_version_id == "ver-phy-1" for ev in res.evidences)
    assert all(ev.content_hash and ev.source_span_ids for ev in res.evidences)
    assert res.total_context_tokens <= res.context_budget_tokens


def test_corrective_retrieval_distinguishes_sufficient_insufficient_contradictory():
    doc = _build_sample_pdf_canonical()
    retriever = HybridRAGRetriever()
    retriever.index_chunk_set(build_parent_child_chunks(doc), subject_id="subj-phy")
    crag = CorrectiveEvidenceRetriever(retriever, max_loops=2)
    scope = RetrievalScope(allowed_document_version_ids=["ver-phy-1"], subject_id="subj-phy")

    # 1. Grounded supported claim -> SUFFICIENT
    ok = crag.retrieve_with_correction(
        "Hiệu suất cực đại chu trình Carnot phụ thuộc nhiệt độ nguồn nóng T1 và nguồn lạnh T2",
        scope=scope,
    )
    assert ok.status == "SUFFICIENT"
    assert ok.loops_executed <= 2

    # 2. Completely absent topic -> INSUFFICIENT (NEVER CONTRADICTORY!)
    absent = crag.retrieve_with_correction(
        "Chính sách thuế xuất khẩu thủy sản vùng đồng bằng sông Cửu Long năm 2030",
        scope=scope,
    )
    assert absent.status in {"INSUFFICIENT", "UNRESOLVED"}
    assert absent.status != "CONTRADICTORY"
    assert absent.loops_executed <= 2

    # 3. Direct numeric/polarity contradiction -> CONTRADICTORY
    wrong = crag.retrieve_with_correction(
        "Trong đó P là áp suất (Pa), V là thể tích (m3), hằng số khí R = 99.5 J/(mol.K)",
        scope=scope,
    )
    assert wrong.status == "CONTRADICTORY"
    assert wrong.contradiction_notes


def test_six_mode_retrieval_ablation_metrics():
    doc = _build_sample_pdf_canonical()
    retriever = HybridRAGRetriever()
    retriever.index_chunk_set(build_parent_child_chunks(doc), subject_id="subj-phy")
    scope = RetrievalScope(allowed_document_version_ids=["ver-phy-1"], subject_id="subj-phy")

    carnot_span = next(s.span_id for s in doc.source_spans if "Hiệu suất cực đại của chu trình Carnot" in s.exact_text)
    ideal_gas_span = next(s.span_id for s in doc.source_spans if "P * V = n * R * T" in s.exact_text)

    queries = [
        LabeledRetrievalQuery(query_id="q1", query="Hiệu suất chu trình Carnot T1 T2", relevant_span_ids=[carnot_span], scope=scope),
        LabeledRetrievalQuery(query_id="q2", query="Phương trình trạng thái khí lý tưởng áp suất thể tích", relevant_span_ids=[ideal_gas_span], scope=scope),
    ]
    rows = run_retrieval_ablation(retriever, queries, k=3)
    assert len(rows) == 6
    modes = [r.mode for r in rows]
    assert modes == [
        "dense_only",
        "bm25_only",
        "hybrid_rrf",
        "hybrid_rerank",
        "hierarchical_hybrid",
        "hierarchical_hybrid_crag",
    ]
    for r in rows:
        assert 0.0 <= r.recall_at_k <= 1.0
        assert 0.0 <= r.mrr <= 1.0
        assert 0.0 <= r.ndcg_at_k <= 1.0
        assert 0.0 <= r.evidence_recall <= 1.0
    # Hybrid hierarchical + CRAG must achieve strong recall on these exact queries
    assert rows[-1].evidence_recall == 1.0
