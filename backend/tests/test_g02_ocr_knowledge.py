"""G02 — Document Intelligence, OCR Routing/Quarantine Gate (T18) & Atomic Knowledge Extraction (T19) tests.

Covers:
- T18 fail-closed OCR usability gate (clear >=200 DPI VI/EN prose vs low-DPI, tables, formulas, code, pictures, garbled text).
- Zero re-OCR on good native text pages (pure native PDF and mixed native+scan PDF).
- Docling OCR metadata adapter (/v1/convert/file md+json parsing & fail-closed HTTP errors).
- Native parser preservation (PDF, DOCX + OMML + tables, MD, TXT) with deterministic span hashes.
- T19 domain-agnostic atomic Knowledge Unit decomposition, 100% span/hash integrity, zero official CLO minting, quarantine exclusion.
- Official PostgreSQL 17 + FastAPI HTTP lifecycle tests (executed in isolated Docker PG17 when TEST_DATABASE_URL is set).
"""
from __future__ import annotations

import hashlib
import io
import os
import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import pytest

from modules.documents.ingest.canonical import (
    CanonicalBlock,
    CanonicalDocument,
    CanonicalSection,
    CanonicalSourceSpan,
    build_canonical_document,
)
from modules.documents.ingest.models import ParseContext
from modules.documents.ingest.parsers.docx import DocxParser
from modules.documents.ingest.parsers.markdown import MarkdownParser
from modules.documents.ingest.parsers.pdf import PdfParser
from modules.documents.ingest.parsers.text import TextParser
from modules.documents.ingest.quality import assess_ocr_page_usability
from modules.knowledge.extractor import OfficialCLO, build_global_knowledge_map
from modules.ocr.docling_engine import ocr_pdf_pages_with_metadata


