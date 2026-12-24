"""Independently verify the exported local snapshot. No network and no credential output."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

ROOT = Path.cwd().resolve()
DOCS = ROOT / "docs/v3"
PACKAGE = DOCS / "review-package"
EVIDENCE = PACKAGE / "17_RUNTIME_EVIDENCE.json"
MANIFEST = ROOT / "PROJECT_FILE_MANIFEST.md"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> str:
    return path.read_text("utf-8-sig")


def ensure_local(path: Path) -> Path:
    assert path.resolve().is_relative_to(ROOT) and path.is_file(), path
    return path


def local_links(path: Path):
    fence = None
    for n, line in enumerate(read(path).splitlines(), 1):
        mark = re.match(r"^\s*([\x60~]{3,})", line)
        if mark:
            if not fence:
                fence = mark[1]
            elif mark[1].startswith(fence):
                fence = None
            continue
        if fence:
            continue
        for dest in re.findall(r"!?\[[^\]]*\]\(([^)\s]+)\)", line):
            url = urlsplit(dest)
            if url.scheme or url.netloc or not url.path:
                continue
            ref = (path.parent / unquote(url.path)).resolve()
            yield n, ref


def check() -> None:
    e = json.loads(read(EVIDENCE))
    spec = next((DOCS / "00-project").glob("*FROZEN*.md"))
    names = re.findall(r"^- \x60(\d\d_.*?\.(?:md|json))\x60", read(spec), re.M)
    assert len(names) == 20 and names == sorted(p.name for p in PACKAGE.iterdir())
    r = e["snapshot"]
    assert r["base"] == subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    assert digest(spec) == r["acceptance_prompt"]
    assert len(e["business"]) == 32 and len(e["design"]) == 52 and len(e["experiments"]) == 15
    assert len(e["status"]) == 6
    assert len(e["rubric_comparison"]) == 71
    assert all(row[1:3] == row[3:5] for row in e["rubric_comparison"])
    assert r["rubric_sha256"] == "86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9"
    audit = e["evaluation_audit"]
    ids = sorted(r[0] for r in e["rubric_comparison"])
    assert ids == audit["criterion_order"]
    assert set(audit["files"]) == set(audit["first_raw_examples"]) == set(audit["standalone"])
    for label, records in audit["standalone"].items():
        rows = read(ensure_local(Path(audit["files"][label]))).splitlines()
        assert len(records) == len(rows) == len(set(x["attempt"] for x in records))
        for item, row in zip(records,rows):
            raw = json.loads(row)
            report = raw["report"]
            criteria = sorted(report["criterion_results"],key=lambda c:c["criterion_id"])
            assert item["attempt"] == raw["attempt"] and report["decision"] == item["decision"]
            assert [c["criterion_id"] for c in criteria] == ids
            assert [c["verdict"] for c in criteria] == item["verdicts"]
            assert [c["ordinal_score"] for c in criteria] == item["ordinal_scores"]
    db = json.loads(read(DOCS/"14-benchmark/repair/live/accept-db.json"))
    api = {row["id"]:row for row in db["evaluation_runs"]}
    assert len(audit["integrated"]) == len(api) == e["live_counts"]["evaluation_runs"]
    assert audit["batch_receipts"] == db["evaluation_batches"]
    for row in audit["integrated"]:
        results = [x for x in db["criterion_results"] if x["evaluation_run_id"] == row["id"]]
        actual = sorted((x["criterion_id"],x["verdict"],x["ordinal_score"]) for x in results)
        assert actual == list(zip(ids,row["verdicts"],row["ordinal_scores"]))
        assert row["decision"] == api[row["id"]]["decision"]
    source = e["source"]
    assert hashlib.sha256(json.dumps(source, ensure_ascii=False, indent=2).encode()).hexdigest() == r["source_sha256"]
    for group in (source, e["summary"]["measured"]["raw_sha256"], e["archived_sha256"]):
        for path, expected in group.items():
            assert digest(ensure_local(Path(path))) == expected, path
    manifest = read(MANIFEST)
    assert digest(MANIFEST) == e["manifest"]["sha256"]
    assert manifest.strip() in read(PACKAGE/names[17])
    paths = [line.split(" | ")[0][2:] for line in manifest.splitlines() if line.startswith("| ")][2:]
    assert len(paths) == len(set(paths)) == e["manifest"]["count"], (len(paths),e["manifest"]["count"])
    for path in paths:
        ensure_local(Path(path))
    assert set(source).issubset(set(paths))
    assert len(e["ui"]["images"]) == 207
    for item in e["ui"]["images"]:
        assert digest(ensure_local(Path(item["path"]))) == item["sha256"]
    forbidden = [
        r"eyJ[A-Za-z0-9_-]{16,}\.eyJ[A-Za-z0-9_-]{12,}\.[a-zA-Z0-9_-]{16,}",
        r"postgres(?:ql)?(?:\+psycopg)?://[a-zA-Z0-9_.-]+:[^\s'@]+@",
        r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----",
        r'"(?:refresh_token|access_token|id_token)"\s*:\s*"[A-Za-z0-9_.=-]{24,}"',
    ]
    secret = os.environ.get("E2E_PASSWORD")
    for name in names:
        text = read(PACKAGE/name)
        assert r["utc"] in text, name
        if secret:
            assert secret not in text, name
        for i, pattern in enumerate(forbidden):
            assert not re.search(pattern,text), (name,"sensitive value pattern",i)
    links = 0
    missing = []
    for path in DOCS.rglob("*.md"):
        for n, ref in local_links(path):
            links += 1
            if not ref.is_relative_to(ROOT) or not ref.exists():
                missing.append((path.name,n,ref.name))
    assert not missing, (len(missing),missing[:10])
    print("Verified",len(names),"reports,",len(source),"source files,",len(paths),"paths,",
          links,"local links, 207 images, 71 criteria,",
          sum(len(r) for r in audit["standalone"].values()),"offline evaluations,",
          len(api),"live evaluations. Secret scan OK. Runtime password checked:",bool(secret))


if __name__ == "__main__":
    check()
