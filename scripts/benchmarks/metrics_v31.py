"""Summaries from raw evidence only. Each denominator is a named measurement run."""
from __future__ import annotations

from collections import Counter
import csv
from datetime import datetime
import hashlib
import json
from math import ceil,sqrt
from pathlib import Path
import re
from statistics import mean

ROOT=Path("docs/v3/14-benchmark/repair")
LIVE=ROOT/"live"
OLD=ROOT.parent/"v31"
COMPLETE={"NEEDS_REVISION","AI_VERIFIED","AI_FAILED"}


def data(file):
    return json.loads(file.read_text("utf-8-sig"))


def rows(file):
    return [json.loads(line) for line in file.read_text("utf-8-sig").splitlines() if line.strip()]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def wilson(k,n):
    if not n:
        return None
    z=1.96
    mid=(k+z*z/2)/(n+z*z)
    delta=z*sqrt((k*(1-k/n)+z*z/4))/(n+z*z)
    return [round(mid-delta,4),round(mid+delta,4)]


def stats(seq):
    a=sorted(x for x in seq if x is not None)
    if not a:
        return {"n":0}
    return dict(n=len(a),p50=round(a[ceil(.5*len(a))-1],3),p95=round(a[ceil(.95*len(a))-1],3),
                mean=round(mean(a),3),maximum=round(a[-1],3))



def audit_normalization(records):
    # Independent of the production decoder, logging flags and status classification.
    expected={"PASS":{4,5},"FAIL":{0,1,2,3},"UNKNOWN":{None},"NOT_APPLICABLE":{None}}
    invalid=[]
    by_type={}
    raw={}
    for record in records:
        report=record["report"]
        group=by_type.setdefault(record["type"],dict(n=0,blind_agrees=0,complete=0,verified=0,
            unknown=Counter(),failed=Counter(),blockers=Counter(),missing_by_stage=Counter()))
        group["n"]+=1
        group["blind_agrees"]+=int(report["blind_comparison"].get("agrees_with_key") is True)
        group["complete"]+=int(report["decision"] in COMPLETE)
        group["verified"]+=int(report["decision"]=="AI_VERIFIED")
        group["blockers"].update(k.split(":")[0] for k in report["hard_gate_blockers"])
        for c in report["criterion_results"]:
            code=c["criterion_id"]
            score=c["ordinal_score"]
            verdict=c["verdict"]
            if isinstance(score,bool) or score not in expected.get(verdict,set()):
                invalid.append([record["attempt"],code,verdict,score])
            if verdict=="UNKNOWN":
                group["unknown"][code]+=1
                group["missing_by_stage"][c["stage"].split("_")[0]]+=1
            if verdict=="FAIL":
                group["failed"][code]+=1
        for batch in record.get("batches",[]):
            try:
                decoded=json.loads(batch.get("raw_output") or "{}")
            except ValueError:
                continue
            if not isinstance(decoded,dict) or not isinstance(decoded.get("criteria"),dict):
                continue
            for code,value in decoded["criteria"].items():
                if not isinstance(value,dict):
                    continue
                normalized=(batch.get("normalized") or {}).get(code)
                choice=value.get("assessment")
                if choice and normalized and choice not in raw:
                    raw[choice]=dict(attempt=record["attempt"],criterion=code,output_sha256=batch.get("output_sha256"),
                        original=value,normalized=normalized)
    return dict(invalid=invalid,affected=sorted({x[0] for x in invalid}),by_type=by_type,first_examples=raw)


