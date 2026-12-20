"""EXP-13 technical pilot, one VI and one EN True/False, never a source of eligibility decisions."""
import json
from pathlib import Path
from time import perf_counter
from pydantic import TypeAdapter

from modules.evaluation.ollama_v3_clients import _ollama_chat_json
from modules.generation.question_types_v3 import QuestionV3
from modules.evaluation.qqaf_catalog import QQAF_CRITERIA, RUBRIC_HASH
from evaluate_v31 import append, exp

root=Path("/out")
model,url="gemma3:4b","http://ollama:11434"
params=dict(model_name=model,model_family="gemma3",base_url=url,num_ctx=4096)
canonical,retriever,scope,_=exp._build_benchmark_retriever()
sample={}
for text in (root/"cohort.jsonl").read_text("utf8").splitlines():
    r=json.loads(text)
    if r["question_type"]=="TYPE-03" and r["status"]=="GENERATED_DRAFT":
        sample.setdefault(r["language"],r)

target=root/"modes.jsonl"
assert not target.exists()
for lang,r in sample.items():
    q=TypeAdapter(QuestionV3).validate_python(r["draft"])
    solver=exp.OllamaBlindSolverClient(**params)
    verifier=exp.OllamaSemanticEvidenceVerifier(**params)
    evaluator=exp.OllamaGroupedPedagogicalEvaluator(**params)
    engine=exp.IndependentEvaluatorPipeline(blind_solver=solver,semantic_verifier=verifier,
                                            pedagogical_evaluator=evaluator,retriever=retriever)
    def save(eid,dto,res):
        append(root/"mode-blind.jsonl",dict(eid=eid,dto=dto.model_dump(),result=res.model_dump()))
    start=perf_counter()
    report=engine.evaluate(q,canonical_doc=canonical,scope=scope,expected_version_number=q.version_number,persist_blind=save)
    meta=dict(rubric=RUBRIC_HASH,attempt=r["attempt_index"],lang=lang,model=model)
    append(target,dict(**meta,mode="independent_grouped",seconds=perf_counter()-start,
        blind=solver.last_telemetry,nli=verifier.last_telemetry,batches=evaluator.last_telemetry,
        report=report.model_dump(mode="json")))
    rules={c.criterion_id:c.criterion_name for c in QQAF_CRITERIA}
    ev=report.evidence_report
    for mode in ("single_pass","after_independent_checks"):
        # On the second arm reuse identical blind and semantic results, never present generator keys to those stages.
        body=dict(stem=q.stem,key=q.correct_boolean,source=ev.independent_evidences[:2],rules=rules)
        if mode=="after_independent_checks":
            body.update(blind=report.blind_comparison.model_dump(mode="json"),semantic=ev.entailment)
        start=perf_counter()
        try:
            parsed,tel=_ollama_chat_json(model_name=model,base_url=url,temperature=0,
                system_prompt="Assess all 71 IDs. Return PASS, FAIL, UNKNOWN or NA for each. Never invent evidence.",
                user_prompt=json.dumps(body,ensure_ascii=False),
                json_schema=dict(type="object",required=list(rules),
                    properties={i:dict(type="string",enum=["PASS","FAIL","UNKNOWN","NA"]) for i in rules}))
            result=dict(raw=parsed,telemetry=tel,coverage=len(set(rules)&set(parsed)))
        except Exception as err:
            result=dict(error=type(err).__name__)
        append(target,dict(**meta,mode=mode,seconds=perf_counter()-start,eligible=False,**result))
    print(lang,report.decision,flush=True)
    assert exp.unload_ollama_model_verified(model,url)
