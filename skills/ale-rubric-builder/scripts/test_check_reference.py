"""Synthetic gold gate regression tests; no LLM or evaluator execution."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
import test_check_handoff as fixtures
from check_reference import sha

class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.HandoffTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups); self.f.save()
        self.root=self.f.root; self.e,self.r,self.v,self.h=self.f.paths
        self.path=self.root/'reference.json'
        self.record=dict(task_id='synthetic',eligibility_sha256=sha(self.e),rubric_sha256=sha(self.r),points={},items={})
        self.observe_gold()
    def observe_gold(self):
        gold=self.root/'gold.json'
        for i,(field,value) in enumerate(json.loads(gold.read_text()).items()):
            row=dict(state='pass' if value==1 else 'fail',reason='Exact query requirement evaluated against gold',evidence=[dict(file='gold.json',sha256=sha(gold),locator=field,observation=f'{field}={value}')])
            self.record['points'][f'p{i}']=copy.deepcopy(row); self.record['items'][f'r{i}']=copy.deepcopy(row)
    def run_gate(self,status,code=2,save=True,early=False):
        if save: self.f.write(self.path,self.record)
        scripts=Path(__file__).parent
        cmd=[sys.executable,'-B',str(scripts/('check_reference.py' if early else 'check_handoff.py'))]
        cmd += [str(self.e),str(self.path)] if early else list(map(str,self.f.paths))
        p=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8'); self.assertTrue(p.stdout,p.stderr)
        r=json.loads(p.stdout); self.assertEqual((p.returncode,r['status']),(code,status),r); return r
    def test_valid_early(self):
        r=self.run_gate('REFERENCE_PASS',0,early=True); self.assertEqual(r['reference_qualified_counts'],dict(sota_only=7,both_failed=3))
    def test_valid_final(self):
        r=self.run_gate('READY_FOR_EVALUATOR',0); self.assertEqual(r['reference_check']['rubric_reference']['passed'],12)
    def test_missing_record(self): self.run_gate('REFERENCE_BLOCKED',save=False)
    def change_gold(self,field):
        gold=self.root/'gold.json'; d=json.loads(gold.read_text()); d[field]=0; self.f.write(gold,d); self.observe_gold()
    def test_gold_fails_sota_advantage(self):
        self.change_gold('field0'); r=self.run_gate('REFERENCE_CONFLICT',early=True); self.assertEqual(r['reference_qualified_counts']['sota_only'],6); self.run_gate('REFERENCE_CONFLICT')
    def test_gold_fails_shared_defect(self):
        self.change_gold('field7'); r=self.run_gate('REFERENCE_CONFLICT',early=True); self.assertEqual(r['reference_qualified_counts']['both_failed'],2)
    def test_final_fail_despite_candidate_pass(self):
        self.record['items']['r0']['state']='fail'; self.run_gate('REFERENCE_PASS',0,early=True); self.run_gate('REFERENCE_CONFLICT')
    def test_final_unknown(self):
        self.record['items']['r0'].update(state='unknown',evidence=[],reason='Cannot read gold'); self.run_gate('REFERENCE_BLOCKED')
    def test_candidate_unknown(self):
        self.record['points']['p0'].update(state='unknown',evidence=[],reason='Cannot read gold'); self.run_gate('REFERENCE_BLOCKED',early=True)
    def test_missing_candidate(self):
        del self.record['points']['p0']; self.run_gate('REFERENCE_BLOCKED',early=True)
    def test_missing_final(self):
        del self.record['items']['r0']; self.run_gate('REFERENCE_BLOCKED')
    def test_missing_evidence(self):
        self.record['items']['r0']['evidence']=[]; self.run_gate('REFERENCE_BLOCKED')
    def test_reference_changed(self):
        gold=self.root/'gold.json'; gold.write_text(gold.read_text()+' '); self.run_gate('REFERENCE_BLOCKED')
    def test_stale_rubric(self):
        self.record['rubric_sha256']='old'; self.run_gate('REFERENCE_BLOCKED')
    def test_stale_eligibility(self):
        self.record['eligibility_sha256']='old'; self.run_gate('REFERENCE_BLOCKED',early=True)
    def test_wrong_task(self):
        self.record['task_id']='wrong'; self.run_gate('REFERENCE_BLOCKED')
    def test_path_escape(self):
        self.record['items']['r0']['evidence'][0]['file']='../gold.json'; self.run_gate('REFERENCE_BLOCKED')
    def test_unknown_capability_preserved(self):
        self.f.unknown_cap(); self.f.save(); self.record.update(eligibility_sha256=sha(self.e),rubric_sha256=sha(self.r)); r=self.run_gate('IMPLEMENTATION_BLOCKED'); self.assertEqual(r['reference_check']['status'],'REFERENCE_PASS')
    def test_original_budget_still_blocks(self):
        for i in range(4): self.f.v['methods'][f'r{i}']['dependency']='mixed'
        self.f.save(); self.record.update(eligibility_sha256=sha(self.e),rubric_sha256=sha(self.r)); self.run_gate('IMPLEMENTATION_FAIL',1)
    def test_original_ineligible_without_reference(self):
        self.f.e['points'][0]['disposition']='excluded'; self.f.write(self.e,self.f.e); self.run_gate('INELIGIBLE',1,save=False)
    def test_manifest_gold_role(self):
        manifest=dict(uuid='synthetic',roles=dict(reference=dict(items=[dict(path='gold.json')]),sota_output=dict(delivery_state='provided_unread'),seed_output=dict(delivery_state='provided_unread')))
        self.f.write(self.root/'session.json',manifest); self.run_gate('READY_FOR_EVALUATOR',0)
        self.record['items']['r0']['evidence'][0].update(file='sota.json',sha256=sha(self.root/'sota.json')); self.run_gate('REFERENCE_BLOCKED')
    def test_automatic_completion_covered(self):
        self.f.e['points'][11]['disposition']='excluded'; self.f.h['items']['r11']['point_ids']=[]; self.f.r[11]['source']='model'; self.f.save()
        del self.record['points']['p11']; self.record.update(eligibility_sha256=sha(self.e),rubric_sha256=sha(self.r)); self.run_gate('READY_FOR_EVALUATOR',0)
        self.record['items']['r11']['state']='fail'; self.run_gate('REFERENCE_CONFLICT')

if __name__=='__main__': unittest.main()
