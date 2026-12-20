"""Check only the local V3.1 release and its isolated clone. No database writes except fresh DDL validation."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime,timezone

from snapshot_v31 import inventory, run, pg

ROOT=Path("docs/v3/14-benchmark")
LIVE=ROOT/"repair/live"
VERSION="3.1.0"
TEST="qbankctu_v31_e2e"
CAS="qbankctu_v31_test_artifacts"


def save(name, value):
    (LIVE/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),"utf8")


def health(label):
    end=time.monotonic()+240
    while True:
        stack=inventory()
        ready={s["name"] for s in stack if s["health"]=="healthy" and s["status"]=="running"}
        exited={s["name"] for s in stack if s["status"]=="exited" and not s["exit"]}
        if len(ready)==7 and exited=={"QBankCTU-model-init","QBankCTU-migrate"}:
            break
        if time.monotonic()>end:
            raise TimeoutError(str({s["name"]:s["status"] for s in stack}))
        time.sleep(4)
    scratch=label.startswith("isolated")
    expected=TEST if scratch else "qbankctu"
    for entry in stack:
        name=entry["name"]
        assert entry["component"]==name.replace("QBankCTU-","QBankCTU:")
        assert entry["release"]==VERSION
        if name in {"QBankCTU-backend","QBankCTU-worker","QBankCTU-auth","QBankCTU-migrate"}:
            cfg=json.loads(run("docker","inspect",name))[0]["Config"]
            assert any(v.startswith(("AUTH_POSTGRES_DSN=","POSTGRES_DSN=")) and v.endswith("/"+expected)
                       for v in cfg["Env"]),name
        if name in {"QBankCTU-backend","QBankCTU-worker"}:
            assert (CAS in entry["mounts"])==scratch
            assert ("qbankctu_qbankctu_artifacts" in entry["mounts"])!=scratch
        if entry["image"].startswith("qbankctu/"):
            info=json.loads(run("docker","image","inspect",entry["image"]))[0]
            assert entry["image_id"]==info["Id"]
            assert info["Config"]["Labels"]["org.opencontainers.image.version"]==VERSION
    assert pg("select version_num from alembic_version",expected)=="0004_evaluation_batches"
    save(label+"-health.json",dict(at=datetime.now(timezone.utc).isoformat(),services=stack,database=expected))
    assert not any(s["oom"] or s["restarts"] for s in stack)
    print(label,expected,len(ready),"healthy",len(exited),"completed")


def ddl():
    # If the name is taken, createdb fails before the cleanup block.
    db="qbankctu_v31_ddl_verify"
    cmd=["docker","exec","-i","QBankCTU-postgres"]
    sql=Path("docs/v3/04-database/DATABASE_SCHEMA.sql")
    query="""SELECT count(*) FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'v3_%';
    SELECT count(*) FROM pg_constraint WHERE contype='f' AND conrelid::regclass::text LIKE 'v3_%';
    SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal AND tgrelid::regclass::text LIKE 'v3_%';"""
    assert sql.is_file()
    run(*cmd,"createdb","-U","qbankctu",db)
    try:
        subprocess.run([*cmd,"psql","-X","-U","qbankctu","-d",db,"-q","-v","ON_ERROR_STOP=1"],
                       input=sql.read_bytes(),check=True,stdout=subprocess.DEVNULL)
        measured=run(*cmd,"psql","-X","-U","qbankctu","-d",db,"-At","-c",query)
        assert measured==pg(query)
        save("ddl.json",dict(tables_fk_triggers=[int(v) for v in measured.splitlines()],
                             sha256=hashlib.sha256(sql.read_bytes()).hexdigest(),restored=True))
        print("DDL",measured.splitlines())
    finally:
        run(*cmd,"dropdb","-U","qbankctu",db)


def source(label):
    active={}
    for component in ("backend","worker","auth"):
        code="""import json,hashlib
from pathlib import Path
roots=['app.py'] if Path('app.py').exists() else ['main.py','core','v3_platform','v3_alembic','modules','scripts']
files=[f for v in roots for f in ([Path(v)] if v.endswith('.py') else Path(v).rglob('*.py'))]
print(json.dumps({str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(files)}))"""
        sha=json.loads(run("docker","exec","QBankCTU-"+component,"python","-c",code))
        base=Path("auth_service" if component=="auth" else "backend")
        expected=[Path("app.py")] if component=="auth" else [Path("main.py")]+[
            f.relative_to(base) for tree in ("core","v3_platform","v3_alembic","modules","scripts")
            for f in (base/tree).rglob("*.py")]
        assert {p.as_posix() for p in expected}==set(sha)
        for path,digest in sha.items():
            assert hashlib.sha256((base/path).read_bytes()).hexdigest()==digest,path
        active[component]=sha
    assert active["worker"]==active["backend"]
    save(label+"-active.json",active)
    if label=="demo":
        (ROOT/"v31/active-code.json").write_text(json.dumps(active,indent=2),"utf8")
    web={}
    for f in Path("frontend/dist").rglob("*"):
        if f.is_file():
            relative=f.relative_to("frontend/dist").as_posix()
            sha=run("docker","exec","QBankCTU-frontend","sha256sum","/usr/share/nginx/html/"+relative).split()[0]
            assert sha==hashlib.sha256(f.read_bytes()).hexdigest(),relative
            web[relative]=sha
    assert len(web)>=9
    save(label+"-web.json",web)
    print("Source",len(web),{k:len(v) for k,v in active.items()})


if __name__=="__main__":
    if sys.argv[1]=="ddl":
        ddl()
    elif sys.argv[1]=="health":
        health(sys.argv[2])
    elif sys.argv[1]=="source":
        source(sys.argv[2])
    else:
        raise ValueError("Expected ddl, health or source")
