"""Run from the host after Compose recreation with an idle demo queue."""
from datetime import datetime, timezone
import json

from snapshot_v31 import OUT, pg, run

if pg("select count(*) from v3_jobs where status in ('RUNNING','QUEUED','RETRYING')") != "0":
    raise RuntimeError("Queue is busy")
evidence = {"utc": datetime.now(timezone.utc).isoformat(), "scope": "synthetic inference only"}
for model in ("bge", "reranker", "qwen3.5:4b", "gemma3:4b"):
    code = f"""
import json, time, hashlib
model={model!r}
start=time.monotonic()
q='Which data structure uses FIFO?'
texts=['A queue implements first in first out (FIFO).','A stack uses LIFO.']
if model=='bge':
    from modules.rag.hybrid_v3 import BgeM3CPUProvider
    encoder=BgeM3CPUProvider()
    vectors=encoder.embed_texts([q]+texts)
    assert len(vectors)==3 and len(vectors[0])==1024
    result=dict(dim=1024,provider=encoder.provider_name,sha256=hashlib.sha256(json.dumps(vectors).encode()).hexdigest())
elif model=='reranker':
    from modules.rag.reranker import BgeRerankerV2M3Provider
    ranker=BgeRerankerV2M3Provider()
    ranking=ranker.rerank(q,texts,2)
    assert ranker.active_provider.startswith('cross_encoder:') and ranking[0][0]==0
    result=dict(ranking=ranking,provider=ranker.active_provider)
else:
    import httpx
    from modules.evaluation.ollama_v3_clients import unload_ollama_model_verified
    url='http://ollama:11434'
    with httpx.Client(timeout=150) as client:
        try:
            response=client.post(url+'/api/generate',json=dict(model=model,prompt=q+' Answer with a single word.',stream=False,think=False,options=dict(num_ctx=4096,num_predict=25,temperature=0)))
            response.raise_for_status()
            body=response.json()
            ps=client.get(url+'/api/ps').json()['models']
            assert len(ps)==1 and ps[0]['size_vram']>0
            result=dict(output=body['response'],tokens=body['eval_count'],resident=ps)
        finally:
            unloaded=unload_ollama_model_verified(model,url)
        assert unloaded
        result['verified_unload']=unloaded
result['elapsed']=time.monotonic()-start
print(json.dumps(result))
"""
    evidence[model] = json.loads(run("docker","exec","QBankCTU-worker","python","-c",code).splitlines()[-1])
    print(model,round(evidence[model]["elapsed"],3),flush=True)
    (OUT/"smoke.json").write_text(json.dumps(evidence,indent=2),"utf8")
