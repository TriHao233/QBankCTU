"""Render the five repository-owned V3.1 Mermaid sources locally. No source is sent to a chart service."""
import base64
import hashlib
from io import BytesIO
from pathlib import Path
import tarfile

import requests
from playwright.sync_api import sync_playwright

DIAGRAMS = Path("docs/v3/18-diagrams")
VERSION = "11.12.2"


def library():
    meta = requests.get("https://registry.npmjs.org/mermaid/"+VERSION, timeout=25)
    meta.raise_for_status()
    dist = meta.json()["dist"]
    archive = requests.get(dist["tarball"],timeout=60)
    archive.raise_for_status()
    assert "sha512-"+base64.b64encode(hashlib.sha512(archive.content).digest()).decode()==dist["integrity"]
    with tarfile.open(mode="r:gz",fileobj=BytesIO(archive.content)) as bundle:
        return bundle.extractfile("package/dist/mermaid.min.js").read().decode("utf8")


if __name__=="__main__":
    mermaid=library()
    with sync_playwright() as runtime:
        browser=runtime.chromium.launch()
        page=browser.new_page(viewport={"width":1500,"height":900},offline=True)
        page.route("**/*",lambda route:route.abort())
        page.set_content('<main style="display:inline-block;background:white;padding:16px"></main>')
        page.add_script_tag(content=mermaid)
        page.evaluate("""()=>mermaid.initialize({startOnLoad:false,deterministicIds:true,securityLevel:'strict',
          theme:'neutral',fontFamily:'Arial',flowchart:{htmlLabels:false,useMaxWidth:false},
          er:{useMaxWidth:false},sequence:{useMaxWidth:false},state:{useMaxWidth:false}})""")
        for path in sorted((DIAGRAMS/"mermaid").glob("v31_*.mmd")):
            svg=page.evaluate("""async ([id,code])=>{
              const container=document.querySelector('main');
              container.innerHTML='';
              const {svg}=await mermaid.render(id,code);
              container.innerHTML=svg;
              const chart=container.querySelector('svg');
              chart.style.maxWidth='none';
              chart.setAttribute('width',chart.viewBox.baseVal.width);
              chart.setAttribute('height',chart.viewBox.baseVal.height);
              await document.fonts.ready;
              return chart.outerHTML;
            }""",[path.stem,path.read_text("utf8")])
            (DIAGRAMS/"svg"/(path.stem+".svg")).write_text(svg,"utf8")
            page.locator("main").screenshot(path=DIAGRAMS/"png"/(path.stem+".png"))
            print(path.stem,len(svg),flush=True)
        browser.close()