def evaluations(records):
    reports=[r["report"] for r in records]
    assert all(len(r["criterion_results"])==len({c["criterion_id"] for c in r["criterion_results"]})==71 for r in reports)
    n=len(records)
    results=Counter(r["decision"] for r in reports)
    complete=sum(results[k] for k in COMPLETE)
    bad={label:{r["attempt"] for r in records if label in json.dumps(r["report"])}
         for label in ("INVALID_VERDICT_SCORE","INVALID_SCORE")}
    evidence=[r["evidence_report"] for r in reports]
    agreement=sum(r["blind_comparison"].get("agrees_with_key") is True for r in reports)
    details=[c for ev in evidence for c in ev["claim_verdicts"]]
    calls=[t for r in records for t in ([r["blind"]]+r["batches"]+r["nli"].get("sub_calls",[])) if t]
    raw_nli=[]
    malformed_nli=0
    for record in records:
        for call in record["nli"].get("sub_calls",[]):
            try:
                obj=json.loads(call.get("raw_output") or "")
                if isinstance(obj,dict):
                    raw_nli.append(obj)
                else:
                    malformed_nli+=1
            except ValueError:
                malformed_nli+=1
    return dict(n=n,normalization=audit_normalization(records),counts=results,complete=complete,complete_ci=wilson(complete,n),
                verified=results["AI_VERIFIED"],verified_ci=wilson(results["AI_VERIFIED"],n),
                invalid={k:sorted(v) for k,v in bad.items()},invalid_union=len(set().union(*bad.values())),
                attempts=[r["attempt"] for r in records],blind_agreement=agreement,
                malformed_nli=malformed_nli,nli_missing_reason=sum(r.get("verdict") in ("SUPPORTED","CONTRADICTED") and not
                                       (r.get("difference_analysis") or "").strip() for r in raw_nli),
                claims=len(details),claim_status=Counter(c["verdict"] for c in details),
                bound_claims=sum(bool(c.get("source_quote") and c.get("evidence_span_ids")) for c in details),
                integrity=Counter(ev["source_integrity"] for ev in evidence),
                citations=Counter(ev["citation_validity"] for ev in evidence),
                entailment=Counter(ev["entailment"] for ev in evidence),
                unknown=Counter(c["criterion_id"] for r in reports for c in r["criterion_results"] if c["verdict"]=="UNKNOWN"),
                failure=Counter(c["criterion_id"] for r in reports for c in r["criterion_results"] if c["verdict"]=="FAIL"),
                seconds=stats(r["seconds"] for r in records),inference_s=round(sum(r["seconds"] for r in records),3),
                ttft_ms=stats(t.get("ttft_ms") for t in calls),tps=stats(t.get("tokens_per_sec") for t in calls),
                load_ms=stats(t.get("load_ms") for t in calls),retry_groups=sum(
                    str(t.get("batch_index")).startswith("retry") for t in calls),
                digest=sorted({r["digest"] for r in records}),rubric=sorted({r["rubric"] for r in records}))


def cohort(base,total):
    g=rows(base/"cohort.jsonl")
    e=rows(base/"gemma3.jsonl")
    assert len(g)==total and [r["attempt_index"] for r in g]==list(range(1,total+1))
    actual={r["attempt"]:r for r in e}
    assert set(actual)=={r["attempt_index"] for r in g if r["status"]=="GENERATED_DRAFT"} and len(actual)==len(e)
    assert all(not r.get("draft") or r["draft"]["question_type"]==r["question_type"] for r in g)
    cells=[]
    for qt,lang in sorted({(r["question_type"],r["language"]) for r in g}):
        group=[r for r in g if (r["question_type"],r["language"])==(qt,lang)]
        status=Counter(r["status"] for r in group)
        decisions=Counter(actual[r["attempt_index"]]["report"]["decision"] for r in group if r["attempt_index"] in actual)
        cells.append([qt,lang,len(group),status["GENERATED_DRAFT"],status["LLM_ERROR"],status["REJECTED_DUPLICATE"],
                      len(group)-status["GENERATED_DRAFT"]-status["LLM_ERROR"]-status["REJECTED_DUPLICATE"],
                      sum(decisions.values()),sum(decisions[k] for k in COMPLETE),decisions["AI_VERIFIED"]])
    return dict(attempts=total,status=Counter(r["status"] for r in g),evaluations=evaluations(e),cells=cells,
                proposed_review=0,refined=0,approved=0,standalone=True,draft_ci=wilson(len(e),total),
                generator_digest=sorted({r["digest"] for r in g}),time_ms=stats(r["wall_ms"] for r in g),
                ttft_ms=stats(r["ttft_ms"] for r in g),tps=stats(r["tokens_per_sec"] for r in g))


