"""Check restored CAS blobs, dump DDL and inspect the active API, without exporting DSNs."""
import sys
import re
import json
import subprocess
from datetime import datetime,timezone
from urllib.request import urlopen
from snapshot_v31 import run,pg,OUT,inventory

def backend(code):
    return json.loads(run("docker","exec","QBankCTU-backend","python","-c",code).splitlines()[-1])

def dump(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n","utf8")

tag=sys.argv[1]
db="qbankctu_v31_e2e" if tag.startswith("isolated") else "qbankctu"
artifacts=backend(f"""
import hashlib,json,os
from v3_platform.storage import ContentAddressedStorage
from v3_platform.db import get_engine
assert os.environ["POSTGRES_DSN"].endswith("/{db}")
store=ContentAddressedStorage()
data=[]
with get_engine().connect() as c:
 for table in ["document_versions","exam_exports"]:
    for uid,key,digest in c.exec_driver_sql("SELECT id, object_key, sha256_hash FROM v3_"+table+" ORDER BY id"):
        try:
            result=hashlib.sha256(store.get_bytes(key,expected_sha256=digest)).hexdigest()
        except Exception as exc:
            result=type(exc).__name__
        data.append(dict(table=table,id=uid,expected=digest,actual=result,ok=result==digest))
print(json.dumps(data))
""")
print("CAS",sum(r["ok"] for r in artifacts),len(artifacts))
dump(OUT/f"cas-{tag}.json",artifacts)
if tag!="after":
    sys.exit()
docs=OUT.parents[1]
ddl=run("docker","exec","QBankCTU-postgres","pg_dump","-U","qbankctu","--schema-only","--no-owner",
        "--no-privileges","-t","v3_*","-t","alembic_version",db)
ddl=re.sub(r"(?m)^\\(?:un)?restrict [^\n]+","",ddl)
functions=pg("""SELECT string_agg(rtrim(pg_get_functiondef(oid)) || ';', chr(10) ORDER BY proname) FROM pg_proc
    WHERE pronamespace='public'::regnamespace AND proname IN
    ('fn_v3_evaluation_run_immutable','fn_v3_question_version_immutable_content','v31_protect_history')""")
(docs/"04-database/DATABASE_SCHEMA.sql").write_text(
    "CREATE EXTENSION IF NOT EXISTS vector;\n"+functions+"\n"+ddl+"\n","utf8")
with urlopen("http://localhost:8080/api/v3/openapi.json",timeout=10) as response:
    api=json.load(response)
dump(docs/"05-api/openapi.json",api)
dump(docs/"09-evaluation/AI_EVALUATION_REPORT_SCHEMA.json",backend(
    "from modules.evaluation.scoring_engine import EvaluationReport;import json;print(json.dumps(EvaluationReport.model_json_schema()))"))
dump(docs/"09-evaluation/QQAF_CRITERIA_CATALOG.json",backend(
    "from modules.evaluation.qqaf_catalog import rubric_snapshot;import json;print(json.dumps(rubric_snapshot()))"))
sql="""select json_agg(f) from (
select r.relname as child,p.relname as parent,a.attname as field, a.attnotnull as required,
exists(select 1 from pg_index i where i.indrelid=r.oid and i.indisunique and i.indnkeyatts=1
and i.indkey[0]=a.attnum and i.indpred is null) as single,
pg_get_constraintdef(c.oid) as constraint_text
from pg_constraint c join pg_class r on r.oid=c.conrelid join pg_class p on p.oid=c.confrelid
join pg_attribute a on a.attrelid=r.oid and a.attnum=c.conkey[1]
where c.contype='f' and r.relname like 'v3_%' order by 1,3) f"""
fk=json.loads(pg(sql))
cols=json.loads(pg("""select json_agg(c) from (select table_name,column_name,udt_name,is_nullable
    from information_schema.columns where table_schema='public' and table_name like 'v3_%'
    order by table_name,ordinal_position)c"""))
plan=pg("""EXPLAIN (ANALYZE, BUFFERS) SELECT id FROM v3_chunks
WHERE subject_id='subj-ct177' AND document_version_id=(select document_version_id from v3_chunks
where embedding is not null and subject_id='subj-ct177' limit 1) AND chunk_level='CHILD'
ORDER BY embedding <=> (select embedding from v3_chunks where embedding is not null limit 1) LIMIT 10""")
packages=backend("from importlib.metadata import distributions; import json,sys;print(json.dumps({'python':sys.version,'installed':{d.name:d.version for d in distributions()}}))")
models=backend("import httpx,json;print(json.dumps(httpx.get('http://ollama:11434/api/tags').json()['models']))")
dump(OUT/"inventory.json",dict(utc=datetime.now(timezone.utc).isoformat(),compose=inventory(),api_paths=len(api["paths"]),
    docker=run("docker","version","--format","{{.Server.Version}}"),composer=run("docker","compose","version"),
    models=models,backend=packages,pg=pg("select version()"),vector=pg("select extversion from pg_extension where extname='vector'"),
    fk=fk,columns=cols,plan=plan,chunk_counts=pg("select chunk_level,count(*) from v3_chunks group by 1"),
    ollama=run("docker","exec","QBankCTU-ollama","ollama","--version")))
print(len(api["paths"]),len(fk),len(cols))
