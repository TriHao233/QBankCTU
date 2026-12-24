"""Phase 3 Document Intelligence tests: parser bug fixes & Canonical Document Schema."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from docx import Document as DocxDocument
from docx.oxml import parse_xml

from modules.documents.ingest.canonical import (
    apply_lecturer_ocr_edit,
    build_canonical_document,
)
from modules.documents.ingest.models import (
    DocumentUnit,
    ParsedDocument,
    ParseContext,
)
from modules.documents.ingest.parsers.common import make_block
from modules.documents.ingest.parsers.docx import DocxParser
from modules.documents.ingest.parsers.markdown import MarkdownParser
from modules.documents.ingest.parsers.pdf import _looks_like_heading
from modules.documents.ingest.parsers.text import TextParser
from modules.rag.bm25 import fold_vietnamese
from modules.rag.parent_child import build_parent_child_chunks


def _ctx(doc_type: str, file_name: str, uri: str, mime: str) -> ParseContext:
    return ParseContext(
        document_id="doc-test-01",
        source_file_name=file_name,
        source_uri=uri,
        mime_type=mime,
        document_type=doc_type,
    )


def test_docx_omml_formula_and_multilevel_headings(tmp_path: Path):
    """DOCX parser must extract OMML (<m:oMath>) even when Paragraph.text is empty, and preserve H1/H2/H3."""
    docx_path = tmp_path / "physics.docx"
    doc = DocxDocument()
    doc.add_heading("Chương 1: Cơ học", level=1)
    doc.add_heading("1.1 Động lực học", level=2)
    doc.add_heading("1.1.1 Phương trình năng lượng", level=3)
    p = doc.add_paragraph()
    omml = parse_xml(
        '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
        "<m:oMath><m:r><m:t>E = mc^2</m:t></m:r></m:oMath>"
        "</m:oMathPara>"
    )
    p._element.append(omml)
    doc.add_paragraph("Khối lượng nghỉ nhân với bình phương tốc độ ánh sáng.")
    doc.save(str(docx_path))

    parser = DocxParser()
    parsed = parser.parse(
        docx_path,
        _ctx("docx", "physics.docx", str(docx_path), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    )
    blocks = parsed.units[0].content_blocks
    formula_blocks = [b for b in blocks if b.block_type == "formula"]
    assert len(formula_blocks) == 1
    assert "E = mc^2" in formula_blocks[0].content

    canonical = build_canonical_document(parsed, document_version_id="ver-docx-1")
    # Non-paged format must NOT invent fake page numbers
    assert all(b.page_number is None for b in canonical.blocks)
    assert all(s.page_number is None for s in canonical.source_spans)
    # Multi-level heading path preserved down to H3
    c_formula = [b for b in canonical.blocks if b.block_type == "formula"][0]
    assert c_formula.heading_path == [
        "Chương 1: Cơ học",
        "1.1 Động lực học",
        "1.1.1 Phương trình năng lượng",
    ]
    assert len(c_formula.content_hash) == 64


def test_markdown_single_line_math_table_separator_and_path_traversal(tmp_path: Path):
    """Markdown parser must handle single-line $$ math, exclude |---| separator row, and block path traversal."""
    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("TOP_SECRET", encoding="utf-8")
    sub_dir = tmp_path / "docs"
    sub_dir.mkdir()
    md_path = sub_dir / "lecture.md"
    md_path.write_text(
        "# Chương 2: Kinh tế vi mô\n\n"
        "## 2.1 Độ co giãn\n\n"
        "$$ E_d = \\frac{\\%\\Delta Q}{\\%\\Delta P} $$\n\n"
        "Đoạn văn sau công thức KHÔNG được nuốt vào block công thức.\n\n"
        "| Khái niệm | Giá trị |\n"
        "|---|---|\n"
        "| Co giãn hoàn toàn | vô cùng |\n"
        "| Không co giãn | 0 |\n\n"
        "![escape](../secret.txt)\n",
        encoding="utf-8",
    )

    parser = MarkdownParser()
    parsed = parser.parse(md_path, _ctx("md", "lecture.md", str(md_path), "text/markdown"))
    blocks = parsed.units[0].content_blocks

    formulas = [b for b in blocks if b.block_type == "formula"]
    assert len(formulas) == 1
    assert "Đoạn văn sau công thức" not in formulas[0].content

    prose = [b for b in blocks if b.block_type == "prose"]
    assert any("Đoạn văn sau công thức" in b.content for b in prose)

    tables = [b for b in blocks if b.block_type == "table"]
    assert len(tables) == 1
    table_rows = tables[0].structured_content["rows"]
    assert len(table_rows) == 3  # Header + 2 data rows; |---| excluded!
    assert not any("---" in cell for row in table_rows for cell in row)

    # Path traversal image reference MUST NOT hash ../secret.txt
    assert len(parsed.assets) == 1
    assert parsed.assets[0].content_sha256 is None

    canonical = build_canonical_document(parsed, document_version_id="ver-md-1")
    assert all(b.page_number is None for b in canonical.blocks)
    assert any(b.heading_path == ["Chương 2: Kinh tế vi mô", "2.1 Độ co giãn"] for b in canonical.blocks)


def test_txt_non_utf8_cp1252_and_utf16_decoding(tmp_path: Path):
    """TextParser must decode CP1252 and UTF-16 gracefully without raising UnicodeDecodeError."""
    cp1252_path = tmp_path / "legacy_cp1252.txt"
    cp1252_path.write_bytes("Café résumé — 50€".encode("cp1252"))

    utf16_path = tmp_path / "vietnamese_utf16.txt"
    utf16_path.write_bytes("Đại học Cần Thơ — Kiểm tra chất lượng câu hỏi.".encode("utf-16"))

    parser = TextParser()
    p1 = parser.parse(cp1252_path, _ctx("txt", "legacy_cp1252.txt", str(cp1252_path), "text/plain"))
    assert "Caf" in p1.units[0].raw_text

    p2 = parser.parse(utf16_path, _ctx("txt", "vietnamese_utf16.txt", str(utf16_path), "text/plain"))
    assert "Đại học Cần Thơ" in p2.units[0].raw_text
    assert p2.units[0].page_number is None


def test_pdf_heading_heuristic_and_pypdf_table_formula_retention():
    """PDF heading detector must recognize Chapter/Chương and NOT misclassify lowercase 'a)' list items;
    pypdf table/formula blocks (even with bbox=None) must be preserved intact in V3 parent-child chunks."""
    assert _looks_like_heading("Chương 3: Cấu trúc cây nhị phân") is True
    assert _looks_like_heading("Chapter 2: Probability Distributions") is True
    assert _looks_like_heading("a) Chọn phương án đúng nhất trong các đáp án sau") is False

    ctx = _ctx("pdf", "econ_101.pdf", "/uploads/econ_101.pdf", "application/pdf")
    formula_blk = make_block(
        ctx,
        location_key="pdf:p4:f1",
        index=0,
        block_type="formula",
        content="y = ax + b",
        source_location={"page": 4},
        page_number=4,
        extractor="pypdf",
        extraction_method="pypdf_text",
        bbox=None,
    )
    table_blk = make_block(
        ctx,
        location_key="pdf:p4:t1",
        index=1,
        block_type="table",
        content="| Biến | Ý nghĩa |\n| x | Đầu vào |",
        source_location={"page": 4},
        page_number=4,
        extractor="pypdf",
        extraction_method="pypdf_text",
        bbox=None,
    )
    parsed = ParsedDocument(
        document_id="doc-pdf-1",
        document_type="pdf",
        source_file_name="econ_101.pdf",
        source_uri="/uploads/econ_101.pdf",
        units=[
            DocumentUnit(
                unit_number=1,
                page_number=4,
                raw_text="y = ax + b\n| Biến | Ý nghĩa |\n| x | Đầu vào |",
                content_blocks=[formula_blk, table_blk],
            )
        ],
    )
    canonical = build_canonical_document(parsed, document_version_id="ver-pdf-1")
    chunk_set = build_parent_child_chunks(canonical)
    assert len(chunk_set.children) >= 1
    joined = " ".join(c.content for c in chunk_set.children)
    assert "y = ax + b" in joined
    assert "Đầu vào" in joined


def test_vietnamese_fold_handles_d_stroke():
    assert fold_vietnamese("Đại học Cần Thơ - định nghĩa độ khó") == "dai hoc can tho - dinh nghia do kho"


def test_unreadable_block_flagged_and_lecturer_ocr_edit_creates_new_version():
    """Unreadable blocks must be flagged as ExtractionIssues, blocked from evidence,
    and restored to evidence_eligible only after a lecturer OCR edit creates a new version."""
    ctx = _ctx("pdf", "scanned.pdf", "/uploads/scanned.pdf", "application/pdf")
    good_block = make_block(
        ctx,
        location_key="pdf:p1",
        index=0,
        block_type="prose",
        content="Định lý Bayes mô tả xác suất có điều kiện của một biến cố.",
        source_location={"page": 1},
        page_number=1,
        extractor="docling",
        extraction_method="docling_ocr",
        confidence=0.96,
    )
    bad_block = make_block(
        ctx,
        location_key="pdf:p2",
        index=0,
        block_type="prose",
        content="",
        source_location={"page": 2},
        page_number=2,
        extractor="docling",
        extraction_method="docling_ocr",
        confidence=0.1,
        validation_status="failed",
    )
    parsed = ParsedDocument(
        document_id="doc-scan-1",
        document_type="pdf",
        source_file_name="scanned.pdf",
        source_uri="/uploads/scanned.pdf",
        units=[
            DocumentUnit(unit_number=1, page_number=1, raw_text=good_block.content, content_blocks=[good_block]),
            DocumentUnit(unit_number=2, page_number=2, raw_text="", content_blocks=[bad_block]),
        ],
    )
    v1 = build_canonical_document(parsed, document_version_id="ver-1")
    assert len(v1.extraction_issues) == 1
    assert v1.extraction_issues[0].code == "UNREADABLE_CONTENT_BLOCK"
    assert v1.extraction_issues[0].blocks_evidence_use is True
    assert len(v1.eligible_blocks()) == 1
    assert v1.blocks[1].evidence_eligible is False

    # Lecturer fixes OCR on page 2 -> creates immutable v2
    v2 = apply_lecturer_ocr_edit(
        v1,
        block_id=bad_block.block_id,
        new_content="P(A|B) = P(B|A)P(A) / P(B) với P(B) > 0.",
        new_document_version_id="ver-2",
        editor_id="lecturer-ctu-01",
    )
    # v1 remains unchanged (immutable)
    assert v1.blocks[1].content == ""
    assert v1.blocks[1].evidence_eligible is False
    # v2 propagates edit into block & source_span and clears the resolved issue
    assert v2.blocks[1].content == "P(A|B) = P(B|A)P(A) / P(B) với P(B) > 0."
    assert v2.blocks[1].extraction_status == "EDITED_BY_LECTURER"
    assert v2.blocks[1].review_status == "VERIFIED"
    assert v2.blocks[1].evidence_eligible is True
    assert len(v2.extraction_issues) == 0
    assert v2.span_map()[v2.blocks[1].span_id].exact_text == "P(A|B) = P(B|A)P(A) / P(B) với P(B) > 0."


def test_canonical_ocr_edit_syncs_immutable_span_and_provenance():
    """V3 replacement for retired MongoDocumentRepository OCR edit sync test."""
    ctx = _ctx("pdf", "ocr_edit.pdf", "/uploads/ocr_edit.pdf", "application/pdf")
    blk = make_block(
        ctx,
        location_key="pdf:p1",
        index=0,
        block_type="prose",
        content="Van ban OCR loi",
        source_location={"page": 1},
        page_number=1,
        extractor="docling",
        extraction_method="docling_ocr",
        confidence=0.4,
    )
    parsed = ParsedDocument(
        document_id="doc-ocr-2",
        document_type="pdf",
        source_file_name="ocr_edit.pdf",
        source_uri="/uploads/ocr_edit.pdf",
        units=[DocumentUnit(unit_number=1, page_number=1, raw_text="Van ban OCR loi", content_blocks=[blk])],
    )
    v1 = build_canonical_document(parsed, document_version_id="ver-ocr-1")
    v2 = apply_lecturer_ocr_edit(
        v1,
        block_id=v1.blocks[0].block_id,
        new_content="Nội dung đã sửa bởi giảng viên",
        editor_id="user-lead-001",
        new_document_version_id="ver-ocr-2",
    )
    assert v2.blocks[0].content == "Nội dung đã sửa bởi giảng viên"
    assert v2.span_map()[v2.blocks[0].span_id].exact_text == "Nội dung đã sửa bởi giảng viên"
    assert v2.blocks[0].extraction_status == "EDITED_BY_LECTURER"