def dedup():
    output={}
    for name,group in data(ROOT/"dedup.json").items():
        a=group["results"]
        by=Counter((r["truth"],r["decision"]) for r in a)
        tp,fp,tn,fn=by[True,"DUPLICATE"],by[False,"DUPLICATE"],by[False,"DISTINCT"],by[True,"DISTINCT"]
        rp,rn=by[True,"REVIEW"],by[False,"REVIEW"]
        positives=tp+fn+rp
        negatives=fp+tn+rn
        assert positives+negatives==len(a)
        output[name]=dict(n=len(a),tp=tp,fp=fp,tn=tn,fn=fn,review_pos=rp,review_neg=rn,
                          precision=round(tp/(tp+fp),4) if tp+fp else None,recall=round(tp/positives,4),
                          recall_ci=wilson(tp,positives),f1=round(2*tp/(positives+tp+fp),4),
                          false_merge=round(fp/negatives,4),escape=round(fn/positives,4),
                          coverage=round((tp+fp+tn+fn)/len(a),4),seconds=group["seconds"],peak_kib=group["peak_kib"])
    return output


def resources():
    groups={}
    for file in ["resource","resume","release"]:
        records=list(csv.DictReader((ROOT/(file+".csv")).read_text("utf-8-sig").splitlines()))
        time=[datetime.fromisoformat(r["utc"].replace("Z","+00:00")) for r in records]
        gaps=[(b-a).total_seconds() for a,b in zip(time,time[1:])]
        def values(key):
            return [int(r[key]) for r in records if r.get(key,"").isdigit()]
        containers={}
        for r in records:
            for service,size,unit in re.findall(r"(QBankCTU-[\w-]+)=([\d.]+)([KMG]iB)",r.get("containers","")):
                containers[service]=max(containers.get(service,0),round(float(size)*{"KiB":1/1024,"MiB":1,"GiB":1024}[unit],2))
        groups[file]=dict(start=records[0]["utc"],end=records[-1]["utc"],samples=len(records),gaps=stats(gaps),
                          missing_windows=[time[i].isoformat() for i,g in enumerate(gaps) if g>45],
                          host_gib=round(max(values("used_kib"))/1048576,3),
                          minimum_free_gib=round(min(values("free_kib"))/1048576,3),
                          wsl_gib=round(max(values("wsl_bytes"))/2**30,3),
                          gpu_mib=max(values("gpu_mib")),container_mib=containers)
    return groups


def ocr():
    results=data(ROOT/"ocr.json")["results"]
    output=[]
    for lang,dpi,psm in sorted({(r["lang"],r["dpi"],r["psm"]) for r in results}):
        subset=[r for r in results if (r["lang"],r["dpi"],r["psm"])==(lang,dpi,psm)]
        output.append([lang,dpi,psm,len(subset),round(mean(r["cer"] for r in subset),4),
                       round(mean(r["wer"] for r in subset),4),
                       *[sum(r[k] for r in subset) for k in ("reading_order","table_rows_in_order","formula_exact","code_exact")],
                       round(sum(r["seconds"] for r in subset),2)])
    return output


def retrieval():
    output=[]
    for name,expected in [("historical",105),("heldout",7)]:
        records=rows(ROOT/(name+"-retrieval.jsonl"))
        assert len(records)==expected and len(set(r["index"] for r in records))==expected
        for method in records[0]["candidates"]:
            hits=neg=abstain=count=0
            times=[]
            for r in records:
                cand=r["candidates"][method]
                times.append(cand["elapsed"])
                if not r["target"]:
                    neg+=1
                    abstain+=int(cand["status"]!="SUFFICIENT" if method=="corrective" else not cand["passages"])
                else:
                    tags={tag for passage in cand["passages"] for tag in re.findall(r"\[([ph]\d+)\]",passage)}
                    hits+=int(set(r["target"].split("+"))<=tags)
                    count+=1
            output.append([name,method,count,hits,neg,abstain,stats(times)["p95"]])
    return output


def answers():
    a=rows(ROOT/"answer-probe.jsonl")
    assert len(a)==70 and len({(r["method"],r["case"]) for r in a})==70
    output=[]
    for split in ("historical","heldout"):
        for method in sorted({r["method"] for r in a}):
            group=[r for r in a if r["method"]==method and r["case"].startswith(split)]
            pos=[r for r in group if r["expected"]]
            neg=[r for r in group if not r["expected"]]
            output.append([split,method,len(pos),sum(r["reference_hit"] for r in pos),
                sum(r["exact_citation"] for r in pos),sum(r["valid"] for r in pos),len(neg),
                sum(r["valid"] for r in neg),sum("error" in r for r in group),stats(r["seconds"] for r in group)["p95"]])
    return output


