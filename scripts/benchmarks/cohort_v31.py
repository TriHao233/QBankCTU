"""56 preassigned slots. Fixed bilingual fixture and retrieval. No replacements."""
import os
from pathlib import Path

import run_exp10_and_50plus as exp

out = Path(os.environ.get("OUT_DIR", "/out")) / "cohort.jsonl"
out.parent.mkdir(exist_ok=True, parents=True)
if out.exists() and len(out.read_text("utf8").splitlines()) >= 56:
    raise SystemExit(0)
os.environ["V31_COHORT_PATH"] = str(out)
canonical, retriever, scope, units = exp._build_benchmark_retriever()
# Only the fresh cohort uses the corrected source map. Keep the old replay immutable.
for unit, section in zip(units, exp.CORPUS_SECTIONS, strict=True):
    fact = section["text"]
    matched = [s for s in canonical.source_spans if s.evidence_eligible and s.exact_text == fact]
    if len(matched) != 1:
        raise ValueError(f"Ambiguous or absent canonical paragraph for {unit.knowledge_unit_id}")
    unit.source_span_ids = [matched[0].span_id]
    unit.definition = fact
    unit.atomic_facts = [fact]
slots = []
for i in range(8):
    lang = ("vi", "en")[i % 2]
    indices = [j for j, s in enumerate(exp.CORPUS_SECTIONS) if s["lang"] == lang]
    for n in range(7):
        slots.append(dict(question_type=f"TYPE-0{n+1}", lang=lang,
                          sec_idx=indices[(n + i//2) % len(indices)], difficulty=("EASY","MEDIUM","HARD")[(n+i)%3]))
exp._run_generator_batch(model_name="qwen3.5:4b", model_family="qwen3.5", base_url="http://ollama:11434",
                         slots=slots, retriever=retriever, scope=scope, kus_by_idx=units)
