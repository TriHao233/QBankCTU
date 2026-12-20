"""Read-only evidence from the named local demo. No DSNs, accounts, raw questions or credentials exported."""
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "docs/v3/14-benchmark/v31"
if os.environ.get("QB_REPAIR") == "1":
    OUT = OUT.parent / "repair" / "live"
    OUT.mkdir(exist_ok=True, parents=True)
TABLES = ("documents document_versions source_spans chunks knowledge_units generation_plans questions "
          "question_versions question_evidence evaluation_runs criterion_results human_reviews bank_entries "
          "exams exam_items exam_variants exam_exports").split()


def run(*cmd):
    return subprocess.check_output(cmd, encoding="utf8").strip()


def pg(sql, database="qbankctu"):
    assert database in {"qbankctu", "qbankctu_v31_restore", "qbankctu_v31_e2e"}
    return run("docker", "exec", "QBankCTU-postgres", "psql", "-X", "-U", "qbankctu", "-d", database,
               "-At", "-v", "ON_ERROR_STOP=1", "-c", sql)


def snapshot(database):
    tables = TABLES
    order = "id"
    if os.environ.get("QB_REPAIR") == "1":
        tables = pg("SELECT substr(tablename,4) FROM pg_tables WHERE schemaname='public' "
                    "AND tablename ~ '^v3_[a-z_]+$' ORDER BY tablename",database).splitlines()
        assert set(TABLES).issubset(tables)
        order = 'to_jsonb(t)::text COLLATE "C"'
    query = " UNION ALL ".join(
        f"SELECT '{table}',count(*),encode(sha256(convert_to(coalesce(string_agg(to_jsonb(t)::text, "
        f"chr(10) ORDER BY {order}),''),'UTF8')),'hex') FROM v3_{table} t" for table in tables)
    data = {}
    for row in pg(query, database).splitlines():
        name, count, digest = row.split("|")
        data[name] = dict(rows=int(count), rows_with_ids_and_foreign_keys_sha256=digest)
    return data


def inventory():
    items = []
    for cid in run("docker","compose","ps","-aq").splitlines():
        record = json.loads(run("docker","inspect",cid))[0]
        state = record["State"]
        items.append(dict(name=record["Name"][1:], image=record["Config"]["Image"], image_id=record["Image"],
                          component=record["Config"]["Labels"].get("com.qbankctu.component"),
                          release=record["Config"]["Labels"].get("com.qbankctu.release"), status=state["Status"],
                          health=state.get("Health",{}).get("Status"), exit=state["ExitCode"], oom=state["OOMKilled"],
                          restarts=record["RestartCount"], ports=record["NetworkSettings"]["Ports"],
                          mounts=[m["Name"] for m in record["Mounts"] if "Name" in m]))
    return items


if __name__ == "__main__":
    tag, db = sys.argv[1:]
    result = dict(captured=datetime.now(timezone.utc).isoformat(), database=db, schema=pg(
        "select version_num from alembic_version", db), tables=snapshot(db), compose=inventory())
    result["snapshot_sha256"] = hashlib.sha256(json.dumps(result["tables"],sort_keys=True).encode()).hexdigest()
    (OUT/f"db-{tag}.json").write_text(json.dumps(result,indent=2), "utf8")
    print(tag, result["schema"], result["snapshot_sha256"])