def compare():
    old=rows(OLD/"gemma3.jsonl")
    replay=rows(ROOT/"gemma3.jsonl")
    control=rows(ROOT/"llama.jsonl")
    first={}
    for r in rows(OLD/"cohort.jsonl"):
        if r["status"]=="GENERATED_DRAFT":
            first.setdefault((r["language"],r["question_type"]),r["attempt_index"])
    ids=set(first.values())
    assert len(ids)==len(control)==14 and ids=={r["attempt"] for r in control}
    assert len(old)==len(replay)==44 and {r["attempt"] for r in old}=={r["attempt"] for r in replay}
    paired=[r for r in replay if r["attempt"] in ids]
    equality={}
    for a in paired:
        b=next(r for r in control if r["attempt"]==a["attempt"])
        equality[str(a["attempt"])]={
            "source":a["report"]["evidence_report"]["independent_evidences"]==b["report"]["evidence_report"]["independent_evidences"],
            "blind":a["blind"].get("blind_input")==b["blind"].get("blind_input"),
            "rubric":a["rubric"]==b["rubric"],
        }
    return dict(old=evaluations(old),replay=evaluations(replay),paired=evaluations(paired),
                control=evaluations(control),pair_check=equality)


def modes():
    output=[]
    records=rows(ROOT/"modes.jsonl")
    assert len(records)==8
    samples={r["attempt"] for r in records}
    for r in records+[dict(item,mode="grouped_6_bounded_2") for item in rows(ROOT/"gemma3.jsonl") if item["attempt"] in samples]:
        if "report" in r:
            entries=[c for c in r["report"]["criterion_results"] if c["applicable"]]
            cites=sum(bool(c["evidence_refs"]) for c in entries)
            missing=sum(c["verdict"]=="UNKNOWN" for c in entries)
            decision=r["report"]["decision"]
            total=len(entries)
        else:
            decision="COMPLETE_CONTROL" if r["complete"] else "INCOMPLETE_CONTROL"
            total=len(r["expected"])
            cites=sum(bool(c[2]) for c in r["normalized"].values())
            missing=total-sum(c[0]!="UNKNOWN" for c in r["normalized"].values())
        output.append([r["mode"],r["attempt"],r["lang"],total,cites,missing,decision,round(r["seconds"],2)])
    return output


