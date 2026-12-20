"""Create one verified backup and cold, isolated clone. Refuse to replace any existing test resources."""
from pathlib import Path
import os
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone

os.environ["QB_REPAIR"]="1"
from snapshot_v31 import OUT, pg, run, snapshot  # noqa: E402

CLONE="qbankctu_v31_e2e"
VOL="qbankctu_v31_test_artifacts"
CAS="qbankctu_qbankctu_artifacts"
DEST=Path(".phase0-backups/repair-ui/pre-upgrade.dump")
CMD=["docker","exec","-i","QBankCTU-postgres"]


def snapshot_file(tag,db):
    subprocess.run([sys.executable,"scripts/benchmarks/snapshot_v31.py",tag,db],check=True)
    return json.loads((OUT/f"db-{tag}.json").read_text("utf8"))


if __name__=="__main__":
    if Path.cwd().resolve()!=Path(__file__).resolve().parents[2] or not DEST.parent.is_dir():
        raise SystemExit("Run from verified repository only")
    cfg=json.loads(run("docker","inspect","QBankCTU-backend"))[0]
    assert cfg["Config"]["Labels"]["com.docker.compose.project"]=="qbankctu"
    assert any(v.startswith("POSTGRES_DSN=") and v.endswith("/qbankctu") for v in cfg["Config"]["Env"])
    assert any(m.get("Name")==CAS and m["Destination"]=="/app/artifacts" for m in cfg["Mounts"])
    assert pg("SELECT count(*) FROM v3_jobs WHERE status IN ('RUNNING','QUEUED','RETRYING','CANCEL_REQUESTED')")=="0"
    assert not pg(f"SELECT datname FROM pg_database WHERE datname='{CLONE}'")
    assert VOL not in run("docker","volume","ls","--format","{{.Name}}").splitlines()
    start=snapshot_file("before","qbankctu")
    subprocess.run([sys.executable,"scripts/benchmarks/inventory_v31.py","before"],check=True)
    with DEST.open("xb") as fp:
        subprocess.run([*CMD,"pg_dump","-U","qbankctu","-Fc","-d","qbankctu"],stdout=fp,check=True)
    assert DEST.read_bytes()[:5]==b"PGDMP"
    run(*CMD,"createdb","-U","qbankctu",CLONE)
    with DEST.open("rb") as fp:
        subprocess.run([*CMD,"pg_restore","--exit-on-error","--no-owner","--no-privileges","-U","qbankctu","-d",CLONE],
                       stdin=fp,check=True)
    restored=snapshot_file("restore",CLONE)
    assert start["tables"]==restored["tables"]==snapshot("qbankctu")
    run("docker","volume","create","--label","qbankctu.repair=isolated-v31",VOL)
    run("docker","run","--rm","--network","none","--user","0","--entrypoint","python","-v",CAS+":/source:ro",
        "-v",VOL+":/target",cfg["Image"],"-c","import os,subprocess; assert not os.listdir('/target'); subprocess.run(['cp','-a','/source/.','/target/'], check=True)")
    (OUT/"backup.json").write_text(json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(),sha256=hashlib.sha256(
        DEST.read_bytes()).hexdigest(),size=DEST.stat().st_size,tables=len(start["tables"]),restored=True,clone=CLONE,
        volume=VOL,source=CAS),indent=2),"utf8")
    print("Verified",len(start["tables"]),"tables, separate CAS")
