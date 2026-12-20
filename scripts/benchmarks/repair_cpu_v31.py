"""EXP-09/12. Engineering controls, not expert truth. Persist bounded contexts before any LLM work."""
import hashlib
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import torch
from dedup_v31 import TEST
from run_cpu_rag_dedup_ocr_benchmarks import (
    RAG_PASSAGES, build_rag_document, calibration_pairs, _build_105_queries,
)
from modules.generation.pair_verification import canonical_pair, verify_pair
from modules.knowledge.extractor import build_global_knowledge_map
from modules.rag.corrective import CorrectiveEvidenceRetriever
from modules.rag.hybrid_v3 import BgeM3CPUProvider, HybridRAGRetriever, RetrievalScope
from modules.rag.parent_child import build_parent_child_chunks
from modules.rag.pgvector_store import cosine_similarity
from modules.rag.reranker import BgeRerankerV2M3Provider

OUT=Path("/out/repair")
HOLDOUT=[
    ("h01","vi",["Hồ chứa","Cảnh báo"],"Kênh Cam gửi cảnh báo khi mực nước vượt 125 cm. Ở đúng 125 cm hệ thống không gửi cảnh báo."),
    ("h02","vi",["Hồ chứa","Bảo trì"],"Khi bảo trì, kênh Cam chỉ ghi nhật ký, không gửi cảnh báo. Mỗi phiên bảo trì dài 18 phút."),
    ("h03","en",["Lake","Sampling"],"Buoy L samples salinity every 9 minutes unless the sensor is offline."),
    ("h04","en",["Lake","Offline"],"Offline mode stores the last 6 readings and sends no measurements to shore."),
]
EXTRA=[
    ("h01","vi","Kênh Cam gửi cảnh báo khi mực nước vượt ngưỡng bao nhiêu cm?"),
    ("h02","vi","Mỗi phiên bảo trì kênh Cam dài bao nhiêu phút?"),
    ("h03","en","How often does buoy L sample salinity when online?"),
    ("h04","en","How many readings are stored when the buoy is offline?"),
    ("h01+h02","vi","Nếu nước vượt 125 cm và đang bảo trì thì kênh Cam có gửi cảnh báo không?"),
    (None,"en","What is the battery capacity of buoy L in ampere hours?"),
    (None,"vi","Kênh Cam lắp đặt ngày nào?"),
]
PAIRS=[
    (True,"definition","Define capillarity.","What is capillarity?"),
    (True,"case","Describe tidal locking.","DESCRIBE TIDAL LOCKING."),
    (True,"wording","Hãy định nghĩa lưu lượng.","Lưu lượng là gì?"),
    (True,"paraphrase","Nước ngưng tụ khi nào?","Khi nào nước ngưng tụ?"),
    (True,"alias","What is the pH of a neutral solution?","State the pH value of a neutral solution."),
    (True,"equivalent","Một lít bằng bao nhiêu ml?","Đổi 1 L sang mililít."),
    (False,"limit","At what time is the reservoir above 70 cm?","At what time is the reservoir above 90 cm?"),
    (False,"unit","What is the flow in L/s?","What is the flow in L/min?"),
    (False,"boundary","Does x >= 8 trigger the alarm?","Does x > 8 trigger the alarm?"),
    (False,"intent","Giải thích quá trình thẩm thấu.","Đo tốc độ thẩm thấu."),
    (False,"negation","Which sensor is calibrated?","Which sensor is not calibrated?"),
    (False,"condition","Xác định độ ẩm khi trời mưa.","Xác định độ ẩm khi trời nắng."),
]


def save(file, data):
    (OUT/file).write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf8")


