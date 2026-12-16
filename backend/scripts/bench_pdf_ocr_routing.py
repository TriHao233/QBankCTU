"""Estimate how many pages would be sent to Docling under current routing."""

from __future__ import annotations

import sys
from pathlib import Path

from pypdf import PdfReader

from modules.documents.ingest.parsers.pdf import (
    _candidate_texts,
    _has_table_signature,
    _image_objects,
    _text_is_usable,
)


def analyze(path: Path) -> None:
    reader = PdfReader(str(path), strict=False)
    inadequate = 0
    material = 0
    would_docling = 0
    table_only = 0
    image_pages = 0
    for page in reader.pages:
        candidates = _candidate_texts(page)
        selected = (
            max(
                candidates,
                key=lambda candidate: (
                    candidate["score"],
                    candidate["method"] == "pypdf_plain",
                    -len(candidate["text"]),
                ),
            )
            if candidates
            else {"text": "", "quality": {"char_count": 0}, "score": 0.0, "method": "", "space_width": None}
        )
        quality = selected.get("quality") or {}
        bad = not _text_is_usable(quality)
        images = list(_image_objects(page.get("/Resources")))
        table_layout = next(
            (
                candidate
                for candidate in candidates
                if candidate["method"] == "pypdf_layout" and _has_table_signature(candidate["text"])
            ),
            None,
        )
        has_table = bool(table_layout) or _has_table_signature(selected.get("text") or "")
        material_layout = bool(images) or has_table
        if bad:
            inadequate += 1
        if material_layout:
            material += 1
        if images:
            image_pages += 1
        if has_table and not bad:
            table_only += 1
        if bad or material_layout:
            would_docling += 1
    print(
        f"{path.name}: pages={len(reader.pages)} inadequate={inadequate} "
        f"material={material} image_pages={image_pages} table_ok_text={table_only} "
        f"current_docling_pages={would_docling}"
    )


def main(argv: list[str]) -> int:
    root = Path("/app/data/inputs/golden-corpus/pdf-born-digital")
    for name in argv[1:] or ["cau_truc_du_lieu.pdf", "test_ocr_picture.pdf"]:
        analyze(root / name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
