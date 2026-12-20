"""EXP-03, reproduce with an ephemeral QBankCTU-v31-paddle CPU container and ocr_v31 fixtures."""
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont
from ocr_v31 import TEXT, score

CONTAINER = "QBankCTU-v31-paddle"
INSTALL = "paddleocr==2.9.1 paddlepaddle==2.6.2 numpy==1.26.4 opencv-python-headless==4.10.0.84 shapely==2.0.7 pyclipper==1.3.0.post6 opt-einsum==3.3.0 astor==0.8.1 decorator==5.1.1 six==1.17.0 scikit-image==0.24.0 imageio==2.36.0 tifffile==2024.9.20 lazy-loader==0.4 lmdb==1.5.1 imgaug==0.4.0 python-docx==1.1.2 fonttools==4.55.3 matplotlib==3.9.4 cycler==0.12.1 kiwisolver==1.4.8 contourpy==1.3.1 pyparsing==3.2.1 protobuf==4.25.6 beautifulsoup4==4.12.3 soupsieve==2.6 fire==0.7.0 termcolor==2.5.0 scipy==1.14.1 albumentations==1.3.1 qudida==0.0.4"
# Start qbankctu/backend:3.0.0 with --rm --cpus 2 --memory 2400m -e PYTHONPATH=/tmp/test.
# pip install --no-deps --target /tmp/test the exact INSTALL list. Symlink the image torch libgomp to /tmp/test/libgomp.so.1.
RUN = """
from pathlib import Path
import hashlib
import json
from time import perf_counter
from paddleocr import PaddleOCR
start=perf_counter()
ocr=PaddleOCR(lang="vi",use_gpu=False,enable_mkldnn=False,show_log=False,cpu_threads=2,use_angle_cls=False)
res={"setup_s":perf_counter()-start,"files":{},"results":[]}
for p in (Path.home()/".paddleocr").rglob("*"):
    if p.is_file():
        res["files"][p.name+"_"+p.parent.name]=[p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest()]
for p in sorted(Path("/tmp").glob("trial-*.png")):
    _,language,dpi=p.stem.split("-")
    start=perf_counter()
    result=ocr.ocr(str(p),cls=False)[0] or []
    res["results"].append(dict(lang=language,dpi=int(dpi),seconds=perf_counter()-start,
         sha256=hashlib.sha256(p.read_bytes()).hexdigest(),text=chr(10).join(a[1][0] for a in result),boxes=result))
print(json.dumps(res))
"""

if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        for lang, lines in TEXT.items():
            for dpi in (120,300):
                img=Image.new("RGB",(8*dpi,5*dpi),"white")
                font=ImageFont.truetype("arial.ttf",round(12*dpi/72))
                draw=ImageDraw.Draw(img)
                for n,line in enumerate(lines):
                    draw.text((dpi//3,int((n+1)*.43*dpi)),line,font=font,fill="black")
                source=Path(folder)/f"trial-{lang}-{dpi}.png"
                img.save(source,dpi=(dpi,dpi))
                subprocess.run(["docker","cp",str(source),CONTAINER+":/tmp/"],check=True)
        command=["docker","exec","-e","OMP_NUM_THREADS=1","-e","LD_LIBRARY_PATH=/tmp/test",
                 "-e","LD_PRELOAD=/lib/x86_64-linux-gnu/libz.so.1",CONTAINER,"python","-c",RUN]
        run=subprocess.run(command,stdout=subprocess.PIPE,encoding="utf8")
        if run.returncode:
            print(run.stdout[-240:])
            raise SystemExit(run.returncode)
        data=json.loads(run.stdout.splitlines()[-1])
        data["packages"]=INSTALL
        for row in data["results"]:
            assert row["sha256"]==hashlib.sha256((Path(folder)/f"trial-{row['lang']}-{row['dpi']}.png").read_bytes()).hexdigest()
            row.update(score(TEXT[row["lang"]],row["text"]))
            print(row["lang"],row["dpi"],round(row["cer"],3),row["formula_exact"])
        (Path("docs/v3/14-benchmark/v31/paddle.json")).write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8")
