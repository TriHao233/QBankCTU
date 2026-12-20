"""Phase 4 Knowledge Intelligence tests: Global Knowledge Map & Advisory CLO Alignment."""
from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.models import DocumentUnit, ParsedDocument, ParseContext
from modules.documents.ingest.parsers.common import make_block
from modules.documents.ingest.parsers.markdown import MarkdownParser
from modules.knowledge import (
    ALL_KNOWLEDGE_TYPES,
    KnowledgeUnit,
    OfficialCLO,
    build_global_knowledge_map,
)


def test_global_knowledge_map_traverses_all_sections_non_it_domain(tmp_path: Path):
    """Global Knowledge Map must cover ALL 12 chapters of an Economics/Agriculture document
    (eliminating the AS-IS Top-8 retrieval blind spot and zero IT domain hardcoding)."""
    sections_md = []
    for i in range(1, 13):
        sections_md.append(
            f"# Chương {i}: Kinh tế nông nghiệp ĐBSCL phần {i}\n\n"
            f"Chuỗi giá trị lúa gạo phần {i} được định nghĩa là tập hợp các khâu từ sản xuất đến xuất khẩu.\n\n"
            f"Ví dụ: hợp tác xã tại Cần Thơ áp dụng quy trình 3 bước giảm phát thải cho vụ đông xuân phần {i}.\n"
        )
    md_path = tmp_path / "agri_econ.md"
    md_path.write_text("\n".join(sections_md), encoding="utf-8")

    parsed = MarkdownParser().parse(
        md_path,
        ParseContext(
            document_id="doc-agri-1",
            source_file_name="agri_econ.md",
            source_uri=str(md_path),
            mime_type="text/markdown",
            document_type="md",
        ),
    )
    canonical = build_canonical_document(parsed, document_version_id="ver-agri-1")

    official_clos = [
        OfficialCLO(
            clo_id="clo-01",
            clo_code="CLO1",
            description="Phân tích chuỗi giá trị lúa gạo và quy trình giảm phát thải tại ĐBSCL",
            bloom_target_min=2,
            bloom_target_max=4,
            keywords=["chuỗi giá trị", "lúa gạo", "giảm phát thải", "cần thơ"],
        ),
        OfficialCLO(
            clo_id="clo-02",
            clo_code="CLO2",
            description="Đánh giá chính sách tín dụng thương mại quốc tế",
            bloom_target_min=4,
            bloom_target_max=5,
            keywords=["tín dụng", "thuế quan", "tỷ giá"],
        ),
    ]

    gkm = build_global_knowledge_map(canonical, official_clos=official_clos)

    # All 12 chapters covered (100% section coverage, no Top-8 cutoff!)
    assert gkm.section_coverage_ratio == 1.0
    assert len(gkm.knowledge_units) == 24  # 2 prose blocks per chapter * 12 chapters
    chapters_hit = {ku.heading_path[0] for ku in gkm.knowledge_units if ku.heading_path}
    assert len(chapters_hit) == 12

    # Every KU cites a real span in canonical document and has advisory LO with is_official=False
    valid_spans = set(canonical.span_map().keys())
    for ku in gkm.knowledge_units:
        assert ku.knowledge_type in ALL_KNOWLEDGE_TYPES
        assert all(sid in valid_spans for sid in ku.source_span_ids)
        assert ku.learning_objectives
        assert all(lo.is_official is False for lo in ku.learning_objectives)
        for proposal in ku.associated_clos:
            assert proposal.official_clo_id in {"clo-01", "clo-02"}
            assert proposal.role == "PROPOSED_CLO"
            assert proposal.approved_by_lecturer is False
            assert proposal.rationale
            assert proposal.evidence_span_ids


def test_knowledge_unit_rejects_missing_source_spans():
    """Knowledge Units without grounded source spans must fail validation."""
    with pytest.raises(ValidationError):
        KnowledgeUnit(
            knowledge_unit_id="ku-bad",
            document_version_id="ver-1",
            section_id="sec-1",
            knowledge_type="DEFINITION",
            concept="Hallucinated Concept",
            source_span_ids=[],
        )


def test_unreadable_blocks_are_skipped_not_fabricated():
    """Unreadable blocks must be skipped by Global Knowledge Map, never guessed."""
    ctx = ParseContext(
        document_id="doc-mixed",
        source_file_name="mixed.pdf",
        source_uri="/uploads/mixed.pdf",
        mime_type="application/pdf",
        document_type="pdf",
    )
    ok_block = make_block(
        ctx,
        location_key="p1",
        index=0,
        block_type="formula",
        content="PV = nRT",
        source_location={"page": 1},
        page_number=1,
        extractor="docling",
        extraction_method="docling_ocr",
    )
    bad_block = make_block(
        ctx,
        location_key="p2",
        index=0,
        block_type="prose",
        content="",
        source_location={"page": 2},
        page_number=2,
        extractor="docling",
        extraction_method="docling_ocr",
        validation_status="failed",
        confidence=0.1,
    )
    parsed = ParsedDocument(
        document_id="doc-mixed",
        document_type="pdf",
        source_file_name="mixed.pdf",
        source_uri="/uploads/mixed.pdf",
        units=[
            DocumentUnit(unit_number=1, page_number=1, raw_text="PV = nRT", content_blocks=[ok_block]),
            DocumentUnit(unit_number=2, page_number=2, raw_text="", content_blocks=[bad_block]),
        ],
    )
    canonical = build_canonical_document(parsed, document_version_id="ver-mixed-1")
    gkm = build_global_knowledge_map(canonical)

    assert gkm.eligible_blocks_scanned == 1
    assert gkm.skipped_unreadable_blocks == 1
    assert len(gkm.knowledge_units) == 1
    assert gkm.knowledge_units[0].knowledge_type == "FORMULA"
    assert "PV = nRT" in gkm.knowledge_units[0].formulas
