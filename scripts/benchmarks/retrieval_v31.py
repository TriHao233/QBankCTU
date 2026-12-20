"""Frozen 105-query bilingual engineering comparison. One model per process."""
import json
import resource
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModel, AutoTokenizer

from modules.rag.bm25 import OkapiBM25Index
from run_cpu_rag_dedup_ocr_benchmarks import RAG_PASSAGES, _build_105_queries

torch.set_num_threads(3)
name = sys.argv[1]
revision = "5617a9f61b028005a4858fdac845db406aefb181"
folder = "/cmp/e5" if name == "e5" else "/hf/hub/models--BAAI--bge-m3/snapshots/" + revision
started = time.perf_counter()
tok = AutoTokenizer.from_pretrained(folder, local_files_only=True)
model = AutoModel.from_pretrained(folder, local_files_only=True).eval()
if name == "bge":
    linear = torch.nn.Linear(model.config.hidden_size, 1)
    linear.load_state_dict(torch.load("/cmp/sparse_linear.pt", weights_only=True, map_location="cpu"))
    linear.eval()
load_sec = time.perf_counter() - started


@torch.inference_mode()
def encode(text, prefix):
    inp = tok((prefix + text) if name == "e5" else text, return_tensors="pt", truncation=True, max_length=512)
    h = model(**inp).last_hidden_state[0]
    weights = {}
    if name == "bge":
        for i, w in zip(inp.input_ids[0].tolist(), linear(h).squeeze(-1).relu().tolist()):
            if i not in tok.all_special_ids and w > 0:
                weights[i] = max(w, weights.get(i, 0))
        dense = h[0]
    else:
        dense = h.mean(dim=0)
    return torch.nn.functional.normalize(dense, dim=0), weights


docs = {i: t for i, _, _, t in RAG_PASSAGES}
corpus = {i: encode(t, "passage: ") for i, t in docs.items()}
bm25 = OkapiBM25Index()
bm25.add_documents([(i,t,{}) for i,t in docs.items()])
answerable, negatives = _build_105_queries()
results = []
for repeat in range(2):
    for i, language, query in answerable + [(None, None, q) for q in negatives]:
        start = time.perf_counter()
        vec, sparse = encode(query, "query: ")
        scores = {p: float(vec @ v) for p,(v,_) in corpus.items()}
        ranks = {name: sorted(scores, key=scores.get, reverse=True)}
        dense_ms = (time.perf_counter()-start)*1000
        start = time.perf_counter()
        if name == "bge":
            sp = {p: sum(w*s.get(k,0) for k,w in sparse.items()) for p,(_,s) in corpus.items()}
            ranks["sparse"] = [p for p in sorted(sp, key=sp.get, reverse=True) if sp[p] > 0]
        sparse_ms = (time.perf_counter()-start)*1000
        start = time.perf_counter()
        ranks["bm25"] = [d["id"] for d in bm25.search(query)]
        bm_ms = (time.perf_counter()-start)*1000
        if name == "bge":
            rr = {p:sum(1/(61+r.index(p)) for r in [ranks[name],ranks["bm25"]] if p in r) for p in docs}
            ranks["rrf"] = sorted(rr, key=rr.get, reverse=True)
        results.append(dict(pid=i, language=language, query=query, repeat=repeat, ranks=ranks,
                            dense_ms=dense_ms, sparse_dot_ms=sparse_ms, bm_ms=bm_ms, lexical_weights=sparse))
    print(name, repeat, len(results), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, flush=True)
out = dict(model=name, load_sec=load_sec, maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
           docs=docs, results=results)
Path(f"/out/{name}.json").write_text(json.dumps(out,ensure_ascii=False),encoding="utf8")
