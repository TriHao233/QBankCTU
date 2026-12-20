"""Export only the isolated E2E test run. Never select unrelated exam content or user data."""
import json
import re
import sys
from datetime import datetime, timezone
from snapshot_v31 import OUT, pg

db = "qbankctu_v31_e2e"
start = "created_at >= '2026-12-18 08:56Z'"
if OUT.name == "live":
    since = datetime.fromisoformat((OUT / "started.txt").read_text("ascii").strip())
    start = "created_at >= '" + since.astimezone(timezone.utc).isoformat() + "'"
doc = "document_version_id in (select id from v3_document_versions where "+start+")"
question = "question_id in (select id from v3_questions where "+doc+")"
version = "question_version_id in (select id from v3_question_versions where "+question+")"


def rows(table, condition, fields="*"):
    sql = f"SELECT coalesce(json_agg(r),'[]'::json) FROM (SELECT {fields} FROM v3_{table} WHERE {condition}) r"
    return json.loads(pg(sql,db))


if __name__ == "__main__":
    files = rows("documents",start,"id,file_name")
    assert files and all(re.fullmatch(r"(?:e2e_mutation_\d+\.md|mixed_\d+\.pdf)",r["file_name"]) for r in files)
    result = dict(kind="AUTOMATED_WORKFLOW_TEST", source="synthetic", at=datetime.now(timezone.utc).isoformat(),
                  database=db, files=files)
    for key, condition in [
        ("document_versions",start),("knowledge_units",doc),("source_spans",doc),("generation_plans",doc),
        ("jobs",start),("job_events",start),("blind_attempts",start),("questions",doc),
        ("question_versions",question),("question_evidence",version),("evaluation_runs",question),
        ("criterion_results","evaluation_run_id in (select id from v3_evaluation_runs where "+question+")"),
        ("human_reviews",question)
    ]:
        result[key] = rows(key,condition)
    if OUT.name == "live":
        result["evaluation_batches"] = rows("evaluation_batches", start,
            "evaluation_id,batch_index,request_sha256,response_sha256,created_at")
    result["exports_existing_demo_exam"] = rows("exam_exports",start,
        "id,exam_id,variant_code,export_format,sha256_hash,byte_size,compatibility_status,render_version")
    result["chunks"]=rows("chunks",doc,"id,subject_id,document_version_id,chunk_level,source_span_ids,embedding_profile")
    traces=[]
    result["worker_trace"]=[]
    for component in ("worker","backend"):
        import subprocess
        stream=subprocess.check_output(["docker","logs","QBankCTU-"+component,"--since",
            since.isoformat() if OUT.name=="live" else "2026-12-18T09:07:10Z"],stderr=subprocess.DEVNULL,encoding="utf8")
        for line in stream.splitlines():
            if not line.startswith("{"):
                continue
            try:
                event=json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("event") in ("worker_job_claimed","worker_job_finished","evaluation_finished","ollama_model_unloaded_verified"):
                result["worker_trace"].append({k:v for k,v in event.items() if k in {
                    "event","timestamp","worker_id","job_id","version_id","evaluation_id","trace_id","decision","model","status"}})
            if event.get("event")=="otel_span" and event.get("service") in ("qbankctu.worker","qbankctu.ai","qbankctu.api"):
                traces.append(event)
    if OUT.name=="live":
        ids={r["trace_id"] for r in traces if r["service"]=="qbankctu.worker"}
        selected=[r for r in traces if r["trace_id"] in ids]
        index={r["span_id"]:r for r in selected}
        links=[dict(trace=r["trace_id"],operation=r["operation"],service=r["service"],
                    parent=index.get(r["parent_id"],{}).get("service"),elapsed_ms=r["duration_ms"],status=r["status"])
               for r in selected if r["service"]!="qbankctu.api"]
        (OUT/"traces.json").write_text(json.dumps(dict(spans=selected,links=links,received=len(traces)),indent=2),"utf8")
    print({k:len(v) for k,v in result.items() if isinstance(v,list)})
    target = (OUT/("accept-db.json" if "--accept" in sys.argv else "order-db.json" if "--order" in sys.argv else "postfix-db.json" if "--postfix" in sys.argv else "release-db.json" if "--release" in sys.argv else "final-db.json" if "--final" in sys.argv else "live-db.json" ))
    target.write_text(json.dumps(result,ensure_ascii=False),"utf8")
