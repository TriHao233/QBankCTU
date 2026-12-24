"""Candidate rubric decision reducer. No semantic verifier or official approval.

Backend integration must produce verified typed evidence, server-owned applicability
and independent solver receipts. This reducer does not validate truth/permissions,
does not call LLM, does not mutate question state. Never import as an approval
authority. Use only for offline contract tests before expert policy activation.
"""
TYPES = ("SINGLE_BEST_ANSWER","MULTIPLE_RESPONSE","TRUE_FALSE",
         "FILL_IN_THE_BLANK","MATCHING","ORDERING","SCENARIO_BASED")
def applicable(catalog, item_type, scenario_subtype=None, quantitative=None):
    if item_type not in TYPES or type(quantitative) is not bool:
        raise ValueError("unknown type or quantitative applicability")
    if item_type == "SCENARIO_BASED":
        if scenario_subtype not in TYPES[:2]:
            raise ValueError("unknown scenario subtype")
        base = scenario_subtype
    else:
        if scenario_subtype is not None:
            raise ValueError("unexpected subtype")
        base = item_type
    return {c["id"] for c in catalog["criteria"] if c["applicability"] in
        ("ALL",base,item_type) or
        c["applicability"]=="CHOICE" and base in TYPES[:2] or
        c["applicability"]=="WHEN_QUANTITATIVE" and quantitative}

def reduce_candidate(catalog, expected, results, *, verified_evidence_ids, prerequisites_ok):
    """verified_evidence_ids is supplied by a separate trusted verifier; this is
    a synthetic interface for contract tests, not proof of external verification."""
    by_id={c["id"]:c for c in catalog["criteria"]}
    if not expected or not expected <= by_id.keys() or prerequisites_ok is not True:
        return "INCOMPLETE"
    if not isinstance(results,list) or any(not isinstance(r,dict) for r in results):
        return "INCOMPLETE"
    ids=[r.get("id") for r in results]
    if any(not isinstance(i,str) for i in ids) or len(ids)!=len(set(ids)) or set(ids)!=expected:
        return "INCOMPLETE"
    incomplete=False
    blocked=False
    revise=False
    for r in results:
        i=r["id"]
        verdict=r.get("verdict")
        refs=r.get("evidence_refs")
        if verdict not in ("PASS","FAIL") or not isinstance(refs,dict):
            incomplete=True
            continue
        # Every required evidence category needs at least one verifier-bound ID.
        if any(not isinstance(refs.get(t),str) or refs[t] not in verified_evidence_ids
               for t in by_id[i]["evidence_types"]):
            incomplete=True
            continue
        if verdict=="FAIL":
            blocked |= by_id[i]["severity"]=="BLOCK"
            revise |= by_id[i]["severity"]=="REVISE"
    if blocked:
        return "CANDIDATE_CONTENT_FAIL"
    if incomplete:
        return "INCOMPLETE"
    if revise:
        return "CANDIDATE_REVISION_REQUIRED"
    return "CANDIDATE_GATE_SATISFIED"
