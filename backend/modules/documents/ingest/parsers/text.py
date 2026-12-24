from pathlib import Path
import unicodedata

from charset_normalizer import from_bytes

from modules.documents.ingest.base import DocumentParser
from modules.documents.ingest.models import DocumentUnit, ParsedDocument, ParseContext
from modules.documents.ingest.parsers.common import make_block
from modules.documents.ingest.quality import text_quality_metrics


def _decode_bytes(raw_bytes: bytes) -> tuple[str, str]:
    if not raw_bytes:
        return "", "utf-8"
    try:
        return unicodedata.normalize("NFC", raw_bytes.decode("utf-8-sig")), "utf-8-sig"
    except UnicodeDecodeError:
        best = from_bytes(raw_bytes).best()
        if best is not None:
            return unicodedata.normalize("NFC", str(best)), (best.encoding or "detected")
        return unicodedata.normalize("NFC", raw_bytes.decode("cp1252", errors="replace")), "cp1252-fallback"


class TextParser(DocumentParser):
    extensions = frozenset({".txt"})
    mime_types = frozenset({"text/plain"})

    def parse(self, path: Path, context: ParseContext) -> ParsedDocument:
        raw, detected_encoding = _decode_bytes(path.read_bytes())
        block = make_block(
            context,
            location_key="text:0",
            index=0,
            block_type="prose",
            content=raw,
            source_location={"character_start": 0, "character_end": len(raw)},
            extractor="python-text",
            extraction_method=f"charset_decode:{detected_encoding}",
        )
        unit = DocumentUnit(
            unit_number=1,
            page_number=None,
            source_location={"character_start": 0, "character_end": len(raw)},
            raw_text=raw,
            content_blocks=[block],
            raw_extraction={"encoding": detected_encoding},
            quality=text_quality_metrics(raw),
        )
        return ParsedDocument(
            document_id=context.document_id,
            document_type=context.document_type,
            source_file_name=context.source_file_name,
            source_uri=context.source_uri,
            units=[unit],
            stats={"source_format": "txt", "unit_count": 1, "char_count": len(raw), "encoding": detected_encoding},
        )
