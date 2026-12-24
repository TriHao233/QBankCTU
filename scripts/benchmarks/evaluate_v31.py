"""EXP-11. Pair the first valid draft per type/language. Evaluate all drafts on baseline.

Fixed author corpus and retriever of EXP-10. No lecturer labels.
"""
import argparse
import json
from pathlib import Path
from time import perf_counter

from pydantic import TypeAdapter

import run_exp10_and_50plus as exp
from modules.generation.question_types_v3 import QuestionV3
from modules.evaluation.qqaf_catalog import RUBRIC_HASH


def append(path: Path, value: dict) -> None:
    with path.open("a", encoding="utf8") as out:
        print(json.dumps(value, ensure_ascii=False), file=out, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("family", choices=("gemma3", "llama"))
    parser.add_argument("--paired", action="store_true")
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--input", default="cohort.jsonl")
    parser.add_argument("--run", default="")
    args = parser.parse_args()
    url = "http://ollama:11434"
    model = "gemma3:4b" if args.family == "gemma3" else "llama3.2:3b-instruct-q4_K_M"
    digest = exp.get_ollama_model_digest(model, url)
    if not digest:
        raise RuntimeError("Missing evaluator")
    root = Path("/out") / args.run
    root.mkdir(parents=True,exist_ok=True)
    if args.input == "repair/second/cohort.jsonl":
        from repair_second_v31 import fixture
        canonical, retriever, scope, _ = fixture()
    else:
        canonical, retriever, scope, _ = exp._build_benchmark_retriever()
    data = [json.loads(line) for line in (Path("/out") / args.input).read_text("utf8").splitlines()]
    rows = [r for r in data if r["status"] == "GENERATED_DRAFT"]
    paired = {}
    for r in rows:
        paired.setdefault((r["language"], r["question_type"]), r)
    path = root / f"{args.family}.jsonl"
    seen = {json.loads(line)["attempt"] for line in path.read_text("utf8").splitlines()} if path.exists() else set()
    candidates = list(paired.values()) if args.paired else rows
    completed = 0
    for row in candidates[:args.limit]:
        index = row["attempt_index"]
        if index in seen:
            continue
        q = TypeAdapter(QuestionV3).validate_python(row["draft"])
        assert q.document_version_id == canonical.document_version_id
        params = dict(model_name=model, model_family=args.family, base_url=url, num_ctx=4096)
        solver = exp.OllamaBlindSolverClient(**params)
        verifier = exp.OllamaSemanticEvidenceVerifier(**params)
        evaluator = exp.OllamaGroupedPedagogicalEvaluator(**params)
        pipeline = exp.IndependentEvaluatorPipeline(blind_solver=solver, semantic_verifier=verifier,
                                                   pedagogical_evaluator=evaluator, retriever=retriever)

        def persist(eid, dto, result):
            append(root / "blind.jsonl", dict(evaluation_id=eid, attempt=index, digest=digest,
                                              dto=dto.model_dump(), result=result.model_dump()))

        start = perf_counter()
        report = pipeline.evaluate(q, canonical_doc=canonical, scope=scope,
                                   expected_version_number=q.version_number, persist_blind=persist)
        seconds = perf_counter() - start
        append(path, dict(attempt=index, model=model, digest=digest, rubric=RUBRIC_HASH, seconds=seconds,
                          lang=q.language, type=q.question_type, report=report.model_dump(mode="json"),
                          blind=solver.last_telemetry, nli=verifier.last_telemetry, batches=evaluator.last_telemetry,
                          ps=exp.get_ollama_running_models(url)))
        print(index, model, report.decision, round(seconds, 2), flush=True)
        completed += 1
        if args.batch_size and completed % args.batch_size == 0:
            released = exp.unload_ollama_model_verified(model, url)
            append(root / "bounded.jsonl", dict(after=len(seen) + completed, verified_unload=released))
            if not released:
                raise RuntimeError("Cannot release evaluator")
        if not exp.get_ollama_model_digest(model, url):
            raise RuntimeError("Ollama unavailable")
    if not exp.unload_ollama_model_verified(model, url):
        raise RuntimeError("Evaluator unload failed")


if __name__ == "__main__":
    main()