def evaluation_audit(expected_ids: list[str], rubric: str) -> dict:
    """Keep per-attempt QA results reviewable without including repeated prompts or private files."""
    order = sorted(expected_ids)
    assert len(set(order)) == len(order) == 71

    def summary(results, evidence):
        values = {item["criterion_id"]: item for item in results}
        assert len(values) == len(results) == 71 and sorted(values) == order
        claims = (evidence or {}).get("claim_verdicts") or []
        return dict(
            verdicts=[values[key]["verdict"] for key in order],
            ordinal_scores=[values[key]["ordinal_score"] for key in order],
            blocks=[key for key in order if values[key]["blocks_hard_gate"]],
            evidence=(evidence or {}).get("verdict"),
            claims={claim["claim_id"]: claim["verdict"] for claim in claims},
        )

    sources = {
        "baseline": OLD/"gemma3.jsonl",
        "replay": ROOT/"gemma3.jsonl",
        "control": ROOT/"llama.jsonl",
        "new": ROOT/"new/gemma3.jsonl",
        "second": ROOT/"second/gemma3.jsonl",
    }
    trials = {}
    examples = {}
    for name, path in sources.items():
        trials[name] = []
        for line, item in enumerate(rows(path), 1):
            report = item["report"]
            assert item["rubric"] == report["rubric_hash"] == rubric
            trials[name].append(dict(
                line=line, attempt=item["attempt"], language=item["lang"], question_type=item["type"],
                model=item["model"], seconds=item["seconds"], decision=report["decision"],
                score=report["weighted_score"], hard_gate=report["hard_gate_passed"],
                **summary(report["criterion_results"], report.get("evidence_report")),
            ))
            if name not in examples and item.get("batches") and (item.get("nli") or {}).get("sub_calls"):
                def raw_fields(call):
                    return {k: call[k] for k in ("prompt_sha256","output_sha256","raw_output") if k in call}
                examples[name] = dict(line=line, attempt=item["attempt"],
                                      semantic=raw_fields(item["nli"]["sub_calls"][0]),
                                      pedagogical=raw_fields(item["batches"][0]))
    live = data(LIVE/"accept-db.json")
    versions = {q["id"]: q for q in live["question_versions"]}
    runs = []
    for record in live["evaluation_runs"]:
        version = versions[record["question_version_id"]]
        results = [c for c in live["criterion_results"] if c["evaluation_run_id"] == record["id"]]
        assert record["raw_telemetry_json"]["rubric_hash"] == rubric
        runs.append(dict(
            id=record["id"], question_version_id=record["question_version_id"], question_type=version["question_type"],
            created=record["created_at"], decision=record["decision"], score=record["weighted_score"],
            hard_gate=record["hard_gate_passed"], blockers=record["hard_gate_blockers"],
            **summary(results, record["evidence_report_json"]),
            reasons={c["criterion_id"]:c["reason"] for c in results if c["blocks_hard_gate"] or c["verdict"]=="UNKNOWN"},
            references={c["criterion_id"]:c["evidence_refs"] for c in results if c["evidence_refs"]},
            claims_with_evidence=record["evidence_report_json"].get("claim_verdicts"),
        ))
    assert len(runs)*len(order) == len(live["criterion_results"])
    return dict(criterion_order=order, files={key:path.as_posix() for key,path in sources.items()},
                rules="verdicts, ordinal_scores follow criterion_order. Null is preserved. Lines start at 1. "
                      "Control uses the preselected subset of replay. Do not add it to the replay total.",
                standalone=trials, first_raw_examples=examples, integrated=runs, batch_receipts=live["evaluation_batches"])


def persistence_check(include_ui: bool):
    before,restore,after,pre,post=[data(LIVE/f"db-{name}.json") for name in
                                 ("before","restore","after","restart-before","restart-after")]
    base,restored,final,first,last=[data(LIVE/f"cas-{name}.json") for name in
        ("before","isolated-initial","demo-final","isolated-restart-before","isolated-restart-after")]
    original=before["tables"]
    differences=[k for k,r in original.items() if after["tables"].get(k)!=r]
    extra={k:v["rows"] for k,v in after["tables"].items() if k not in original}
    persistence=dict(restored=original==restore["tables"],common=len(original),differences=differences,new=extra,
                     migrated=after["schema"],preserved=not differences and extra=={"evaluation_batches":0},
                     restart=pre["tables"]==post["tables"],count=len(pre["tables"]),
                     cas=base==restored==final and all(x["ok"] for x in final),blobs=len(final),
                     cas_restart=first==last and all(x["ok"] for x in last),test_blobs=len(last))
    if not include_ui:
        return persistence
    mobile_before,mobile_after=[data(LIVE/f"db-ui-{name}.json") for name in ("before","after")]
    cas_before,cas_after=[data(LIVE/f"cas-isolated-ui-{name}.json") for name in ("before","after")]
    persistence.update(ui_restart=mobile_before["tables"]==mobile_after["tables"],ui_count=len(mobile_after["tables"]),
                       ui_cas=base==cas_before==cas_after and all(x["ok"] for x in cas_after),ui_blobs=len(cas_after))
    return persistence