def evaluate_pairs(model):
    all_results={}
    for name, pairs in (("calibration",calibration_pairs()),("historical",TEST),("heldout",PAIRS)):
        start=perf_counter()
        vectors=model.embed_texts([text for _,_,a,b in pairs for text in (a,b)])
        results=[]
        for i,(truth,label,x,y) in enumerate(pairs):
            sim=cosine_similarity(vectors[2*i], vectors[2*i+1])
            verdict=verify_pair(canonical_pair({"stem":x}), canonical_pair({"stem":y}),cosine=sim)
            results.append(dict(left=x,right=y,truth=truth,label=label,cosine=sim,decision=verdict))
        all_results[name]=dict(seconds=perf_counter()-start,results=results,
                               peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        print(name,len(pairs),flush=True)
    save("dedup.json", all_results)


def coverage():
    result=[]
    for name, sources in (("historical",RAG_PASSAGES),("heldout",HOLDOUT)):
        doc=build_rag_document(sources,"ver-"+name)
        knowledge=build_global_knowledge_map(doc)
        units=knowledge.knowledge_units
        for pid,lang,heading,truth in sources:
            expected=f"[{pid}] {truth}"
            spans=[s for s in doc.source_spans if s.evidence_eligible and s.exact_text==expected]
            matched=[u for u in units if set(u.source_span_ids)&{s.span_id for s in spans}]
            facts=[text for u in matched for text in u.atomic_facts]
            result.append(dict(split=name, pid=pid,lang=lang,heading=heading,truth=truth,
                spans=[{"start":s.char_start,"end":s.char_end,"sha256":s.content_hash,"id":s.span_id,
                        "exact":hashlib.sha256(expected.encode()).hexdigest()==s.content_hash} for s in spans],
                types=[u.knowledge_type for u in matched],facts=facts,unit_count=len(matched),
                section_coverage=knowledge.section_coverage_ratio,
                verbatim=" ".join(" ".join(facts).split())==" ".join(expected.split())))
    save("knowledge.json",result)


def retrieve(model):
    answerable, negatives=_build_105_queries()
    frozen=answerable+[(None,"",q) for q in negatives]
    assert len(frozen)==105
    baseline=json.loads((OUT.parent/"v31/bge.json").read_text("utf8"))
    assert [r["query"] for r in baseline["results"][:105]]==[q for _,_,q in frozen]
    reranker=BgeRerankerV2M3Provider(device="cpu",local_files_only=True)
    for split,sources,queries in (("historical",RAG_PASSAGES,frozen), ("heldout",HOLDOUT,EXTRA)):
        version="ver-"+split
        doc=build_rag_document(sources,version)
        scope=RetrievalScope(allowed_document_version_ids=[version],subject_id="subj-rag")
        ret=HybridRAGRetriever(embedding_provider=model,reranker=reranker)
        ret.index_chunk_set(build_parent_child_chunks(doc),subject_id=scope.subject_id)
        crag=CorrectiveEvidenceRetriever(ret,max_loops=2)
        dest=OUT/(split+"-retrieval.jsonl")
        done={json.loads(l)["index"] for l in dest.read_text("utf8").splitlines()} if dest.exists() else set()
        for i,(pid,lang,query) in enumerate(queries):
            if i in done:
                continue
            candidates={}
            for method,mode in [("dense","dense_only"),("bm25","bm25_only"),("hybrid","hybrid_rrf"),
                                ("hierarchical","hierarchical_hybrid"),("corrective",None)]:
                t0=perf_counter()
                hit=(ret.retrieve(query,scope=scope,mode=mode,top_k=5) if mode else
                     crag.retrieve_with_correction(query,scope=scope,top_k=5))
                passages=[ev.exact_source_text for ev in hit.evidences]
                assert all(ev.document_version_id==version for ev in hit.evidences)
                state=getattr(hit,"status","RETRIEVED")
                candidates[method]=dict(passages=passages,elapsed=perf_counter()-t0,status=state,
                    loops=getattr(hit,"loops_executed",1),ids=[e.source_span_ids for e in hit.evidences])
            assert reranker.active_provider.startswith("cross_encoder:")
            with dest.open("a",encoding="utf8") as out:
                print(json.dumps(dict(index=i,split=split,target=pid,lang=lang,query=query,candidates=candidates,
                    reranker=reranker.active_provider,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
                    ensure_ascii=False),file=out)
            if i%10==0:
                print(split,i,flush=True)


if __name__=="__main__":
    torch.set_num_threads(3)
    coverage()
    if "pairs" in sys.argv:
        evaluate_pairs(BgeM3CPUProvider())
    if "retrieval" in sys.argv:
        retrieve(BgeM3CPUProvider())
