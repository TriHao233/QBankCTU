"""Offline evidence lifecycle reference for QBANKCTU-V1.

Not a trust boundary, launcher, user authorization or application runtime.
Read-only inspection: never writes a historical registry, never creates PASS.
Input records must originate from reviewed run receipts. A matching hash proves
byte identity only, not validity, reviewer authority or actual test execution.
"""
from pathlib import Path
import hashlib
import re

HEX = re.compile(r"[0-9a-f]{64}")
VALID = {"PASS", "FAIL", "NOT_TESTED", "BLOCKED"}

def digest(root, relative):
    root = Path(root).resolve()
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError("artifact path must be relative")
    p = (root / relative).resolve()
    if not p.is_relative_to(root) or not p.is_file():
        raise ValueError("missing or out-of-root artifact")
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def inspect(root, records, baseline="QBANKCTU-V1"):
    """Return dependency-aware status; never issue approval or overwrite records.

    PASS records require at least one bound input and one bound evidence artifact,
    baseline binding, and explicit dependency revision pins. The consumer must
    independently authenticate evidence and review completeness.
    """
    by_id = {}
    for r in records:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str) or r["id"] in by_id:
            raise ValueError("invalid or duplicate id")
        by_id[r["id"]] = r
    cache, visiting = {}, set()
    def check(i):
        if i in cache:
            return cache[i]
        if i in visiting:
            raise ValueError("dependency cycle")
        if i not in by_id:
            return {"status":"BLOCKED","reason":"unknown dependency"}
        visiting.add(i)
        r = by_id[i]
        s = r.get("verdict")
        result = {"status":"BLOCKED","reason":"invalid record"}
        if r.get("baseline_id")==baseline and s in VALID and isinstance(r.get("revision"),str) and r["revision"]:
            if s != "PASS":
                result = {"status":s,"reason":"recorded verdict; not promoted"}
            else:
                inputs, proofs, deps = r.get("inputs"), r.get("proofs"), r.get("dependencies")
                if isinstance(inputs,dict) and inputs and isinstance(proofs,dict) and proofs and isinstance(deps,dict):
                    result = {"status":"CURRENT_CANDIDATE","reason":"hashes match; independent review required"}
                    for bindings in (inputs, proofs):
                        for p,h in bindings.items():
                            try:
                                ok = isinstance(h,str) and HEX.fullmatch(h) and digest(root,p)==h
                            except (ValueError,OSError,TypeError):
                                ok = False
                            if not ok:
                                result = {"status":"STALE","reason":"missing or changed artifact"}
                    for dep,revision in deps.items():
                        ds = check(dep)
                        if ds["status"]!="CURRENT_CANDIDATE" or by_id.get(dep,{}).get("revision")!=revision:
                            result = {"status":"STALE","reason":"dependency unavailable or changed"}
        visiting.remove(i)
        cache[i]=result
        return result
    for i in by_id:
        check(i)
    return cache