def verification():
    persistence=persistence_check(include_ui=True)
    stack=data(LIVE/"demo-health.json")["services"]
    traces=data(LIVE/"traces.json")
    links=data(LIVE/"prior-traces.json")["links"]+traces["links"]
    live=data(LIVE/"accept-db.json")
    locust=data(LIVE/"accept-locust.json")
    security=data(LIVE/"accept-protocol.json")
    steps=data(LIVE/"accept-browser.json")
    auth=data(LIVE/"scope.json")
    admin=data(LIVE/"admin.json")
    ui_check=data(LIVE/"scope-ui.json")
    assert len(ui_check["screens"])==17 and len(ui_check["checks"])==59 and ui_check["passed"]
    trial=data(LIVE/"isolated-initial-health.json")
    assert len(stack)==9
    counts=Counter(r["decision"] for r in live["evaluation_runs"])
    labels={r["id"]:r["question_type"] for r in live["question_versions"]}
    latest={r["current_version_id"] for r in live["questions"]}
    types=[]
    for n in range(1,8):
        qt=f"TYPE-0{n}"
        versions=[r for r in live["question_versions"] if r["question_type"]==qt]
        runs=[r for r in live["evaluation_runs"] if labels[r["question_version_id"]]==qt]
        types.append([qt,len({v["question_id"] for v in versions}),len(runs),sum(r["decision"] in COMPLETE for r in runs),
                      sum(r["decision"]=="AI_VERIFIED" for r in runs),sum(r["origin_type"]=="REFINED" for r in versions),
                      sum(r["id"] in latest and r["lifecycle_status"]=="COMPLETE" for r in versions)])
    primary=data(LIVE/"accept-queued.json")["job_id"]
    extra=data(LIVE/"type05.json")["queued"]["job_id"]
    terminal=data(LIVE/"terminal-check.json")["queued"]["job_id"]
    generations=[]
    for jid,n in ((primary,7),(extra,1),(terminal,1)):
        job,=[r for r in live["jobs"] if r["id"]==jid]
        result=job["result_json"]
        generated=result["generated_count"]
        assert len(result["outcomes"])==n
        generations.append(dict(job=jid,requested=n,actual=generated,stored=job["status"],
          full=generated==n,shortfall=n-generated,
          outcomes=[[r["question_type"],r["status"]] for r in result["outcomes"]]))
    checks=dict(browser=steps["passed"] and generations[0]["full"],browser_steps=steps["passed"],
                generation=generations,negative=security,roles=auth["passed"],catalog=admin["passed"],
                ui_regression=dict(roles=ui_check["passed"],assertions=len(ui_check["checks"]),routes=len(ui_check["screens"]),
                                   actions=ui_check["interactions"]),
                scope_assertions=len(auth["checks"]),routes=len(auth["screens"]),load=locust["stats"][-1],
                identities=locust["identities"],db=persistence,types=types,decisions=counts,real_labels=False,
                http_to_worker=sum(r["parent"]=="qbankctu.api" and r["service"]=="qbankctu.worker" for r in links),
                worker_to_ai=sum(r["parent"]=="qbankctu.worker" and r["service"]=="qbankctu.ai" for r in links),
                recovery=all(not s["oom"] and not s["restarts"] and not s["exit"] for s in stack+trial["services"]),
                image_parity=(data(LIVE/"isolated-active.json")==data(LIVE/"demo-active.json") and
                              all(data(LIVE/(demo+suffix))==data(LIVE/(isolated+suffix))
                                  for demo,isolated in [("before-mobile-demo-","isolated-"),("demo-","isolated-ui-")]
                                  for suffix in ("active.json","web.json"))))
    return checks


def measured():
    knowledge=data(ROOT/"knowledge.json")
    probes=rows(ROOT/"answer-probe.jsonl")
    strict=[r for r in probes if not r["expected"] and r["valid"]
            and r.get("raw",{}).get("answer","").strip().upper() in ("INSUFFICIENT","")]
    return dict(strict_negative=dict(n=sum(not r["expected"] for r in probes),passed=len(strict),
                                     by_arm=Counter(r["method"] for r in strict)),
                comparison=compare(),primary=cohort(ROOT/"new",56),second=cohort(ROOT/"second",7),
                resources=resources(),ocr=ocr(),dedup=dedup(),retrieval=retrieval(),answers=answers(),modes=modes(),
                knowledge=dict(n=len(knowledge),verbatim=sum(r["verbatim"] for r in knowledge),
                               exact=sum(len(r["spans"])==1 and r["spans"][0]["exact"] for r in knowledge)),
                history=rows(ROOT/"sequence.jsonl"),verification=verification(),
                raw_sha256={p.as_posix():digest(p) for p in sorted(ROOT.rglob("*")) if p.is_file()})
