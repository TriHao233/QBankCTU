"""EXP-04 matched synthetic native text, single table, code and formula."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import json

import httpx
from docx import Document
from reportlab.pdfgen.canvas import Canvas

from modules.documents.ingest.base import ParseContext
from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.parsers.docx import DocxParser
from modules.documents.ingest.parsers.markdown import MarkdownParser
from modules.documents.ingest.parsers.pdf import PdfParser
from modules.documents.ingest.parsers.text import TextParser

FACTS = ["Array indexing takes constant time.", "Linear search checks up to n elements.",
         "T(n) = 2 * n", "return 2 * n", "128 ms"]
PARSERS = dict(md=MarkdownParser(),txt=TextParser(),docx=DocxParser(),pdf=PdfParser(ocr_page_extractor=None))


def measure(s):
    return [f in s for f in FACTS]


with TemporaryDirectory() as tmp:
    folder=Path(tmp)
    lines=["Algorithm cost",*FACTS[:4],"Count    Time","64       128 ms"]
    (folder/"sample.txt").write_text("\n\n".join(lines),"utf8")
    (folder/"sample.md").write_text("# "+"\n\n".join(lines[:4])+"\n\n    return 2 * n\n\n"
                                     "| Count | Time |\n|---|---|\n|64|128 ms|\n","utf8")
    c=Canvas(str(folder/"sample.pdf"),invariant=1)
    for i,l in enumerate(lines):
        c.drawString(60,765-i*30,l)
    c.save()
    doc=Document()
    doc.add_heading(lines[0])
    for line in lines[1:5]:
        doc.add_paragraph(line)
    table=doc.add_table(rows=2,cols=2)
    for i,value in enumerate(("Count","Time","64","128 ms")):
        table.cell(i//2,i%2).text=value
    doc.save(str(folder/"sample.docx"))
    output=[]
    for ext,parser in PARSERS.items():
        path=folder/("sample."+ext)
        record=dict(ext=ext,sha256=sha256(path.read_bytes()).hexdigest(),facts=FACTS)
        start=monotonic()
        parsed=parser.parse(path,ParseContext(document_id="synthetic",source_file_name=path.name,source_uri="file",
                                            mime_type="application/octet-stream",document_type=ext))
        data=build_canonical_document(parsed,document_version_id="test")
        content="\n".join(b.content for b in data.blocks)
        record["local"]=dict(seconds=monotonic()-start,text=content,hits=measure(content),
                             blocks=[dict(kind=b.block_type,source=b.source_offsets,page=b.page_number,span=b.span_id) for b in data.blocks])
        record["hybrid_local_branch"]=not any(u.quality.get("requires_ocr") or not u.raw_text.strip() for u in parsed.units)
        start=monotonic()
        try:
            r=httpx.post("http://docling:5001/v1/convert/file",files={"files":(path.name,path.read_bytes())},
                         data={"do_ocr":"false","to_formats":"md"},timeout=120)
            text=((r.json().get("document") or {}).get("md_content") or "") if r.is_success else ""
            record["docling"]=dict(code=r.status_code,text=text,hits=measure(text),seconds=monotonic()-start)
        except Exception as exc:
            record["docling"]=dict(error=type(exc).__name__,seconds=monotonic()-start)
        output.append(record)
        Path("/out/parser.json").write_text(json.dumps(output,indent=2,default=str),"utf8")
        print(ext,record["docling"].get("code"),record["local"]["hits"],record["docling"].get("hits"),flush=True)
