"""Local parse timing without HTTP upload (uses same PdfParser + Docling routing)."""

from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

from modules.documents.ingest.base import ParseContext
from modules.documents.ingest.parsers.pdf import PdfParser
from modules.ocr.pipeline import run_document_pipeline

ROOT = Path("/app/data/inputs/golden-corpus/pdf-born-digital")
FILES = ["cau_truc_du_lieu.pdf", "test_ocr_picture.pdf"]


def main() -> int:
    parser = PdfParser()
    report = []
    for name in FILES:
        path = ROOT / name
        context = ParseContext(
            document_id=f"bench-{path.stem}",
            source_file_name=path.name,
            source_uri=str(path),
            mime_type="application/pdf",
            document_type="pdf",
        )
        started = time.perf_counter()
        parsed = parser.parse(path, context)
        parse_s = time.perf_counter() - started
        pages = len(parsed.units)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.md"
            started_pipe = time.perf_counter()
            result = run_document_pipeline(
                str(path),
                str(out),
                document_title=path.stem,
                document_id=context.document_id,
                source_file_name=path.name,
                source_uri=str(path),
                mime_type="application/pdf",
            )
            pipe_s = time.perf_counter() - started_pipe
        stats = parsed.stats
        item = {
            "file": name,
            "pages": pages,
            "parse_s": round(parse_s, 3),
            "parse_sec_per_page": round(parse_s / max(pages, 1), 3),
            "pipeline_s": round(pipe_s, 3),
            "pipeline_sec_per_page": round(pipe_s / max(pages, 1), 3),
            "ocr_page_count": stats.get("ocr_page_count"),
            "docling_page_count": stats.get("docling_page_count"),
            "layout_page_count": stats.get("layout_page_count"),
            "pipeline_timings_ms": (result.get("stats") or {}).get("timings_ms"),
        }
        report.append(item)
        print(json.dumps(item, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
