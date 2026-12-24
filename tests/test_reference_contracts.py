import json
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from evidence_policy import inspect,digest
from qqaf_candidate import applicable,reduce_candidate,TYPES

CAT=json.loads((ROOT/"docs/quality/QQAF_Catalog.json").read_text(encoding="utf-8"))
class RubricTests(unittest.TestCase):
    def setUp(self):
        self.expected=applicable(CAT,TYPES[0],quantitative=False)
        self.rs=[{"id":c["id"],"verdict":"PASS","evidence_refs":{t:"proof" for t in c["evidence_types"]}} for c in CAT["criteria"] if c["id"] in self.expected]
    def run_gate(self, rs=None, ok=True, evidence=frozenset({"proof"})):
        return reduce_candidate(CAT,self.expected,self.rs if rs is None else rs,verified_evidence_ids=evidence,prerequisites_ok=ok)
    def test_catalog_ids_unique(self):
        self.assertEqual(len(CAT["criteria"]),len({c["id"] for c in CAT["criteria"]}))
    def test_all_types(self):
        for t in TYPES:
            with self.subTest(t=t):
                a=applicable(CAT,t,TYPES[0] if t==TYPES[-1] else None,False)
                self.assertIn("K01",a)
                self.assertNotIn("K05",a)
    def test_scenario_sba(self):
        a=applicable(CAT,TYPES[-1],TYPES[0],False)
        self.assertTrue({"SC01","SC03","SBA01"}<=a);self.assertNotIn("MR01",a)
    def test_scenario_mr(self):
        a=applicable(CAT,TYPES[-1],TYPES[1],True)
        self.assertTrue({"SC01","MR01","K05"}<=a);self.assertNotIn("SBA01",a)
    def test_unknown_subtype(self):
        with self.assertRaises(ValueError): applicable(CAT,TYPES[-1],None,False)
    def test_quantitative_unknown(self):
        with self.assertRaises(ValueError): applicable(CAT,TYPES[0],quantitative=None)
    def test_all_pass_only_candidate(self):
        self.assertEqual(self.run_gate(),"CANDIDATE_GATE_SATISFIED")
    def test_missing(self):
        self.assertEqual(self.run_gate(self.rs[:-1]),"INCOMPLETE")
    def test_duplicate(self):
        self.assertEqual(self.run_gate(self.rs+[self.rs[0]]),"INCOMPLETE")
    def test_unknown(self):
        self.rs[0]["verdict"]="UNKNOWN";self.assertEqual(self.run_gate(),"INCOMPLETE")
    def test_na_bypass(self):
        self.rs[0]["verdict"]="N/A";self.assertEqual(self.run_gate(),"INCOMPLETE")
    def test_no_proof(self):
        self.assertEqual(self.run_gate(evidence=set()),"INCOMPLETE")
    def test_no_independence(self):
        self.assertEqual(self.run_gate(ok=False),"INCOMPLETE")
    def test_content_fail(self):
        next(r for r in self.rs if r["id"]=="K01")["verdict"]="FAIL"
        self.assertEqual(self.run_gate(),"CANDIDATE_CONTENT_FAIL")
    def test_revision(self):
        next(r for r in self.rs if r["id"]=="L01")["verdict"]="FAIL"
        self.assertEqual(self.run_gate(),"CANDIDATE_REVISION_REQUIRED")
    def test_crosswalk_71(self):
        self.assertEqual(len({i for c in CAT["criteria"] for i in c["legacy_ids"]}),71)
class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for f in ("a","b","proof1","proof2"): (self.root/f).write_text(f)
        self.a=self.record("A","a","proof1",{})
        self.b=self.record("B","b","proof2",{"A":"r1"})
    def record(self,id,src,proof,deps):
        return dict(id=id,revision="r1",baseline_id="QBANKCTU-V1",verdict="PASS",inputs={src:digest(self.root,src)},proofs={proof:digest(self.root,proof)},dependencies=deps)
    def test_matching(self):
        self.assertEqual(inspect(self.root,[self.a,self.b])["B"]["status"],"CURRENT_CANDIDATE")
    def test_change_transitive(self):
        (self.root/"a").write_text("changed")
        self.assertEqual([r["status"] for r in inspect(self.root,[self.a,self.b]).values()],["STALE","STALE"])
    def test_unrelated_change(self):
        (self.root/"b").write_text("changed")
        self.assertEqual(inspect(self.root,[self.a,self.b])["A"]["status"],"CURRENT_CANDIDATE")
    def test_missing_artifact(self):
        (self.root/"proof1").unlink()
        self.assertEqual(inspect(self.root,[self.a])["A"]["status"],"STALE")
    def test_bad_baseline(self):
        self.a["baseline_id"]="old"
        self.assertEqual(inspect(self.root,[self.a])["A"]["status"],"BLOCKED")
    def test_old_failure(self):
        self.a["verdict"]="FAIL"
        self.assertEqual(inspect(self.root,[self.a,self.b])["B"]["status"],"STALE")
    def test_missing_dependency(self):
        self.assertEqual(inspect(self.root,[self.b])["B"]["status"],"STALE")
    def test_revision_mismatch(self):
        self.a["revision"]="r2"
        self.assertEqual(inspect(self.root,[self.a,self.b])["B"]["status"],"STALE")
    def test_empty_proof(self):
        self.a["proofs"]={}
        self.assertEqual(inspect(self.root,[self.a])["A"]["status"],"BLOCKED")
    def test_duplicate(self):
        with self.assertRaises(ValueError): inspect(self.root,[self.a,self.a])
    def test_cycle(self):
        self.a["dependencies"]={"B":"r1"}
        with self.assertRaises(ValueError): inspect(self.root,[self.a,self.b])
    def test_escape(self):
        with self.assertRaises(ValueError): digest(self.root,"../x")
    def test_no_mutation(self):
        before=json.dumps([self.a,self.b],sort_keys=True)
        inspect(self.root,[self.a,self.b])
        self.assertEqual(before,json.dumps([self.a,self.b],sort_keys=True))
if __name__=="__main__":
    unittest.main(verbosity=2)
