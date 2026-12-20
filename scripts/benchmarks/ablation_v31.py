"""EXP-08/09. Compare at identical 64-word-token caps, using fixed source IDs from EXP-05/06."""
import json
from pathlib import Path
from time import perf_counter

from modules.rag.bm25 import OkapiBM25Index, tokenize_multilingual


def index(parts):
    result = OkapiBM25Index()
    result.add_documents([(key, text, {}) for key, text in parts.items()])
    return result


def words(text):
    return set(tokenize_multilingual(text, include_folded=False))


def main(answer_probe: bool = False):
    root = Path("/out")
    frozen = json.loads((root / "bge.json").read_text("utf8"))
    docs = frozen["docs"]
    stream = " ".join(docs.values()).split()
    fixed = {str(i): " ".join(stream[i:i+16]) for i in range(0,len(stream),16)}
    sections = {p+"-"+str(i):" ".join(text.split()[i:i+16])
                for p,text in docs.items() for i in range(0,len(text.split()),16)}
    indexes = {"fixed":index(fixed),"flat":index(sections)}
    rows = []
    for ix,entry in enumerate(frozen["results"]):
        if answer_probe and ix not in {0,6,80}:
            continue
        start = perf_counter()
        q, target, ranks = entry["query"], entry["pid"], entry["ranks"]
        ranked = {k:[r["id"] for r in m.search(q)] for k,m in indexes.items()}
        parents = list(dict.fromkeys(x.split("-")[0] for x in ranked["flat"]))
        candidates = dict(direct=[], naive=[" ".join(stream)], fixed=[fixed[i] for i in ranked["fixed"]],
                          flat=[sections[i] for i in ranked["flat"]], parent_child=[docs[i] for i in parents])
        for key in ("bge","bm25","rrf"):
            candidates[key] = [docs[i] for i in ranks[key]]
        # Controlled evidence-abstention ablation, separate from the production reranker.
        candidates["corrective_proxy"] = [s for s in candidates["rrf"] if len(words(q)&words(s))>=3]
        for key, parts in candidates.items():
            text = " ".join(" ".join(parts).split()[:64])
            complete = bool(target and docs[target] in text)
            output = dict(name=key, query=q, target=target, repeat=entry["repeat"], tokens=len(text.split()),
                          full_source=complete, abstain=not text, distractor_source=not target and bool(text),
                          answer_quality=None, measured_end_to_end=False)
            if answer_probe:
                output["context"]=text
                output["index"]=ix
                output.update(answer(q,text,ix,docs.get(target,"")))
            rows.append(output)
        rows[-1]["assembly_all_ms"] = 1000*(perf_counter()-start)
        if answer_probe:
            (root/"answer-probe.json").write_text(json.dumps(rows,ensure_ascii=False),"utf8")
            print(ix,flush=True)
    if answer_probe:
        return
    (root/"ablation.json").write_text(json.dumps(rows,ensure_ascii=False),"utf8")


def answer(query,context,index,reference):
    from modules.evaluation.ollama_v3_clients import _ollama_chat_json
    result = {}
    try:
        data, telemetry = _ollama_chat_json(model_name="qwen3.5:4b",base_url="http://ollama:11434",
            system_prompt="Answer in one short phrase with technical terms. Provide a short exact quote in the original language. "
                          "If there is context, use it exclusively and abstain when insufficient. "
                          "If context is empty, use your own knowledge and leave quote empty.",
            user_prompt=json.dumps(dict(query=query,context=context),ensure_ascii=False),temperature=0,
            json_schema=dict(type="object",properties=dict(abstain=dict(type="boolean"),
                answer=dict(type="string"),quote=dict(type="string")),required=["abstain","answer","quote"]))
        normalized=data["answer"].lower().replace(" ","")
        hit= {0: "lifo" in normalized and "o(1)" in normalized,
              6: "queue" in normalized or "hàngđợi" in normalized, 80:bool(data["abstain"])}[index]
        quote=data["quote"].strip()
        anchored=bool(len(quote)>=8 and quote in reference and quote in context)
        valid=bool(hit and anchored and not data["abstain"]) if index!=80 else bool(data["abstain"])
        result=dict(telemetry=telemetry,response=data,reference_term_hit=hit,exact_quote=anchored,
                    engineering_valid=valid,answer_quality="author rule only")
    except Exception as exc:
        result=dict(error=type(exc).__name__,engineering_valid=False)
    return result


if __name__=="__main__":
    import sys
    if "--answer" in sys.argv:
        from modules.evaluation.ollama_v3_clients import unload_ollama_model_verified
        try:
            main(True)
        finally:
            assert unload_ollama_model_verified("qwen3.5:4b","http://ollama:11434")
    else:
        main()