def _make_minimal_pdf_with_text(pages: list[str]) -> bytes:
    """Create a tiny valid multi-page vector PDF via reportlab (or minimal raw PDF fallback)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas as rl_canvas

    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=A4)
    for txt in pages:
        if txt:
            y = 780
            for line in txt.splitlines():
                c.drawString(50, y, line)
                y -= 16
        c.showPage()
    c.save()
    return buf.getvalue()


def _make_docx_bytes(title: str, paragraphs: list[str], table_rows: list[list[str]] | None = None, omml_expr: str | None = None) -> bytes:
    from docx import Document as DocxDocument
    from docx.oxml import parse_xml

    doc = DocxDocument()
    doc.add_heading(title, level=1)
    for p in paragraphs:
        doc.add_paragraph(p)
    if omml_expr:
        para = doc.add_paragraph()
        omml = parse_xml(
            '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
            f"<m:oMath><m:r><m:t>{omml_expr}</m:t></m:r></m:oMath></m:oMathPara>"
        )
        para._element.append(omml)
    if table_rows:
        tbl = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for ri, row in enumerate(table_rows):
            for ci, cell in enumerate(row):
                tbl.cell(ri, ci).text = cell
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ==============================================================================
# T18 — OCR USABILITY GATE, ZERO RE-OCR, DOCLING ADAPTER & NATIVE PRESERVATION
# ==============================================================================


def test_g02_t01_clear_200dpi_vi_en_prose_auto_usable():
    vi_prose = (
        "Chương 1: Kiến trúc bộ nhớ ảo trong hệ điều hành hiện đại.\n\n"
        "Bộ nhớ ảo tách biệt không gian địa chỉ logic của tiến trình khỏi bộ nhớ vật lý thực tế. "
        "Bảng trang ánh xạ địa chỉ ảo sang khung trang vật lý một cách minh bạch nhờ phần cứng quản lý bộ nhớ. "
        "Khi tiến trình truy cập trang chưa nằm trong RAM, hệ điều hành xử lý lỗi trang bằng cách nạp dữ liệu từ đĩa."
    )
    res_vi = assess_ocr_page_usability(
        text=vi_prose,
        structured_blocks=[{"type": "text", "text": vi_prose}],
        diagnostics={
            "estimated_dpi": 200.0,
            "ocr_preset": "tesseract",
            "docling_status": "success",
            "docling_status_ok": True,
            "json_structure_valid": True,
            "structured_metadata_verified": True,
            "fallback_text_only": False,
            "visual_probe_ok": True,
            "edge_energy": 35.9,
            "edge_fg_mean": 191.8,
            "has_ruled_boxes": False,
            "table_count": 0,
            "picture_count": 0,
            "formula_count": 0,
            "code_count": 0,
        },
    )
    assert res_vi["auto_usable"] is True
    assert res_vi["decision"] == "AUTO_USABLE"
    assert res_vi["reasons"] == []

    en_prose = (
        "Chapter 2: Price Elasticity in Microeconomics.\n\n"
        "Price elasticity of demand measures the percentage change in quantity demanded per unit price change. "
        "Goods with close substitutes generally exhibit elastic demand over moderate price ranges, whereas "
        "essential medical supplies show inelastic demand because households cannot defer urgent care."
    )
    res_en = assess_ocr_page_usability(
        text=en_prose,
        structured_blocks=[{"type": "text", "text": en_prose}],
        diagnostics={
            "estimated_dpi": 300.0,
            "ocr_preset": "tesseract",
            "docling_status": "success",
            "docling_status_ok": True,
            "json_structure_valid": True,
            "structured_metadata_verified": True,
            "fallback_text_only": False,
            "visual_probe_ok": True,
            "edge_energy": 37.5,
            "edge_fg_mean": 194.5,
            "has_ruled_boxes": False,
            "table_count": 0,
            "picture_count": 0,
            "formula_count": 0,
            "code_count": 0,
        },
    )
    assert res_en["auto_usable"] is True
    assert res_en["decision"] == "AUTO_USABLE"
    assert res_en["reasons"] == []


def test_g02_t02_low_dpi_scan_quarantined():
    prose = (
        "This paragraph has plenty of readable words so text length alone would pass, "
        "but the scanned page resolution is only 150 DPI which falls below the 180 DPI threshold "
        "and therefore must be fail-closed quarantined for lecturer verification."
    )
    res = assess_ocr_page_usability(
        text=prose,
        structured_blocks=[{"type": "text", "text": prose}],
        diagnostics={"estimated_dpi": 150.0, "ocr_preset": "tesseract", "table_count": 0, "picture_count": 0, "formula_count": 0, "code_count": 0},
    )
    assert res["auto_usable"] is False
    assert res["decision"] == "QUARANTINED"
    assert any("LOW_SCAN_DPI" in r for r in res["reasons"]), res["reasons"]


@pytest.mark.parametrize(
    "label,text,blocks,diag,expected_reason_substr",
    [
        (
            "docling_table_block",
            "Summary of SQL isolation levels across common database engines with full explanation text.",
            [{"type": "table", "text": "| Level | Dirty Read |\n|---|---|\n| RC | No |"}],
            {"estimated_dpi": 300.0, "table_count": 1, "picture_count": 0, "formula_count": 0, "code_count": 0},
            "rich_content",
        ),
        (
            "docling_formula_block",
            "Conditional probability relates posterior and prior belief under valid positive denominators.",
            [{"type": "formula", "text": "P(A|B) = P(B|A) * P(A) / P(B)"}],
            {"estimated_dpi": 300.0, "table_count": 0, "picture_count": 0, "formula_count": 1, "code_count": 0},
            "rich_content",
        ),
        (
            "docling_code_block",
            "Below is the reference implementation of iterative greatest common divisor in Python.",
            [{"type": "code", "text": "def gcd(a, b):\n    while b:\n        a, b = b, a % b\n    return a"}],
            {"estimated_dpi": 300.0, "table_count": 0, "picture_count": 0, "formula_count": 0, "code_count": 1},
            "rich_content",
        ),
        (
            "docling_picture_block",
            "Diagram showing the three-tier client server request flow across application layers.",
            [{"type": "picture", "text": ""}],
            {"estimated_dpi": 300.0, "table_count": 0, "picture_count": 1, "formula_count": 0, "code_count": 0},
            "rich_content",
        ),
        (
            "markdown_pipe_table_cue",
            "Isolation Matrix\n| Level | Dirty Read | Phantom |\n|---|---|---|\n| Serializable | Blocked | Blocked |",
            [{"type": "text", "text": "Isolation Matrix"}],
            {"estimated_dpi": 300.0, "table_count": 0, "picture_count": 0, "formula_count": 0, "code_count": 0},
            "table",
        ),
        (
            "inline_formula_cue",
            "The break-even output satisfies Q_be = FC / (P - VC) provided that P > VC and NPV = sum(CF_t / (1 + r)^t) - C_0.",
            [{"type": "text", "text": "formula text"}],
            {"estimated_dpi": 300.0, "table_count": 0, "picture_count": 0, "formula_count": 0, "code_count": 0},
            "formula",
        ),
        (
            "code_syntax_cue",
            "Implementation snippet:\ndef binary_search(arr: list[int], target: int) -> int:\n    return -1",
            [{"type": "text", "text": "code text"}],
            {"estimated_dpi": 300.0, "table_count": 0, "picture_count": 0, "formula_count": 0, "code_count": 0},
            "code",
        ),
    ],
)
def test_g02_t03_rich_content_table_formula_code_image_never_leaks(label, text, blocks, diag, expected_reason_substr):
    res = assess_ocr_page_usability(text=text, structured_blocks=blocks, diagnostics=diag)
    assert res["auto_usable"] is False, f"{label} leaked into AUTO_USABLE!"
    assert res["decision"] == "QUARANTINED"
    assert any(expected_reason_substr.upper() in r.upper() for r in res["reasons"]), f"{label}: {res['reasons']}"


@pytest.mark.parametrize(
    "bad_text",
    [
        "",
        "   \n\t  ",
        "Short text",
        "Corrupted OCR with replacement glyph \ufffd\ufffd\ufffd inside a long sentence that otherwise looks normal enough to pass length checks.",
        "HTML entity leakage P(A &amp; B) &lt;= 1 &#x2264; 0 across scanned academic text that was not cleanly decoded.",
    ],
)
def test_g02_t04_garbled_html_entity_and_empty_ocr_fail_closed(bad_text):
    res = assess_ocr_page_usability(
        text=bad_text,
        structured_blocks=[],
        diagnostics={"estimated_dpi": 300.0},
    )
    assert res["auto_usable"] is False
    assert res["decision"] == "QUARANTINED"
    assert len(res["reasons"]) >= 1


def test_g02_t05_mixed_pdf_never_reocrs_good_native_text_page(tmp_path: Path):
    good_page_1 = (
        "Chapter 1: Relational Database Normalization Principles.\n"
        "First normal form requires every attribute domain to contain only atomic indivisible values.\n"
        "Second normal form removes partial functional dependencies on proper subsets of a composite primary key.\n"
        "Third normal form eliminates transitive dependencies of non-prime attributes on candidate keys."
    )
    # Page 2 has no text layer (simulates scan-only page)
    pdf_bytes = _make_minimal_pdf_with_text([good_page_1, ""])
    pdf_path = tmp_path / "mixed_native_and_scan.pdf"
    pdf_path.write_bytes(pdf_bytes)

    ocr_called_pages: list[int] = []

    def _spy_ocr(path_arg: Path, page_nums: list[int], _ctx: ParseContext) -> dict[int, dict[str, Any]]:
        ocr_called_pages.extend(page_nums)
        return {
            p: {
                "text": "Scanned page two prose extracted cleanly from high resolution OCR with sufficient tokens.",
                "structured_blocks": [{"type": "text", "text": "Scanned page two prose."}],
                "diagnostics": {"estimated_dpi": 200.0, "ocr_preset": "tesseract"},
            }
            for p in page_nums
        }

    parsed = PdfParser(ocr_page_extractor=_spy_ocr).parse(
        pdf_path,
        ParseContext(
            document_id="doc_mixed",
            source_file_name=pdf_path.name,
            source_uri=str(pdf_path),
            mime_type="application/pdf",
            document_type="pdf",
        ),
    )
    assert 1 not in ocr_called_pages, "Good native text page 1 MUST NOT be re-OCR'd!"
    assert ocr_called_pages == [2]
    assert len(parsed.units) == 2
    assert parsed.stats.get("text_layer_page_count") == 1


def test_g02_t06_docling_engine_metadata_parses_md_and_json_blocks(tmp_path: Path):
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(_make_minimal_pdf_with_text(["Page 1", "Page 2"]))

    captured_posts: list[dict[str, Any]] = []

    class _FakeResp:
        def __init__(self, status_code: int, payload: dict[str, Any]):
            self.status_code = status_code
            self._payload = payload

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self) -> dict[str, Any]:
            return self._payload

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url: str, files: Any = None, data: Any = None):
            captured_posts.append({"url": url, "data": data})
            return _FakeResp(
                200,
                {
                    "status": "success",
                    "document": {
                        "md_content": "# Heading\n\nClean Vietnamese prose from Docling.",
                        "json_content": {
                            "texts": [{"label": "text", "text": "Clean Vietnamese prose from Docling."}],
                            "tables": [{"data": {"table_cells": [{"text": "A"}]}}],
                            "pictures": [],
                        },
                    },
                },
            )

    with patch("httpx.Client", _FakeClient):
        out = ocr_pdf_pages_with_metadata(str(pdf_path), [1], docling_url="http://docling:5001")

    assert 1 in out
    assert "Clean Vietnamese prose" in out[1]["text"]
    assert out[1]["diagnostics"]["table_count"] == 1
    assert out[1]["diagnostics"]["ocr_preset"] == "tesseract"
    assert captured_posts[0]["data"]["do_ocr"] == "true"
    assert captured_posts[0]["data"]["force_ocr"] == "true"
    assert captured_posts[0]["data"]["ocr_preset"] == "tesseract"
    assert captured_posts[0]["data"]["ocr_lang"] == ["vie", "eng"]

    # Fail-closed on HTTP/network error (raises so caller fails closed into quarantine)
    class _FailClient(_FakeClient):
        def post(self, url: str, files: Any = None, data: Any = None):
            raise RuntimeError("Docling connection refused")

    with patch("httpx.Client", _FailClient):
        with pytest.raises(RuntimeError, match="Docling connection refused"):
            ocr_pdf_pages_with_metadata(str(pdf_path), [1], docling_url="http://docling:5001")


def test_g02_t07_ai_pipeline_extract_scan_pages_auto_usable_vs_quarantined(tmp_path: Path):
    from v3_platform.ai_pipeline import _extract_scan_pages

    pdf_bytes = _make_minimal_pdf_with_text(["", ""])
    p_path = tmp_path / "two_scans.pdf"
    p_path.write_bytes(pdf_bytes)
    ctx_parse = ParseContext(
        document_id="doc_two_scans",
        source_file_name="two_scans.pdf",
        source_uri=str(p_path),
        mime_type="application/pdf",
        document_type="pdf",
    )
    parsed = PdfParser().parse(p_path, ctx_parse)

    class _NoopJobCtx:
        def check_aborted(self) -> None:
            return None

    fake_ocr = {
        1: {
            "text": (
                "Chương 1: Kiến trúc cơ sở dữ liệu phân tán.\n"
                "Hệ quản trị cơ sở dữ liệu phân tán lưu trữ dữ liệu trên nhiều nút độc lập nhằm tăng tính sẵn sàng "
                "và khả năng chịu lỗi khi một nút gặp sự cố mạng hoặc phần cứng."
            ),
            "structured_blocks": [{"block_type": "prose", "label": "text", "text": "Clean prose"}],
            "diagnostics": {
                "estimated_dpi": 200.0,
                "ocr_preset": "tesseract",
                "docling_status": "success",
                "docling_status_ok": True,
                "json_structure_valid": True,
                "structured_metadata_verified": True,
                "fallback_text_only": False,
                "visual_probe_ok": True,
                "edge_energy": 36.0,
                "edge_fg_mean": 192.0,
                "has_ruled_boxes": False,
                "table_count": 0,
                "picture_count": 0,
                "formula_count": 0,
                "code_count": 0,
            },
        },
        2: {
            "text": "Công thức Bayes: P(A|B) = P(B|A) * P(A) / P(B) với điều kiện P(B) > 0.",
            "structured_blocks": [{"block_type": "formula", "label": "formula", "text": "P(A|B) = P(B|A) * P(A) / P(B)"}],
            "diagnostics": {
                "estimated_dpi": 300.0,
                "ocr_preset": "tesseract",
                "docling_status": "success",
                "docling_status_ok": True,
                "json_structure_valid": True,
                "structured_metadata_verified": True,
                "fallback_text_only": False,
                "visual_probe_ok": True,
                "edge_energy": 37.0,
                "edge_fg_mean": 210.0,
                "has_ruled_boxes": False,
                "table_count": 0,
                "picture_count": 0,
                "formula_count": 1,
                "code_count": 0,
            },
        },
    }

    def _fake_ocr_call(_fp, page_nums, **_kw):
        return {p: fake_ocr[p] for p in page_nums}

    fake_vis = {"visual_probe_ok": True, "edge_energy": 36.0, "edge_fg_mean": 192.0, "has_ruled_boxes": False}
    with patch("modules.ocr.docling_engine.ocr_pdf_pages_with_metadata", side_effect=_fake_ocr_call), patch(
        "modules.documents.ingest.quality._estimate_scan_blur_and_grid", return_value=fake_vis
    ):
        pages_for_review = _extract_scan_pages(p_path, parsed, ctx_parse, _NoopJobCtx())

    # Page 1: clear 200 DPI prose -> AUTO_USABLE (not in pages_for_review)
    assert 1 not in pages_for_review
    assert parsed.units[0].quality["status"] == "passed"
    assert parsed.units[0].quality["ocr_usability"]["auto_usable"] is True
    # Page 2: formula rich content -> QUARANTINED
    assert pages_for_review == [2]
    assert parsed.units[1].quality["status"] == "needs_review"
    assert parsed.units[1].quality["ocr_usability"]["auto_usable"] is False
    assert parsed.stats.get("ocr_pages_quarantined") == [2]
    assert parsed.stats.get("ocr_page_assessments", {}).get("2", {}).get("reasons")


def test_g02_t08_native_parsers_preserved_pdf_docx_md_txt(tmp_path: Path):
    # 1. Markdown
    md_path = tmp_path / "sample.md"
    md_path.write_text("# Khái niệm\n\nChuẩn hóa dữ liệu là một kỹ thuật tổ chức lược đồ bảng nhằm giảm dư thừa.\n", encoding="utf-8")
    md_res = MarkdownParser().parse(md_path, ParseContext(document_id="d_md", source_file_name="sample.md", source_uri=str(md_path), mime_type="text/markdown", document_type="md"))
    md_can = build_canonical_document(md_res, document_version_id="dv_md")
    assert len(md_can.blocks) >= 1
    assert all(sp.evidence_eligible for sp in md_can.source_spans)

    # 2. TXT
    txt_path = tmp_path / "sample.txt"
    txt_path.write_text("CHƯƠNG 1: GIỚI THIỆU\n\nThuật toán là một dãy hữu hạn các bước rõ ràng để giải quyết bài toán.\n", encoding="utf-8")
    txt_res = TextParser().parse(txt_path, ParseContext(document_id="d_txt", source_file_name="sample.txt", source_uri=str(txt_path), mime_type="text/plain", document_type="txt"))
    txt_can = build_canonical_document(txt_res, document_version_id="dv_txt")
    assert len(txt_can.blocks) >= 1
    assert all(sp.content_hash == hashlib.sha256(sp.exact_text.encode("utf-8")).hexdigest() for sp in txt_can.source_spans)

    # 3. DOCX with heading, paragraph, OMML formula, and table
    docx_path = tmp_path / "sample.docx"
    docx_path.write_bytes(
        _make_docx_bytes(
            "Probability Theory",
            ["Conditional probability is defined as the likelihood of event A given event B."],
            table_rows=[["Error", "Control"], ["Type I", "Alpha"], ["Type II", "Power"]],
            omml_expr="P(A|B) = P(B|A) * P(A) / P(B)",
        )
    )
    docx_res = DocxParser().parse(docx_path, ParseContext(document_id="d_docx", source_file_name="sample.docx", source_uri=str(docx_path), mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", document_type="docx"))
    docx_can = build_canonical_document(docx_res, document_version_id="dv_docx")
    block_types = {b.block_type for b in docx_can.blocks}
    assert "table" in block_types
    assert "formula" in block_types

    # 4. Native PDF
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(_make_minimal_pdf_with_text(["Database ACID properties ensure atomicity, consistency, isolation, and durability across concurrent transactions."]))
    pdf_res = PdfParser().parse(pdf_path, ParseContext(document_id="d_pdf", source_file_name="sample.pdf", source_uri=str(pdf_path), mime_type="application/pdf", document_type="pdf"))
    pdf_can = build_canonical_document(pdf_res, document_version_id="dv_pdf")
    assert len(pdf_can.source_spans) >= 1
    assert all(sp.evidence_eligible for sp in pdf_can.source_spans)


# ==============================================================================
# T19 — ATOMIC KNOWLEDGE EXTRACTION, PROVENANCE INTEGRITY & CLO GUARDRAILS
# ==============================================================================


def test_g02_t09_atomic_decomposition_multi_facet_prose_lists_tables(tmp_path: Path):
    md_text = (
        "# Quy trình kiểm thử giả thuyết\n\n"
        "Giả thuyết không được định nghĩa là phát biểu mặc định về không có hiệu ứng. "
        "Điều kiện bắt buộc là mẫu phải được chọn ngẫu nhiên độc lập. "
        "Ví dụ: kiểm định trung bình điểm thi giữa hai lớp học phần.\n\n"
        "- Bước 1: Phát biểu giả thuyết H0 và H1 trước khi thu thập số liệu.\n"
        "- Bước 2: Chọn mức ý nghĩa alpha chẳng hạn 0.05 để kiểm soát sai lầm loại I.\n"
        "- Bước 3: Tính giá trị thống kê kiểm định và p-value tương ứng.\n\n"
        "| Loại sai lầm | Bản chất | Kiểm soát |\n"
        "|---|---|---|\n"
        "| Sai lầm loại I | Bác bỏ H0 đúng | Mức ý nghĩa alpha |\n"
        "| Sai lầm loại II | Không bác bỏ H0 sai | Lực kiểm định |\n"
    )
    md_path = tmp_path / "facets.md"
    md_path.write_text(md_text, encoding="utf-8")
    parsed = MarkdownParser().parse(
        md_path,
        ParseContext(document_id="d_f", source_file_name="facets.md", source_uri=str(md_path), mime_type="text/markdown", document_type="md"),
    )
    can = build_canonical_document(parsed, document_version_id="dv_f")
    km = build_global_knowledge_map(can)

    types = [ku.knowledge_type for ku in km.knowledge_units]
    assert "DEFINITION" in types
    assert "CONSTRAINT" in types
    assert "EXAMPLE" in types
    # Step 2 has "chẳng hạn 0.05" inline, yet MUST remain PROCESS (all 3 steps preserved!)
    assert types.count("PROCESS") >= 3
    # Both table data rows emitted as distinct COMPARISON units
    assert types.count("COMPARISON") >= 2


def test_g02_t10_knowledge_span_hash_integrity_and_no_official_clo_minting(tmp_path: Path):
    docx_path = tmp_path / "clo_check.docx"
    docx_path.write_bytes(
        _make_docx_bytes(
            "Chuẩn hóa cơ sở dữ liệu",
            [
                "Chuẩn hóa cơ sở dữ liệu là một quá trình phân rã lược đồ quan hệ nhằm loại bỏ dư thừa dữ liệu.",
                "Điều kiện để đạt chuẩn 3NF là không tồn tại phụ thuộc bắc cầu của thuộc tính không khóa.",
                "Ví dụ: tách bảng sinh viên và bảng khoa để tránh dị thường cập nhật.",
            ],
            omml_expr="R = R1 U R2",
        )
    )
    parsed = DocxParser().parse(
        docx_path,
        ParseContext(document_id="d_clo", source_file_name="clo_check.docx", source_uri=str(docx_path), mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", document_type="docx"),
    )
    can = build_canonical_document(parsed, document_version_id="dv_clo")
    official_clos = [
        OfficialCLO(
            clo_id="clo_01",
            clo_code="CLO1",
            description="Trình bày và áp dụng chuẩn hóa cơ sở dữ liệu 3NF",
            keywords=["chuẩn hóa", "cơ sở dữ liệu", "3nf", "dư thừa"],
        )
    ]
    km = build_global_knowledge_map(can, official_clos=official_clos)
    assert len(km.knowledge_units) >= 4
    span_map = can.span_map()
    for ku in km.knowledge_units:
        assert len(ku.source_span_ids) >= 1
        for sid in ku.source_span_ids:
            assert sid in span_map
            sp = span_map[sid]
            assert sp.evidence_eligible is True
            assert sp.content_hash == hashlib.sha256(sp.exact_text.encode("utf-8")).hexdigest()
        for lo in ku.learning_objectives:
            assert lo.is_official is False
        for prop in ku.associated_clos:
            assert prop.role == "PROPOSED_CLO"
            assert prop.approved_by_lecturer is False


def test_g02_t11_quarantined_blocks_excluded_from_knowledge_map():
    bad_txt = "Corrupted scanned formula P(BỊA) = 1 / >9 ???"
    span_bad = CanonicalSourceSpan(
        span_id="sp_bad",
        document_version_id="dv_q",
        page_number=1,
        section_id="sec_1",
        block_id="blk_bad",
        char_start=0,
        char_end=len(bad_txt),
        exact_text=bad_txt,
        content_hash=hashlib.sha256(bad_txt.encode("utf-8")).hexdigest(),
        evidence_eligible=False,
    )
    blk_bad = CanonicalBlock(
        block_id="blk_bad",
        document_version_id="dv_q",
        block_type="prose",
        content=bad_txt,
        content_hash=hashlib.sha256(bad_txt.encode("utf-8")).hexdigest(),
        extraction_method="page_selective_ocr_quarantined",
        parent_id="sec_1",
        heading_path=["Scan Page 1"],
        reading_order=0,
        span_id="sp_bad",
        page_number=1,
        evidence_eligible=False,
    )
    can = CanonicalDocument(
        document_id="doc_q",
        document_version_id="dv_q",
        source_file_name="scan.pdf",
        source_uri="file:///scan.pdf",
        document_type="pdf",
        content_sha256="a" * 64,
        sections=[
            CanonicalSection(
                section_id="sec_1",
                document_version_id="dv_q",
                title="Scan Page 1",
                level=1,
                heading_path=["Scan Page 1"],
                reading_order=0,
            )
        ],
        blocks=[blk_bad],
        source_spans=[span_bad],
    )
    km = build_global_knowledge_map(can)
    assert km.knowledge_units == []
    assert km.skipped_unreadable_blocks == 1
    assert km.eligible_blocks_scanned == 0


# ==============================================================================
# OFFICIAL POSTGRESQL 17 + FASTAPI HTTP LIFECYCLE & SECURITY TESTS
# ==============================================================================

_HAS_PG_TEST_DB = bool(os.environ.get("TEST_DATABASE_URL"))


def _pg_uow_factory(SessionLocal):
    from contextlib import contextmanager

    @contextmanager
    def _uow():
        s = SessionLocal()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    return _uow


def _run_claimed_doc_job(SessionLocal, job_id: str, worker_id: str = "g02-pg17-worker") -> dict[str, Any]:
    from datetime import datetime, timedelta, timezone

    from v3_platform.ai_pipeline import execute_document_process_job
    from v3_platform.models import V3Job

    with SessionLocal() as db:
        job = db.get(V3Job, job_id)
        assert job is not None
        job.status = "RUNNING"
        job.fencing_token = int(job.fencing_token or 0) + 1
        job.worker_id = worker_id
        job.lease_expires_at = datetime.now(timezone.utc) + timedelta(seconds=120)
        db.commit()
        tok = int(job.fencing_token)
        payload = dict(job.payload_json or {})

    return execute_document_process_job(
        job_id=job_id,
        fencing_token=tok,
        payload=payload,
        worker_id=worker_id,
    )


@pytest.mark.skipif(not _HAS_PG_TEST_DB, reason="Requires isolated PostgreSQL 17 TEST_DATABASE_URL (run in Docker PG17)")
def test_g02_t12_pg17_native_formats_docx_md_txt_pdf_end_to_end(tmp_path: Path):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from modules.rag.hybrid_v3 import HashDenseEmbeddingProvider
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.db import Base
    from v3_platform.models import (
        V3Chunk,
        V3DocumentVersion,
        V3KnowledgeUnit,
        V3OrgUnit,
        V3Program,
        V3SourceSpan,
        V3Subject,
        V3SubjectMembership,
        V3User,
    )
    from v3_platform.services import upload_document_and_enqueue
    from v3_platform.storage import ContentAddressedStorage

    engine = create_engine(os.environ["TEST_DATABASE_URL"], future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    cas = ContentAddressedStorage(base_dir=tmp_path / "cas")
    uow_fn = _pg_uow_factory(SessionLocal)

    uid = f"u_g02_{uuid4().hex[:8]}"
    sid = f"subj_g02_{uuid4().hex[:8]}"
    oid = f"org_g02_{uuid4().hex[:8]}"
    pid = f"prog_g02_{uuid4().hex[:8]}"

    with SessionLocal() as db:
        db.add(V3OrgUnit(id=oid, code=f"C_{oid[-4:]}", name="CNTT", unit_type="SCHOOL"))
        db.flush()
        db.add(V3Program(id=pid, code=f"P_{pid[-4:]}", name="KHMT", org_unit_id=oid))
        db.add(V3User(id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV G02", role="TEACHER"))
        db.flush()
        db.add(V3Subject(id=sid, code=f"CT_{sid[-4:]}", name="CSDL G02", program_id=pid, org_unit_id=oid, status="HOAT_DONG"))
        db.flush()
        db.add(V3SubjectMembership(id=f"mem_{uuid4().hex[:8]}", subject_id=sid, user_id=uid, member_role="PHU_TRACH", is_active=True))
        db.commit()

        actor = AuthenticatedActor(user_id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV G02", role="TEACHER", subject_memberships={sid: "PHU_TRACH"})

        samples = [
            ("notes.md", "text/markdown", "# CSDL\n\nKhóa chính là một thuộc tính định danh duy nhất mỗi bản ghi. Điều kiện bắt buộc là khóa chính không được chứa giá trị NULL.\n".encode("utf-8")),
            ("lecture.txt", "text/plain", "CHƯƠNG 1: GIỚI THIỆU\n\nGiao tác là một đơn vị công việc nguyên tử trong hệ quản trị cơ sở dữ liệu.\n".encode("utf-8")),
            ("syllabus.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", _make_docx_bytes("Hệ quản trị CSDL", ["Chuẩn 3NF là một mức chuẩn hóa loại bỏ phụ thuộc bắc cầu.", "Ví dụ: tách thông tin đơn vị ra bảng riêng."], table_rows=[["Mức", "Mô tả"], ["1NF", "Giá trị nguyên tử"], ["2NF", "Không phụ thuộc bộ phận"]])),
            ("textbook.pdf", "application/pdf", _make_minimal_pdf_with_text(["Chapter 1: ACID Transactions.\nAtomicity guarantees all-or-nothing execution for every committed database transaction.\nIsolation prevents concurrent updates from observing dirty uncommitted rows."])),
        ]

        with patch("v3_platform.ai_pipeline.ContentAddressedStorage", return_value=cas), patch(
            "v3_platform.ai_pipeline.unit_of_work", uow_fn
        ), patch("v3_platform.ai_pipeline._make_embedder", return_value=HashDenseEmbeddingProvider(dim=1024)):
            for fname, mime, payload in samples:
                up = upload_document_and_enqueue(db, actor=actor, subject_id=sid, file_name=fname, mime_type=mime, raw_bytes=payload, idempotency_key=f"idem:{uid}:{fname}", storage=cas)
                db.commit()
                replay = upload_document_and_enqueue(db, actor=actor, subject_id=sid, file_name=fname, mime_type=mime, raw_bytes=payload, idempotency_key=f"idem:{uid}:{fname}", storage=cas)
                assert replay["job_id"] == up["job_id"]

                _run_claimed_doc_job(SessionLocal, up["job_id"])

                with SessionLocal() as check_db:
                    dv = check_db.get(V3DocumentVersion, up["document_version_id"])
                    assert dv is not None and dv.parse_status == "READY", f"{fname} failed: {dv.parse_status if dv else None}"
                    chunks = check_db.execute(select(V3Chunk).where(V3Chunk.document_version_id == dv.id)).scalars().all()
                    spans = check_db.execute(select(V3SourceSpan).where(V3SourceSpan.document_version_id == dv.id)).scalars().all()
                    kus = check_db.execute(select(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == dv.id)).scalars().all()
                    assert len(chunks) >= 1
                    assert len(spans) >= 1
                    assert len(kus) >= 1
                    stored_bytes = cas.get_bytes(dv.object_key, expected_sha256=dv.sha256_hash)
                    assert stored_bytes == payload


@pytest.mark.skipif(not _HAS_PG_TEST_DB, reason="Requires isolated PostgreSQL 17 TEST_DATABASE_URL (run in Docker PG17)")
def test_g02_t13_pg17_quarantined_scan_isolation_and_transcript_v2_verification(tmp_path: Path):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from modules.rag.hybrid_v3 import HashDenseEmbeddingProvider
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.db import Base
    from v3_platform.models import (
        V3Chunk,
        V3Document,
        V3DocumentVersion,
        V3KnowledgeUnit,
        V3OrgUnit,
        V3Program,
        V3Subject,
        V3SubjectMembership,
        V3User,
    )
    from v3_platform.router import get_knowledge_map, preview_transcript
    from v3_platform.services import confirm_transcript, upload_document_and_enqueue
    from v3_platform.storage import ContentAddressedStorage

    engine = create_engine(os.environ["TEST_DATABASE_URL"], future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    cas = ContentAddressedStorage(base_dir=tmp_path / "cas")
    uow_fn = _pg_uow_factory(SessionLocal)

    uid = f"u_q_{uuid4().hex[:8]}"
    sid = f"subj_q_{uuid4().hex[:8]}"
    oid = f"org_q_{uuid4().hex[:8]}"
    pid = f"prog_q_{uuid4().hex[:8]}"

    scan_pdf = _make_minimal_pdf_with_text([""])

    with SessionLocal() as db:
        db.add(V3OrgUnit(id=oid, code=f"C_{oid[-4:]}", name="CNTT", unit_type="SCHOOL"))
        db.flush()
        db.add(V3Program(id=pid, code=f"P_{pid[-4:]}", name="KHMT", org_unit_id=oid))
        db.add(V3User(id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV Scan", role="TEACHER"))
        db.flush()
        db.add(V3Subject(id=sid, code=f"CT_{sid[-4:]}", name="Toán", program_id=pid, org_unit_id=oid, status="HOAT_DONG"))
        db.flush()
        db.add(V3SubjectMembership(id=f"mem_{uuid4().hex[:8]}", subject_id=sid, user_id=uid, member_role="PHU_TRACH", is_active=True))
        db.commit()

        actor = AuthenticatedActor(user_id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV Scan", role="TEACHER", subject_memberships={sid: "PHU_TRACH"})
        up = upload_document_and_enqueue(db, actor=actor, subject_id=sid, file_name="scan_formula.pdf", mime_type="application/pdf", raw_bytes=scan_pdf, storage=cas)
        db.commit()
        v1_id = up["document_version_id"]

        fake_ocr = {
            1: {
                "text": "P(A|B) = P(BỊA) * P(A) / P(B) voi P(B) > 9",
                "structured_blocks": [{"block_type": "formula", "label": "formula", "text": "P(A|B) = P(BỊA) * P(A) / P(B)"}],
                "diagnostics": {"estimated_dpi": 300.0, "ocr_preset": "tesseract", "formula_count": 1, "table_count": 0, "picture_count": 0, "code_count": 0},
            }
        }
        with patch("v3_platform.ai_pipeline.ContentAddressedStorage", return_value=cas), patch(
            "v3_platform.services.ContentAddressedStorage", return_value=cas
        ), patch("v3_platform.ai_pipeline.unit_of_work", uow_fn), patch(
            "v3_platform.ai_pipeline._make_embedder", return_value=HashDenseEmbeddingProvider(dim=1024)
        ), patch("modules.ocr.docling_engine.ocr_pdf_pages_with_metadata", return_value=fake_ocr):
            _run_claimed_doc_job(SessionLocal, up["job_id"])

            with SessionLocal() as db2:
                v1 = db2.get(V3DocumentVersion, v1_id)
                assert v1.parse_status == "NEEDS_REVIEW"
                assert db2.execute(select(V3Chunk).where(V3Chunk.document_version_id == v1_id)).scalars().all() == []
                assert db2.execute(select(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == v1_id)).scalars().all() == []

                km_v1 = get_knowledge_map(v1_id, actor=actor, db=db2)
                assert km_v1["parse_status"] == "NEEDS_REVIEW"
                assert km_v1["evidence_eligible"] is False
                assert km_v1["count"] == 0

                prev = preview_transcript(v1_id, actor=actor, db=db2)
                assert prev["sha256"] == v1.sha256_hash
                assert prev["pages"] == [1]
                assert prev["quarantine_reasons"]

                verified_md = "# Công thức Bayes\n\nCông thức Bayes được định nghĩa bởi biểu thức P(A|B) = P(B|A) * P(A) / P(B). Điều kiện bắt buộc là P(B) > 0.\n"
                c_res = confirm_transcript(db2, actor, v1_id, v1.sha256_hash, verified_md, "Đã hiệu đính chính xác công thức Bayes từ bản scan gốc")
                db2.commit()
                v2_id = c_res["document_version_id"]
                assert v2_id != v1_id

            _run_claimed_doc_job(SessionLocal, c_res["job_id"])

            with SessionLocal() as db3:
                v1_after = db3.get(V3DocumentVersion, v1_id)
                v2_after = db3.get(V3DocumentVersion, v2_id)
                doc_after = db3.get(V3Document, up["document_id"])
                assert v1_after.parse_status == "NEEDS_REVIEW"
                assert v1_after.version_number == 1
                assert v2_after.parse_status == "READY"
                assert v2_after.version_number == 2
                assert doc_after.current_version_id == v2_id
                assert len(db3.execute(select(V3Chunk).where(V3Chunk.document_version_id == v2_id)).scalars().all()) >= 1
                assert len(db3.execute(select(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == v2_id)).scalars().all()) >= 1
                assert db3.execute(select(V3Chunk).where(V3Chunk.document_version_id == v1_id)).scalars().all() == []


@pytest.mark.skipif(not _HAS_PG_TEST_DB, reason="Requires isolated PostgreSQL 17 TEST_DATABASE_URL (run in Docker PG17)")
def test_g02_t14_pg17_negative_transcript_tampered_hash_non_owner_403_revoked_409(tmp_path: Path):
    from fastapi import HTTPException
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from modules.rag.hybrid_v3 import HashDenseEmbeddingProvider
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.db import Base
    from v3_platform.models import (
        V3DocumentVersion,
        V3OrgUnit,
        V3Program,
        V3Subject,
        V3SubjectMembership,
        V3User,
    )
    from v3_platform.router import get_knowledge_map
    from v3_platform.services import (
        confirm_transcript,
        ocr_review_source,
        revoke_document_version,
        upload_document_and_enqueue,
    )
    from v3_platform.storage import ContentAddressedStorage

    engine = create_engine(os.environ["TEST_DATABASE_URL"], future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    cas = ContentAddressedStorage(base_dir=tmp_path / "cas")
    uow_fn = _pg_uow_factory(SessionLocal)

    u_owner = f"u_own_{uuid4().hex[:8]}"
    u_peer = f"u_peer_{uuid4().hex[:8]}"
    u_lead = f"u_lead_{uuid4().hex[:8]}"
    u_admin = f"u_adm_{uuid4().hex[:8]}"
    sid = f"subj_neg_{uuid4().hex[:8]}"
    oid = f"org_neg_{uuid4().hex[:8]}"
    pid = f"prog_neg_{uuid4().hex[:8]}"

    with SessionLocal() as db:
        db.add(V3OrgUnit(id=oid, code=f"C_{oid[-4:]}", name="CNTT", unit_type="SCHOOL"))
        db.flush()
        db.add(V3Program(id=pid, code=f"P_{pid[-4:]}", name="KHMT", org_unit_id=oid))
        for uid, role in [(u_owner, "TEACHER"), (u_peer, "TEACHER"), (u_lead, "TEACHER"), (u_admin, "ADMIN")]:
            db.add(V3User(id=uid, email=f"{uid}@ctu.edu.vn", full_name=uid, role=role))
        db.flush()
        db.add(V3Subject(id=sid, code=f"CT_{sid[-4:]}", name="Sec", program_id=pid, org_unit_id=oid, status="HOAT_DONG"))
        db.flush()
        db.add(V3SubjectMembership(id=f"m1_{uuid4().hex[:6]}", subject_id=sid, user_id=u_owner, member_role="THAM_GIA", is_active=True))
        db.add(V3SubjectMembership(id=f"m2_{uuid4().hex[:6]}", subject_id=sid, user_id=u_peer, member_role="THAM_GIA", is_active=True))
        db.add(V3SubjectMembership(id=f"m3_{uuid4().hex[:6]}", subject_id=sid, user_id=u_lead, member_role="PHU_TRACH", is_active=True))
        db.commit()

        owner = AuthenticatedActor(user_id=u_owner, email=f"{u_owner}@ctu.edu.vn", full_name="Owner", role="TEACHER", subject_memberships={sid: "THAM_GIA"})
        peer = AuthenticatedActor(user_id=u_peer, email=f"{u_peer}@ctu.edu.vn", full_name="Peer", role="TEACHER", subject_memberships={sid: "THAM_GIA"})
        lead = AuthenticatedActor(user_id=u_lead, email=f"{u_lead}@ctu.edu.vn", full_name="Lead", role="TEACHER", subject_memberships={sid: "PHU_TRACH"})
        admin = AuthenticatedActor(user_id=u_admin, email=f"{u_admin}@ctu.edu.vn", full_name="Admin", role="ADMIN", subject_memberships={})

        up = upload_document_and_enqueue(db, actor=owner, subject_id=sid, file_name="scan_neg.pdf", mime_type="application/pdf", raw_bytes=_make_minimal_pdf_with_text([""]), storage=cas)
        db.commit()
        v1_id = up["document_version_id"]

        fake_ocr = {1: {"text": "def bad(): return 1", "structured_blocks": [{"block_type": "code", "label": "code", "text": "def bad(): return 1"}], "diagnostics": {"estimated_dpi": 200.0, "code_count": 1}}}
        with patch("v3_platform.ai_pipeline.ContentAddressedStorage", return_value=cas), patch(
            "v3_platform.ai_pipeline.unit_of_work", uow_fn
        ), patch("v3_platform.ai_pipeline._make_embedder", return_value=HashDenseEmbeddingProvider(dim=1024)), patch(
            "modules.ocr.docling_engine.ocr_pdf_pages_with_metadata", return_value=fake_ocr
        ):
            _run_claimed_doc_job(SessionLocal, up["job_id"])

        with SessionLocal() as db2:
            v1 = db2.get(V3DocumentVersion, v1_id)
            with pytest.raises(HTTPException) as exc404:
                ocr_review_source(db2, owner, "dver_nonexistent")
            assert exc404.value.status_code == 404

            with pytest.raises(HTTPException) as exc_peer:
                ocr_review_source(db2, peer, v1_id)
            assert exc_peer.value.status_code == 403

            with pytest.raises(HTTPException) as exc_adm:
                ocr_review_source(db2, admin, v1_id)
            assert exc_adm.value.status_code == 403

            _, src = ocr_review_source(db2, lead, v1_id)
            assert src.id == v1_id

            with pytest.raises(HTTPException) as exc_hash:
                confirm_transcript(db2, owner, v1_id, "0" * 64, "Valid transcript text", "Hiệu đính hợp lệ")
            assert exc_hash.value.status_code == 409

            with pytest.raises(HTTPException) as exc_reason:
                confirm_transcript(db2, owner, v1_id, v1.sha256_hash, "Valid transcript text", "abc")
            assert exc_reason.value.status_code == 422

            revoke_document_version(db2, actor=lead, document_version_id=v1_id, reason="Tài liệu scan sai phiên bản học kỳ")
            db2.commit()
            with pytest.raises(HTTPException) as exc_rev:
                ocr_review_source(db2, owner, v1_id)
            assert exc_rev.value.status_code == 409
            km_rev = get_knowledge_map(v1_id, actor=lead, db=db2)
            assert km_rev["is_revoked"] is True
            assert km_rev["evidence_eligible"] is False


def test_g02_t15_upload_validation_rejects_malformed_and_xxe_files():
    from fastapi import HTTPException
    from v3_platform.services import validate_upload_content

    # Bad PDF header
    with pytest.raises(HTTPException) as e1:
        validate_upload_content("pdf", b"NOT_A_PDF_HEADER")
    assert e1.value.status_code == 422

    # Binary NUL in text/md
    with pytest.raises(HTTPException) as e2:
        validate_upload_content("md", b"hello\x00world")
    assert e2.value.status_code == 422

    # Malformed DOCX
    with pytest.raises(HTTPException) as e3:
        validate_upload_content("docx", b"not a zip")
    assert e3.value.status_code == 422

    # XXE inside DOCX
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", '<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><doc>&xxe;</doc>')
    with pytest.raises(HTTPException) as e4:
        validate_upload_content("docx", buf.getvalue())
    assert e4.value.status_code == 422


def test_g02_t16_english_prose_with_for_and_while_not_false_positive_code():
    """Normal English prose using 'for' and 'while' must pass as AUTO_USABLE prose, not trip code detector."""
    en_prose = (
        "Lesson 4: Comparative Operating Systems.\n\n"
        "A page table maps virtual addresses to physical frames while preserving process isolation across tasks. "
        "This mechanism works efficiently for workloads that exhibit strong spatial locality during sequential scans."
    )
    res = assess_ocr_page_usability(
        text=en_prose,
        structured_blocks=[{"block_type": "prose", "label": "text", "text": en_prose}],
        diagnostics={
            "estimated_dpi": 300.0,
            "ocr_preset": "tesseract",
            "docling_status": "success",
            "docling_status_ok": True,
            "json_structure_valid": True,
            "structured_metadata_verified": True,
            "fallback_text_only": False,
            "visual_probe_ok": True,
            "edge_energy": 36.3,
            "edge_fg_mean": 200.6,
            "has_ruled_boxes": False,
            "table_count": 0,
            "picture_count": 0,
            "formula_count": 0,
            "code_count": 0,
        },
    )
    assert res["auto_usable"] is True, res["reasons"]
    assert res["reasons"] == []


def test_g02_t17_txt_mixed_prose_and_numbered_list_preserves_all_paragraphs(tmp_path: Path):
    """A single TXT block containing multiple prose paragraphs AND numbered steps must emit atomic KUs for BOTH."""
    txt = (
        "CHAPTER 1: FUNDAMENTALS\n\n"
        "A cache is defined as a high-speed storage layer that retains frequently accessed items.\n"
        "Condition: a cache hit occurs only when the requested key is currently resident.\n\n"
        "Replacement procedure:\n"
        "1. Probe the cache directory for the requested block identifier.\n"
        "2. Evict the least recently used entry if the directory is full.\n"
        "3. Load the missing block from backing storage and update metadata.\n\n"
        "Limitation: small caches suffer thrashing when the working set exceeds capacity.\n"
    )
    p = tmp_path / "mixed_txt.txt"
    p.write_text(txt, encoding="utf-8")
    parsed = TextParser().parse(
        p,
        ParseContext(document_id="d_mtxt", source_file_name=p.name, source_uri=str(p), mime_type="text/plain", document_type="txt"),
    )
    can = build_canonical_document(parsed, document_version_id="dv_mtxt")
    km = build_global_knowledge_map(can)
    types = [ku.knowledge_type for ku in km.knowledge_units]
    assert len(km.knowledge_units) >= 6
    assert "DEFINITION" in types
    assert types.count("PROCESS") >= 3
    assert types.count("CONSTRAINT") >= 2


def test_g02_t18_wrapped_pdf_lines_reflowed_into_intact_sentences(tmp_path: Path):
    """Hard-wrapped PDF lines inside a single paragraph must be reflowed before sentence/facet extraction."""
    wrapped_pdf_text = (
        "Market structures are classified into perfect competition,\n"
        "monopolistic competition, oligopoly, and pure monopoly.\n"
        "Condition: break-even output satisfies Q_be = FC / (P - VC) provided that price exceeds variable cost."
    )
    p = tmp_path / "wrapped.pdf"
    p.write_bytes(_make_minimal_pdf_with_text([wrapped_pdf_text]))
    parsed = PdfParser().parse(
        p,
        ParseContext(document_id="d_wrap", source_file_name=p.name, source_uri=str(p), mime_type="application/pdf", document_type="pdf"),
    )
    can = build_canonical_document(parsed, document_version_id="dv_wrap")
    km = build_global_knowledge_map(can)
    all_facts = " ".join(" ".join(ku.atomic_facts) for ku in km.knowledge_units).lower()
    assert "perfect competition" in all_facts and "pure monopoly" in all_facts
    types = {ku.knowledge_type for ku in km.knowledge_units}
    assert "CLASSIFICATION" in types
    assert "FORMULA" in types and "CONSTRAINT" in types


# ==============================================================================
# G02 RUN 2 — P0-01 & P1-01 FAIL-CLOSED OCR CONTRACT, VISUAL DIAGNOSTICS & PG17 TESTS (T19-T24)
# ==============================================================================


def test_g02_t19_structured_ocr_failure_fallback_long_text_quarantined_fail_closed(tmp_path: Path):
    """P0-01: When structured OCR raises and text-only fallback returns long readable prose, MUST fail CLOSED to NEEDS_REVIEW."""
    from v3_platform.ai_pipeline import _extract_scan_pages

    pdf_bytes = _make_minimal_pdf_with_text([""])
    p_path = tmp_path / "scan_fallback_p0_01.pdf"
    p_path.write_bytes(pdf_bytes)
    ctx_parse = ParseContext(
        document_id="doc_fb",
        source_file_name=p_path.name,
        source_uri=str(p_path),
        mime_type="application/pdf",
        document_type="pdf",
    )
    parsed = PdfParser().parse(p_path, ctx_parse)

    class _NoopJobCtx:
        def check_aborted(self) -> None:
            return None

    long_fallback_prose = (
        "Chương 2: Giao tác và kiểm soát đồng thời trong cơ sở dữ liệu quan hệ.\n"
        "Mọi giao tác phải thỏa mãn bốn tính chất nguyên tử, nhất quán, cô lập và bền vững trong quá trình thực thi. "
        "Khi có sự cố mất điện đột ngột, nhật ký ghi trước đảm bảo dữ liệu đã cam kết không bao giờ bị mất."
    )
    fake_vis = {"visual_probe_ok": True, "edge_energy": 36.5, "edge_fg_mean": 195.0, "has_ruled_boxes": False}

    with patch("modules.ocr.docling_engine.ocr_pdf_pages_with_metadata", side_effect=RuntimeError("Docling JSON timeout")), patch(
        "v3_platform.ai_pipeline._call_docling_ocr_if_needed", return_value=(long_fallback_prose, False)
    ), patch("modules.documents.ingest.quality.estimate_pdf_page_dpi", return_value=200.0), patch(
        "modules.documents.ingest.quality._estimate_scan_blur_and_grid", return_value=fake_vis
    ):
        pages_for_review = _extract_scan_pages(p_path, parsed, ctx_parse, _NoopJobCtx())

    assert pages_for_review == [1], "Fallback text-only OCR MUST NEVER pass as AUTO_USABLE!"
    unit = parsed.units[0]
    assert unit.quality["status"] == "needs_review"
    usability = unit.quality["ocr_usability"]
    assert usability["auto_usable"] is False
    assert usability["decision"] == "QUARANTINED"
    assert "OCR_TEXT_ONLY_FALLBACK_UNVERIFIED_STRUCTURE" in usability["reasons"]
    assert "OCR_STRUCTURED_METADATA_UNVERIFIED" in usability["reasons"]
    assert "OCR_RICH_CONTENT_COUNTS_UNKNOWN" in usability["reasons"]
    # Fallback text is STILL preserved in unit.raw_text for lecturer review/correction
    assert "nguyên tử" in unit.raw_text


@pytest.mark.parametrize(
    "case_name,payload,expected_reason_substr",
    [
        (
            "docling_status_failure_with_text",
            {
                "status": "failure",
                "document": {
                    "md_content": "Long readable academic prose returned despite Docling reporting status failure across pages.",
                    "json_content": {"texts": [{"label": "text", "text": "Long readable prose."}], "tables": [], "pictures": []},
                },
            },
            "DOCLING_STATUS_NOT_SUCCESS",
        ),
        (
            "docling_status_partial_success",
            {
                "status": "partial_success",
                "document": {
                    "md_content": "Long readable academic prose returned with partial_success where layout structure may be incomplete.",
                    "json_content": {"texts": [{"label": "text", "text": "Long readable prose."}], "tables": [], "pictures": []},
                },
            },
            "DOCLING_STATUS_NOT_SUCCESS",
        ),
        (
            "docling_json_malformed_string",
            {
                "status": "success",
                "document": {
                    "md_content": "Long readable academic prose returned while json_content is malformed invalid json string.",
                    "json_content": "{broken-json",
                },
            },
            "DOCLING_JSON_STRUCTURE_MISSING_OR_MALFORMED",
        ),
        (
            "docling_json_missing_texts_list",
            {
                "status": "success",
                "document": {
                    "md_content": "Long readable academic prose returned while json_content lacks a valid texts array.",
                    "json_content": {"tables": [], "pictures": []},
                },
            },
            "DOCLING_JSON_STRUCTURE_MISSING_OR_MALFORMED",
        ),
    ],
)
def test_g02_t20_docling_http200_failure_partial_or_malformed_json_not_auto_usable(tmp_path: Path, case_name, payload, expected_reason_substr):
    """P0-01: HTTP 200 with Docling status!=success or malformed/missing JSON must mark counts None (UNKNOWN) and QUARANTINE."""
    pdf_path = tmp_path / f"{case_name}.pdf"
    pdf_path.write_bytes(_make_minimal_pdf_with_text(["Page 1"]))

    class _FakeResp:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return payload

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url: str, files: Any = None, data: Any = None):
            return _FakeResp()

    with patch("httpx.Client", _FakeClient):
        out = ocr_pdf_pages_with_metadata(str(pdf_path), [1], docling_url="http://docling:5001")

    diag = out[1]["diagnostics"]
    assert diag["structured_metadata_verified"] is False
    # Counts MUST be None (UNKNOWN), NEVER 0 (VERIFIED_ABSENT)!
    for k in ("table_count", "picture_count", "formula_count", "code_count"):
        assert diag[k] is None, f"{case_name}: {k} was {diag[k]!r}, expected None"

    # Even with valid 200 DPI + sharp visual diagnostics, usability gate MUST fail closed!
    diag_with_visual = {**diag, "estimated_dpi": 200.0, "visual_probe_ok": True, "edge_energy": 36.0, "edge_fg_mean": 195.0, "has_ruled_boxes": False}
    ass = assess_ocr_page_usability(
        text=out[1]["text"],
        structured_blocks=out[1]["structured_blocks"],
        diagnostics=diag_with_visual,
    )
    assert ass["auto_usable"] is False, f"{case_name} leaked into AUTO_USABLE!"
    assert ass["decision"] == "QUARANTINED"
    assert any(expected_reason_substr in r for r in ass["reasons"]), ass["reasons"]
    assert "OCR_STRUCTURED_METADATA_UNVERIFIED" in ass["reasons"]
    assert "OCR_RICH_CONTENT_COUNTS_UNKNOWN" in ass["reasons"]


def test_g02_t21_missing_dpi_unavailable_visual_or_zero_edge_energy_fail_closed():
    """P1-01: Missing DPI, unavailable visual diagnostics, edge_energy=0, or blurred strokes MUST fail closed."""
    clean_prose = (
        "Virtual memory separates a process logical address space from physical random access memory frames. "
        "A page table maps virtual page numbers to physical frames transparently under operating system control."
    )
    base_verified_meta = {
        "docling_status": "success",
        "docling_status_ok": True,
        "json_structure_valid": True,
        "structured_metadata_verified": True,
        "fallback_text_only": False,
        "table_count": 0,
        "picture_count": 0,
        "formula_count": 0,
        "code_count": 0,
    }

    # Case A: Missing DPI + unavailable visual diagnostics -> QUARANTINED
    r_missing = assess_ocr_page_usability(text=clean_prose, structured_blocks=[], diagnostics=dict(base_verified_meta))
    assert r_missing["auto_usable"] is False
    assert "SCAN_DPI_UNKNOWN" in r_missing["reasons"]
    assert "VISUAL_DIAGNOSTICS_UNAVAILABLE" in r_missing["reasons"]

    # Case B: edge_energy=0 + estimated_dpi=200 -> QUARANTINED
    r_zero_edge = assess_ocr_page_usability(
        text=clean_prose,
        structured_blocks=[],
        diagnostics={**base_verified_meta, "estimated_dpi": 200.0, "visual_probe_ok": True, "edge_energy": 0.0, "edge_fg_mean": 0.0, "has_ruled_boxes": False},
    )
    assert r_zero_edge["auto_usable"] is False
    assert any("SCAN_IMAGE_BLUR_OR_LOW_EDGE_ENERGY" in r for r in r_zero_edge["reasons"])

    # Case C: High DPI 200, moderate edge_energy=25.0, but blurred stroke edge_fg_mean=95.0 < 135.0 -> QUARANTINED
    r_blur_stroke = assess_ocr_page_usability(
        text=clean_prose,
        structured_blocks=[],
        diagnostics={**base_verified_meta, "estimated_dpi": 200.0, "visual_probe_ok": True, "edge_energy": 25.0, "edge_fg_mean": 95.0, "has_ruled_boxes": False},
    )
    assert r_blur_stroke["auto_usable"] is False
    assert any("SCAN_STROKE_BLUR_DETECTED" in r for r in r_blur_stroke["reasons"])


def test_g02_t22_high_dpi_blurred_vs_clear_scan_same_200dpi_routing():
    """P1-01: At identical 200 DPI, clear sharp scan passes AUTO_USABLE while blurred 200 DPI scan is QUARANTINED."""
    clean_prose = (
        "Relational database indexing accelerates lookup operations over large tables using balanced search trees. "
        "Clustered indexes determine physical row order on storage pages while secondary indexes reference primary keys."
    )
    base_verified = {
        "docling_status": "success",
        "docling_status_ok": True,
        "json_structure_valid": True,
        "structured_metadata_verified": True,
        "fallback_text_only": False,
        "table_count": 0,
        "picture_count": 0,
        "formula_count": 0,
        "code_count": 0,
    }
    try:
        from PIL import ImageFilter
        import pypdfium2 as pdfium

        vec_bytes = _make_minimal_pdf_with_text([clean_prose])
        pdf = pdfium.PdfDocument(vec_bytes)
        try:
            pil_clear = pdf[0].render(scale=200.0 / 72.0).to_pil().convert("RGB")
        finally:
            pdf.close()
        buf_clear = io.BytesIO()
        pil_clear.save(buf_clear, format="PDF", resolution=200.0)
        clear_scan_pdf = buf_clear.getvalue()

        pil_blur = pil_clear.filter(ImageFilter.GaussianBlur(radius=2.2))
        buf_blur = io.BytesIO()
        pil_blur.save(buf_blur, format="PDF", resolution=200.0)
        blur_scan_pdf = buf_blur.getvalue()

        res_clear = assess_ocr_page_usability(text=clean_prose, structured_blocks=[], diagnostics=dict(base_verified), raw_pdf_bytes=clear_scan_pdf)
        res_blur = assess_ocr_page_usability(text=clean_prose, structured_blocks=[], diagnostics=dict(base_verified), raw_pdf_bytes=blur_scan_pdf)
        assert res_clear["estimated_dpi"] == 200.0
        assert res_blur["estimated_dpi"] == 200.0
        assert res_clear["auto_usable"] is True, res_clear["reasons"]
        assert res_blur["auto_usable"] is False
        assert any("BLUR" in r for r in res_blur["reasons"]), res_blur["reasons"]
    except ImportError:
        # Host Windows without pypdfium2: verify identical routing using measured calibration visual profiles
        res_clear = assess_ocr_page_usability(
            text=clean_prose,
            structured_blocks=[],
            diagnostics={**base_verified, "estimated_dpi": 200.0, "visual_probe_ok": True, "edge_energy": 37.5, "edge_fg_mean": 194.5, "has_ruled_boxes": False},
        )
        res_blur = assess_ocr_page_usability(
            text=clean_prose,
            structured_blocks=[],
            diagnostics={**base_verified, "estimated_dpi": 200.0, "visual_probe_ok": True, "edge_energy": 19.4, "edge_fg_mean": 78.3, "has_ruled_boxes": False},
        )
        assert res_clear["auto_usable"] is True
        assert res_blur["auto_usable"] is False
        assert any("BLUR" in r for r in res_blur["reasons"])


@pytest.mark.skipif(not _HAS_PG_TEST_DB, reason="Requires isolated PostgreSQL 17 TEST_DATABASE_URL (run in Docker PG17)")
def test_g02_t23_pg17_ocr_fallback_quarantine_zero_eligible_chunks_embeddings_kus(tmp_path: Path):
    """P0-01 PG17 persistence: Structured OCR failure with long text fallback MUST persist NEEDS_REVIEW with 0 chunks/embeddings/KUs."""
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from modules.rag.hybrid_v3 import HashDenseEmbeddingProvider
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.db import Base
    from v3_platform.models import (
        V3Chunk,
        V3DocumentVersion,
        V3KnowledgeUnit,
        V3OrgUnit,
        V3Program,
        V3Subject,
        V3SubjectMembership,
        V3User,
    )
    from v3_platform.router import get_knowledge_map, preview_transcript
    from v3_platform.services import upload_document_and_enqueue
    from v3_platform.storage import ContentAddressedStorage

    engine = create_engine(os.environ["TEST_DATABASE_URL"], future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    cas = ContentAddressedStorage(base_dir=tmp_path / "cas")
    uow_fn = _pg_uow_factory(SessionLocal)

    uid = f"u_fb_{uuid4().hex[:8]}"
    sid = f"subj_fb_{uuid4().hex[:8]}"
    oid = f"org_fb_{uuid4().hex[:8]}"
    pid = f"prog_fb_{uuid4().hex[:8]}"
    scan_pdf = _make_minimal_pdf_with_text([""])

    with SessionLocal() as db:
        db.add(V3OrgUnit(id=oid, code=f"C_{oid[-4:]}", name="CNTT", unit_type="SCHOOL"))
        db.flush()
        db.add(V3Program(id=pid, code=f"P_{pid[-4:]}", name="KHMT", org_unit_id=oid))
        db.add(V3User(id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV Fallback", role="TEACHER"))
        db.flush()
        db.add(V3Subject(id=sid, code=f"CT_{sid[-4:]}", name="CSDL FB", program_id=pid, org_unit_id=oid, status="HOAT_DONG"))
        db.flush()
        db.add(V3SubjectMembership(id=f"mem_{uuid4().hex[:8]}", subject_id=sid, user_id=uid, member_role="PHU_TRACH", is_active=True))
        db.commit()

        actor = AuthenticatedActor(user_id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV Fallback", role="TEACHER", subject_memberships={sid: "PHU_TRACH"})
        up = upload_document_and_enqueue(db, actor=actor, subject_id=sid, file_name="scan_fb.pdf", mime_type="application/pdf", raw_bytes=scan_pdf, storage=cas)
        db.commit()
        v1_id = up["document_version_id"]

        long_fb = (
            "Chương 1: Kiến trúc bộ nhớ ảo.\n"
            "Bộ nhớ ảo tách biệt không gian địa chỉ logic của tiến trình khỏi bộ nhớ vật lý thực tế để bảo vệ tiến trình."
        )
        fake_vis = {"visual_probe_ok": True, "edge_energy": 36.0, "edge_fg_mean": 195.0, "has_ruled_boxes": False}
        with patch("v3_platform.ai_pipeline.ContentAddressedStorage", return_value=cas), patch(
            "v3_platform.ai_pipeline.unit_of_work", uow_fn
        ), patch("v3_platform.ai_pipeline._make_embedder", return_value=HashDenseEmbeddingProvider(dim=1024)), patch(
            "modules.ocr.docling_engine.ocr_pdf_pages_with_metadata", side_effect=RuntimeError("Docling JSON failed")
        ), patch("v3_platform.ai_pipeline._call_docling_ocr_if_needed", return_value=(long_fb, False)), patch(
            "modules.documents.ingest.quality.estimate_pdf_page_dpi", return_value=200.0
        ), patch("modules.documents.ingest.quality._estimate_scan_blur_and_grid", return_value=fake_vis):
            _run_claimed_doc_job(SessionLocal, up["job_id"])

        with SessionLocal() as db2:
            v1 = db2.get(V3DocumentVersion, v1_id)
            assert v1.parse_status == "NEEDS_REVIEW"
            assert db2.execute(select(V3Chunk).where(V3Chunk.document_version_id == v1_id)).scalars().all() == []
            assert db2.execute(select(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == v1_id)).scalars().all() == []
            km = get_knowledge_map(v1_id, actor=actor, db=db2)
            assert km["evidence_eligible"] is False and km["count"] == 0
            prev = preview_transcript(v1_id, actor=actor, db=db2)
            assert "Bộ nhớ ảo" in prev["transcript"]
            assert prev["pages"] == [1]
            assert any("FALLBACK" in r for r in prev["quarantine_reasons"].get("1", []))


@pytest.mark.skipif(not _HAS_PG_TEST_DB, reason="Requires isolated PostgreSQL 17 TEST_DATABASE_URL (run in Docker PG17)")
def test_g02_t24_pg17_normal_clear_ocr_auto_usable_and_lecturer_transcript_v2_working(tmp_path: Path):
    """Verify normal-path clear 200 DPI OCR -> READY (AUTO_USABLE) AND blurred scan -> NEEDS_REVIEW -> lecturer v2 READY."""
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from modules.rag.hybrid_v3 import HashDenseEmbeddingProvider
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.db import Base
    from v3_platform.models import (
        V3Chunk,
        V3DocumentVersion,
        V3KnowledgeUnit,
        V3OrgUnit,
        V3Program,
        V3Subject,
        V3SubjectMembership,
        V3User,
    )
    from v3_platform.services import confirm_transcript, upload_document_and_enqueue
    from v3_platform.storage import ContentAddressedStorage

    engine = create_engine(os.environ["TEST_DATABASE_URL"], future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    cas = ContentAddressedStorage(base_dir=tmp_path / "cas")
    uow_fn = _pg_uow_factory(SessionLocal)

    uid = f"u_ok_{uuid4().hex[:8]}"
    sid = f"subj_ok_{uuid4().hex[:8]}"
    oid = f"org_ok_{uuid4().hex[:8]}"
    pid = f"prog_ok_{uuid4().hex[:8]}"
    scan_pdf = _make_minimal_pdf_with_text([""])

    with SessionLocal() as db:
        db.add(V3OrgUnit(id=oid, code=f"C_{oid[-4:]}", name="CNTT", unit_type="SCHOOL"))
        db.flush()
        db.add(V3Program(id=pid, code=f"P_{pid[-4:]}", name="KHMT", org_unit_id=oid))
        db.add(V3User(id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV Normal", role="TEACHER"))
        db.flush()
        db.add(V3Subject(id=sid, code=f"CT_{sid[-4:]}", name="OS", program_id=pid, org_unit_id=oid, status="HOAT_DONG"))
        db.flush()
        db.add(V3SubjectMembership(id=f"mem_{uuid4().hex[:8]}", subject_id=sid, user_id=uid, member_role="PHU_TRACH", is_active=True))
        db.commit()

        actor = AuthenticatedActor(user_id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV Normal", role="TEACHER", subject_memberships={sid: "PHU_TRACH"})
        up_clear = upload_document_and_enqueue(db, actor=actor, subject_id=sid, file_name="clear_scan.pdf", mime_type="application/pdf", raw_bytes=scan_pdf, storage=cas)
        up_blur = upload_document_and_enqueue(db, actor=actor, subject_id=sid, file_name="blur_scan.pdf", mime_type="application/pdf", raw_bytes=scan_pdf, storage=cas)
        db.commit()

        verified_clear_ocr = {
            1: {
                "text": (
                    "Chương 1: Kiến trúc hệ điều hành.\n"
                    "Tiến trình là một chương trình đang thực thi có không gian địa chỉ và trạng thái thanh ghi riêng biệt. "
                    "Hệ điều hành chuyển ngữ cảnh giữa các tiến trình thông qua khối điều khiển tiến trình PCB."
                ),
                "structured_blocks": [{"block_type": "prose", "label": "text", "text": "Clean prose"}],
                "diagnostics": {
                    "estimated_dpi": 200.0,
                    "ocr_preset": "tesseract",
                    "docling_status": "success",
                    "docling_status_ok": True,
                    "json_structure_valid": True,
                    "structured_metadata_verified": True,
                    "fallback_text_only": False,
                    "table_count": 0,
                    "picture_count": 0,
                    "formula_count": 0,
                    "code_count": 0,
                },
            }
        }
        with patch("v3_platform.ai_pipeline.ContentAddressedStorage", return_value=cas), patch(
            "v3_platform.services.ContentAddressedStorage", return_value=cas
        ), patch("v3_platform.ai_pipeline.unit_of_work", uow_fn), patch(
            "v3_platform.ai_pipeline._make_embedder", return_value=HashDenseEmbeddingProvider(dim=1024)
        ), patch("modules.ocr.docling_engine.ocr_pdf_pages_with_metadata", return_value=verified_clear_ocr), patch(
            "modules.documents.ingest.quality.estimate_pdf_page_dpi", return_value=200.0
        ):
            # 1. Clear sharp 200 DPI scan -> READY automatically
            with patch(
                "modules.documents.ingest.quality._estimate_scan_blur_and_grid",
                return_value={"visual_probe_ok": True, "edge_energy": 36.2, "edge_fg_mean": 193.0, "has_ruled_boxes": False},
            ):
                _run_claimed_doc_job(SessionLocal, up_clear["job_id"])

            # 2. Blurred 200 DPI scan -> NEEDS_REVIEW -> lecturer confirms v2 -> READY
            with patch(
                "modules.documents.ingest.quality._estimate_scan_blur_and_grid",
                return_value={"visual_probe_ok": True, "edge_energy": 19.1, "edge_fg_mean": 77.5, "has_ruled_boxes": False},
            ):
                _run_claimed_doc_job(SessionLocal, up_blur["job_id"])

            with SessionLocal() as db2:
                dv_clear = db2.get(V3DocumentVersion, up_clear["document_version_id"])
                dv_blur = db2.get(V3DocumentVersion, up_blur["document_version_id"])
                assert dv_clear.parse_status == "READY"
                assert len(db2.execute(select(V3Chunk).where(V3Chunk.document_version_id == dv_clear.id)).scalars().all()) >= 1
                assert len(db2.execute(select(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == dv_clear.id)).scalars().all()) >= 1
                assert dv_blur.parse_status == "NEEDS_REVIEW"
                assert db2.execute(select(V3Chunk).where(V3Chunk.document_version_id == dv_blur.id)).scalars().all() == []

                c_res = confirm_transcript(
                    db2,
                    actor,
                    dv_blur.id,
                    dv_blur.sha256_hash,
                    "# Kiến trúc hệ điều hành\n\nTiến trình là một chương trình đang thực thi trong bộ nhớ chính.\n",
                    "Hiệu đính bản scan bị mờ 200 DPI",
                )
                db2.commit()
            _run_claimed_doc_job(SessionLocal, c_res["job_id"])
            with SessionLocal() as db3:
                assert db3.get(V3DocumentVersion, up_blur["document_version_id"]).parse_status == "NEEDS_REVIEW"
                dv_v2 = db3.get(V3DocumentVersion, c_res["document_version_id"])
                assert dv_v2.parse_status == "READY"
                assert len(db3.execute(select(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == dv_v2.id)).scalars().all()) >= 1


@pytest.mark.parametrize(
    ("case_name", "json_content", "expected_err_substr"),
    [
        (
            "missing_tables_and_pictures",
            {"texts": [{"label": "text", "text": "Clean academic prose paragraph."}]},
            "DOCLING_JSON_MISSING_KEY:tables",
        ),
        (
            "missing_pictures_only",
            {"texts": [{"label": "text", "text": "Clean academic prose paragraph."}], "tables": []},
            "DOCLING_JSON_MISSING_KEY:pictures",
        ),
        (
            "empty_texts_with_nonempty_markdown",
            {"texts": [], "tables": [], "pictures": []},
            "DOCLING_STRUCTURED_TEXTS_EMPTY_FOR_NONEMPTY_MARKDOWN",
        ),
        (
            "texts_contains_non_object_items",
            {"texts": [None, 42], "tables": [], "pictures": []},
            "DOCLING_TEXTS_ITEM_NOT_OBJECT",
        ),
        (
            "texts_item_missing_label",
            {"texts": [{"text": "No label field present"}], "tables": [], "pictures": []},
            "DOCLING_TEXTS_ITEM_MISSING_LABEL",
        ),
        (
            "malformed_tables_collection_type",
            {"texts": [{"label": "text", "text": "Clean"}], "tables": "not-a-list", "pictures": []},
            "DOCLING_JSON_INVALID_TYPE:tables",
        ),
        (
            "malformed_pictures_item_not_object",
            {"texts": [{"label": "text", "text": "Clean"}], "tables": [], "pictures": ["bad-pic-entry"]},
            "DOCLING_PICTURES_ITEM_NOT_OBJECT",
        ),
    ],
)
def test_g02_t25_docling_strict_structured_collection_validation_and_positive_control(
    tmp_path: Path, case_name: str, json_content: dict[str, Any], expected_err_substr: str
):
    """P0-02: Missing tables/pictures, empty texts for non-empty MD, non-object items, or malformed collections MUST fail closed; valid Docling JSON MUST pass AUTO_USABLE."""
    pdf_path = tmp_path / f"t25_{case_name}.pdf"
    pdf_path.write_bytes(_make_minimal_pdf_with_text(["Page 1"]))
    clean_md = (
        "Bài 1: Nguyên lý lập lịch tiến trình trong hệ điều hành hiện đại.\n"
        "Bộ lập lịch CPU lựa chọn tiến trình sẵn sàng từ hàng đợi để phân bổ tài nguyên xử lý một cách công bằng và hiệu quả."
    )

    def _run_with_payload(payload: dict[str, Any]) -> dict[int, dict[str, Any]]:
        class _Resp:
            status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, Any]:
                return payload

        class _Client:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def post(self, url: str, files: Any = None, data: Any = None):
                return _Resp()

        with patch("httpx.Client", _Client):
            return ocr_pdf_pages_with_metadata(str(pdf_path), [1], docling_url="http://docling:5001")

    # 1. Negative case: malformed/incomplete json_content -> UNKNOWN counts (None) & QUARANTINED
    out_bad = _run_with_payload({"status": "success", "document": {"md_content": clean_md, "json_content": json_content}})
    diag_bad = out_bad[1]["diagnostics"]
    assert diag_bad["json_structure_valid"] is False
    assert diag_bad["structured_metadata_verified"] is False
    assert any(expected_err_substr in e for e in diag_bad.get("structured_validation_errors", [])), diag_bad
    for k in ("table_count", "picture_count", "formula_count", "code_count"):
        assert diag_bad[k] is None, f"{case_name}: {k} must be None (UNKNOWN), got {diag_bad[k]!r}"

    ass_bad = assess_ocr_page_usability(
        text=out_bad[1]["text"],
        structured_blocks=out_bad[1]["structured_blocks"],
        diagnostics={
            **diag_bad,
            "estimated_dpi": 200.0,
            "visual_probe_ok": True,
            "edge_energy": 36.5,
            "edge_fg_mean": 195.0,
            "has_ruled_boxes": False,
        },
    )
    assert ass_bad["auto_usable"] is False, f"{case_name} leaked to AUTO_USABLE!"
    assert ass_bad["decision"] == "QUARANTINED"
    assert "DOCLING_JSON_STRUCTURE_MISSING_OR_MALFORMED" in ass_bad["reasons"]
    assert "OCR_STRUCTURED_METADATA_UNVERIFIED" in ass_bad["reasons"]
    assert "OCR_RICH_CONTENT_COUNTS_UNKNOWN" in ass_bad["reasons"]

    # 2. Positive control: valid pinned Docling response -> verified counts=0 & AUTO_USABLE
    valid_json = {
        "schema_name": "DoclingDocument",
        "body": {"children": []},
        "texts": [
            {"label": "section_header", "text": "Bài 1: Nguyên lý lập lịch tiến trình trong hệ điều hành hiện đại."},
            {"label": "text", "text": "Bộ lập lịch CPU lựa chọn tiến trình sẵn sàng từ hàng đợi để phân bổ tài nguyên xử lý."},
        ],
        "tables": [],
        "pictures": [],
    }
    out_ok = _run_with_payload({"status": "success", "document": {"md_content": clean_md, "json_content": valid_json}})
    diag_ok = out_ok[1]["diagnostics"]
    assert diag_ok["json_structure_valid"] is True
    assert diag_ok["structured_metadata_verified"] is True
    assert diag_ok["structured_validation_errors"] == []
    for k in ("table_count", "picture_count", "formula_count", "code_count"):
        assert diag_ok[k] == 0

    ass_ok = assess_ocr_page_usability(
        text=out_ok[1]["text"],
        structured_blocks=out_ok[1]["structured_blocks"],
        diagnostics={
            **diag_ok,
            "estimated_dpi": 200.0,
            "visual_probe_ok": True,
            "edge_energy": 36.5,
            "edge_fg_mean": 195.0,
            "has_ruled_boxes": False,
        },
    )
    assert ass_ok["auto_usable"] is True, ass_ok["reasons"]
    assert ass_ok["decision"] == "AUTO_USABLE"


def test_g02_t26_visual_diagnostics_finite_validation_and_positive_control():
    """Visual diagnostics: missing/None/NaN/Inf/malformed edge_fg_mean, edge_energy, has_ruled_boxes, or DPI MUST fail closed; valid sharp scan MUST pass AUTO_USABLE."""
    clean_prose = (
        "Transaction isolation levels in relational databases control visibility anomalies such as dirty reads, "
        "non-repeatable reads, and phantom reads while preserving serializability guarantees under strict locking."
    )
    base_ok = {
        "docling_status": "success",
        "docling_status_ok": True,
        "json_structure_valid": True,
        "structured_metadata_verified": True,
        "fallback_text_only": False,
        "table_count": 0,
        "picture_count": 0,
        "formula_count": 0,
        "code_count": 0,
        "estimated_dpi": 200.0,
        "visual_probe_ok": True,
        "edge_energy": 36.2,
        "edge_fg_mean": 194.0,
        "has_ruled_boxes": False,
    }

    # Positive control: sharp finite diagnostics -> AUTO_USABLE
    pos = assess_ocr_page_usability(text=clean_prose, structured_blocks=[], diagnostics=dict(base_ok))
    assert pos["auto_usable"] is True, pos["reasons"]
    assert pos["decision"] == "AUTO_USABLE"

    # Negative cases: missing/None/NaN/Inf/negative/wrong-type MUST fail closed
    bad_cases = [
        ("missing_edge_fg_mean", {k: v for k, v in base_ok.items() if k != "edge_fg_mean"}, "VISUAL_DIAGNOSTICS_MALFORMED:edge_fg_mean"),
        ("none_edge_fg_mean", {**base_ok, "edge_fg_mean": None}, "VISUAL_DIAGNOSTICS_MALFORMED:edge_fg_mean"),
        ("nan_edge_fg_mean", {**base_ok, "edge_fg_mean": float("nan")}, "VISUAL_DIAGNOSTICS_MALFORMED:edge_fg_mean"),
        ("inf_edge_fg_mean", {**base_ok, "edge_fg_mean": float("inf")}, "VISUAL_DIAGNOSTICS_MALFORMED:edge_fg_mean"),
        ("neginf_edge_fg_mean", {**base_ok, "edge_fg_mean": float("-inf")}, "VISUAL_DIAGNOSTICS_MALFORMED:edge_fg_mean"),
        ("nan_edge_energy", {**base_ok, "edge_energy": float("nan")}, "VISUAL_DIAGNOSTICS_MALFORMED:edge_energy"),
        ("inf_edge_energy", {**base_ok, "edge_energy": float("inf")}, "VISUAL_DIAGNOSTICS_MALFORMED:edge_energy"),
        ("negative_edge_energy", {**base_ok, "edge_energy": -10.0}, "VISUAL_DIAGNOSTICS_MALFORMED:edge_energy"),
        ("malformed_has_ruled_boxes_none", {**base_ok, "has_ruled_boxes": None}, "VISUAL_DIAGNOSTICS_MALFORMED:has_ruled_boxes"),
        ("malformed_has_ruled_boxes_str", {**base_ok, "has_ruled_boxes": "false"}, "VISUAL_DIAGNOSTICS_MALFORMED:has_ruled_boxes"),
        ("nan_dpi", {**base_ok, "estimated_dpi": float("nan")}, "SCAN_DPI_UNKNOWN"),
        ("inf_dpi", {**base_ok, "estimated_dpi": float("inf")}, "SCAN_DPI_UNKNOWN"),
    ]
    for label, diag_bad, expected_reason in bad_cases:
        res = assess_ocr_page_usability(text=clean_prose, structured_blocks=[], diagnostics=diag_bad)
        assert res["auto_usable"] is False, f"{label} leaked into AUTO_USABLE!"
        assert res["decision"] == "QUARANTINED"
        assert expected_reason in res["reasons"], f"{label}: {res['reasons']}"


@pytest.mark.skipif(not _HAS_PG_TEST_DB, reason="Requires isolated PostgreSQL 17 TEST_DATABASE_URL (run in Docker PG17)")
def test_g02_t27_pg17_malformed_structured_ocr_pipeline_quarantine_and_lecturer_v2(tmp_path: Path):
    """P0-02 PG17 actual pipeline routing: HTTP 200 Docling missing tables/pictures or invalid texts routes v1 to NEEDS_REVIEW with 0 chunks/embeddings/KUs, preserves transcript for review, and allows lecturer v2 READY."""
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from modules.rag.hybrid_v3 import HashDenseEmbeddingProvider
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.db import Base
    from v3_platform.models import (
        V3Chunk,
        V3DocumentVersion,
        V3KnowledgeUnit,
        V3OrgUnit,
        V3Program,
        V3Subject,
        V3SubjectMembership,
        V3User,
    )
    from v3_platform.router import get_knowledge_map, preview_transcript
    from v3_platform.services import confirm_transcript, upload_document_and_enqueue
    from v3_platform.storage import ContentAddressedStorage

    engine = create_engine(os.environ["TEST_DATABASE_URL"], future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    cas = ContentAddressedStorage(base_dir=tmp_path / "cas")
    uow_fn = _pg_uow_factory(SessionLocal)

    uid = f"u_m27_{uuid4().hex[:8]}"
    sid = f"subj_m27_{uuid4().hex[:8]}"
    oid = f"org_m27_{uuid4().hex[:8]}"
    pid = f"prog_m27_{uuid4().hex[:8]}"
    scan_pdf = _make_minimal_pdf_with_text([""])

    malformed_docling_payload = {
        "status": "success",
        "document": {
            "md_content": (
                "Chương 2: Hàng đợi và ngăn xếp trong cấu trúc dữ liệu.\n"
                "Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước LIFO còn hàng đợi hoạt động theo nguyên tắc vào trước ra trước FIFO."
            ),
            # Missing tables & pictures AND texts contains non-object items!
            "json_content": {"texts": [None, 42]},
        },
    }

    class _FakeResp:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return malformed_docling_payload

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url: str, files: Any = None, data: Any = None):
            return _FakeResp()

    with SessionLocal() as db:
        db.add(V3OrgUnit(id=oid, code=f"C_{oid[-4:]}", name="CNTT", unit_type="SCHOOL"))
        db.flush()
        db.add(V3Program(id=pid, code=f"P_{pid[-4:]}", name="KHMT", org_unit_id=oid))
        db.add(V3User(id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV T27", role="TEACHER"))
        db.flush()
        db.add(V3Subject(id=sid, code=f"CT_{sid[-4:]}", name="CTDL T27", program_id=pid, org_unit_id=oid, status="HOAT_DONG"))
        db.flush()
        db.add(V3SubjectMembership(id=f"mem_{uuid4().hex[:8]}", subject_id=sid, user_id=uid, member_role="PHU_TRACH", is_active=True))
        db.commit()

        actor = AuthenticatedActor(user_id=uid, email=f"{uid}@ctu.edu.vn", full_name="GV T27", role="TEACHER", subject_memberships={sid: "PHU_TRACH"})
        up = upload_document_and_enqueue(db, actor=actor, subject_id=sid, file_name="scan_malformed_meta.pdf", mime_type="application/pdf", raw_bytes=scan_pdf, storage=cas)
        db.commit()
        v1_id = up["document_version_id"]

        fake_vis = {"visual_probe_ok": True, "edge_energy": 37.0, "edge_fg_mean": 196.0, "has_ruled_boxes": False}
        with patch("v3_platform.ai_pipeline.ContentAddressedStorage", return_value=cas), patch(
            "v3_platform.services.ContentAddressedStorage", return_value=cas
        ), patch("v3_platform.ai_pipeline.unit_of_work", uow_fn), patch(
            "v3_platform.ai_pipeline._make_embedder", return_value=HashDenseEmbeddingProvider(dim=1024)
        ), patch("httpx.Client", _FakeClient), patch(
            "modules.documents.ingest.quality.estimate_pdf_page_dpi", return_value=200.0
        ), patch("modules.documents.ingest.quality._estimate_scan_blur_and_grid", return_value=fake_vis):
            _run_claimed_doc_job(SessionLocal, up["job_id"])

            with SessionLocal() as db2:
                v1 = db2.get(V3DocumentVersion, v1_id)
                assert v1.parse_status == "NEEDS_REVIEW"
                assert db2.execute(select(V3Chunk).where(V3Chunk.document_version_id == v1_id)).scalars().all() == []
                assert db2.execute(select(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == v1_id)).scalars().all() == []
                km_v1 = get_knowledge_map(v1_id, actor=actor, db=db2)
                assert km_v1["evidence_eligible"] is False and km_v1["count"] == 0
                prev = preview_transcript(v1_id, actor=actor, db=db2)
                assert "Ngăn xếp" in prev["transcript"]
                assert prev["pages"] == [1]
                assert "OCR_STRUCTURED_METADATA_UNVERIFIED" in prev["quarantine_reasons"].get("1", [])

                # Lecturer correction creates immutable v2 -> READY
                c_res = confirm_transcript(
                    db2,
                    actor,
                    v1_id,
                    v1.sha256_hash,
                    "# Ngăn xếp và hàng đợi\n\nNgăn xếp hoạt động theo nguyên tắc LIFO còn hàng đợi hoạt động theo nguyên tắc FIFO.\n",
                    "Hiệu đính bản scan sau khi Docling trả về metadata cấu trúc không hợp lệ",
                )
                db2.commit()
            _run_claimed_doc_job(SessionLocal, c_res["job_id"])

            with SessionLocal() as db3:
                assert db3.get(V3DocumentVersion, v1_id).parse_status == "NEEDS_REVIEW"
                assert db3.execute(select(V3Chunk).where(V3Chunk.document_version_id == v1_id)).scalars().all() == []
                dv_v2 = db3.get(V3DocumentVersion, c_res["document_version_id"])
                assert dv_v2.parse_status == "READY"
                assert len(db3.execute(select(V3Chunk).where(V3Chunk.document_version_id == dv_v2.id)).scalars().all()) >= 1
                assert len(db3.execute(select(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == dv_v2.id)).scalars().all()) >= 1



