"""EXP-03 bilingual synthetic scans. Transcript is fixed before any extraction."""
import hashlib
import json
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from PIL import Image, ImageDraw, ImageFont
from rapidfuzz.distance import Levenshtein

TEXT = {
    "vi": ["Giải thuật và cấu trúc dữ liệu", "Ngăn xếp lấy ra phần tử vừa được thêm vào gần nhất.",
           "Hàng đợi phục vụ phần tử đến trước, nếu không có ưu tiên.",
           "Đơn vị thời gian là mili giây.", "Kích thước n        Thời gian T", "16                        32 ms",
           "64                        128 ms", "T(n) = 2 × n", "if n > 0: return 2 * n"],
    "en": ["Algorithms and data structures", "A stack removes the most recently added element first.",
           "Without priorities, a queue serves the earliest arrival first.",
           "The time unit is milliseconds.", "Size n                    Time T", "16                        32 ms",
           "64                        128 ms", "T(n) = 2 × n", "if n > 0: return 2 * n"]
}


def score(lines, text):
    a, b = " ".join(" ".join(lines).split()), " ".join(text.split())
    return dict(cer=Levenshtein.distance(a,b)/len(a),
                wer=Levenshtein.distance(a.split(), b.split())/len(a.split()),
                table_rows_in_order="16 32 ms 64 128 ms" in b, formula_exact=lines[-2] in b,
                code_exact=lines[-1] in b, reading_order=all(b.find(l) >= 0 for l in lines[:4])
                and [b.find(l) for l in lines[:4]] == sorted(b.find(l) for l in lines[:4]))


def repair():
    """Fixed reference for both PSM modes and both language packs. Pipe PNG into the pinned container."""
    import io

    result = []
    for lang, lines in TEXT.items():
        for dpi in (120, 300):
            for layout in ("single", "columns"):
                img = Image.new("RGB", ((8 if layout == "single" else 15)*dpi, 5*dpi), "white")
                font = ImageFont.truetype("arial.ttf", round(12*dpi/72))
                draw = ImageDraw.Draw(img)
                for n, line in enumerate(lines):
                    col = layout == "columns" and n >= 4
                    draw.text((dpi//3 + (7*dpi if col else 0), int((n+1-4*col)*.43*dpi)), line,
                              font=font, fill="black")
                raw = io.BytesIO()
                img.save(raw, format="PNG", dpi=(dpi,dpi))
                buf = raw.getvalue()
                for pack in ("vie+eng", "vie" if lang == "vi" else "eng"):
                    for psm in (3, 6):
                        t0 = perf_counter()
                        run = subprocess.run(["docker","exec","-i","QBankCTU-docling","tesseract",
                            "stdin","stdout","-l",pack,"--psm",str(psm)], input=buf, capture_output=True,
                            timeout=50, check=False)
                        data = run.stdout.decode("utf8")
                        result.append(dict(lang=lang, layout=layout, dpi=dpi, psm=psm, pack=pack,
                            png_sha256=hashlib.sha256(buf).hexdigest(), text=data, seconds=perf_counter()-t0,
                            exit=run.returncode, error=run.stderr.decode("utf8")[:150], **score(lines,data)))
                print(lang,dpi,layout,flush=True)
    out = Path(__file__).resolve().parents[2]/"docs/v3/14-benchmark/repair/ocr.json"
    out.write_text(json.dumps(dict(source=TEXT,results=result),ensure_ascii=False,indent=2),"utf8")


if __name__ == "__main__" and "--repair" in sys.argv:
    repair()
    raise SystemExit


if __name__ == "__main__":
    result = []
    with TemporaryDirectory() as temp:
        base = Path(temp)
        for lang, lines in TEXT.items():
            for dpi in (120, 300):
                img = Image.new("RGB", (8*dpi, 5*dpi), "white")
                font = ImageFont.truetype("arial.ttf", round(12*dpi/72))
                draw = ImageDraw.Draw(img)
                for n, line in enumerate(lines):
                    draw.text((dpi//3, int((n+1)*.43*dpi)),line,font=font,fill="black")
                img.save(base/"input.png",dpi=(dpi,dpi))
                for psm in (3,6):
                    t0 = perf_counter()
                    data = subprocess.check_output(["docker","run","--rm","--network","none",
                        "-v",f"{base}:/work:ro","--entrypoint","tesseract","nckh-docling-vie:dev-pinned",
                        "/work/input.png","stdout","-l","vie+eng","--psm",str(psm)], encoding="utf8")
                    result.append(dict(lang=lang,dpi=dpi,psm=psm,text=data,seconds=perf_counter()-t0,
                                       **score(lines,data)))
    out = Path(__file__).resolve().parents[2]/"docs/v3/14-benchmark/v31/ocr.json"
    out.write_text(json.dumps(dict(source=TEXT,results=result),ensure_ascii=False,indent=2),"utf8")
