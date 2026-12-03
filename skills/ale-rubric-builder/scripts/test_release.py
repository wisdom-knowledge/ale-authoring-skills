"""Workbench ver0.4-release integration regressions with the existing synthetic V4 fixture."""
import json
from contextlib import redirect_stderr
from io import StringIO
import unittest
from export_json import main, delivery_report
import test_check_reference as reference_fixtures


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.fixture = reference_fixtures.ReferenceTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.f = self.fixture.f
        self.root = self.f.root
        self.e, self.r, self.v, self.h = self.f.paths
        self.ref = self.fixture.path
        self.f.write(self.ref, self.fixture.record)
        self.mat = self.root / 'rubric-materials.json'
        self.roles = dict(task_id='synthetic', outputs=dict(sota='provided', seed='provided'), reference_files=['gold.json'])
        self.f.write(self.mat, self.roles)
        self.out = self.root / 'exports' / 'response.json'
    def run_export(self, draft=False, expected=None):
        args = [str(self.r), str(self.out), '--reply', 'Rubric prepared', '--review', str(self.v)]
        if draft: args.append('--draft')
        with redirect_stderr(StringIO()) as stderr:
            if expected and not draft:
                with self.assertRaises(ValueError): main(args)
                self.assertFalse(self.out.exists())
            else: main(args)
        report = json.loads(stderr.getvalue())
        if expected: self.assertEqual(report['delivery']['status'], expected)
        if self.out.exists():
            envelope = json.loads(self.out.read_text())
            self.assertEqual(set(envelope), {'schema','reply','rubrics'})
            self.assertEqual(envelope['schema'],'ale-rubric-result/v1')
            self.assertEqual(envelope['rubrics'], json.loads(self.r.read_text()))
            if draft: self.assertIn('可编辑草案',envelope['reply'])
        return report
    def test_strict_full_v4(self):
        self.run_export(); self.assertEqual(delivery_report(self.r,self.v)['status'],'READY_FOR_EVALUATOR')
    def test_strict_without_role_mapping(self):
        self.mat.unlink(); self.run_export(expected='ELIGIBILITY_BLOCKED')
    def test_strict_role_identity_mismatch(self):
        self.roles['task_id']='other'; self.f.write(self.mat,self.roles); self.run_export(expected='ELIGIBILITY_BLOCKED')
    def test_strict_output_state_mismatch(self):
        self.roles['outputs']['seed']='unknown'; self.f.write(self.mat,self.roles); self.run_export(expected='ELIGIBILITY_BLOCKED')
    def test_host_session_is_not_ours(self):
        self.f.write(self.root/'session.json',{'sessionId':'some-host-private-id','roles':{'assistant':'not a material role'}})
        self.run_export()
    def test_strict_wrong_reference_role(self):
        self.roles['reference_files']=['sota.json']; self.f.write(self.mat,self.roles); self.run_export(expected='REFERENCE_BLOCKED')
    def test_strict_no_reference(self):
        self.ref.unlink(); self.run_export(expected='REFERENCE_BLOCKED')
    def test_strict_reference_conflict(self):
        self.fixture.record['items']['r0']['state']='fail'; self.f.write(self.ref,self.fixture.record); self.run_export(expected='REFERENCE_CONFLICT')
    def test_strict_six_plus_three(self):
        self.f.e['points'][0]['disposition']='excluded'; self.f.save(); self.run_export(expected='INELIGIBLE')
    def test_draft_six_plus_three_is_explicit(self):
        self.f.e['points'][0]['disposition']='excluded'; self.f.save(); self.run_export(draft=True,expected='INELIGIBLE')
    def test_draft_gold_conflict_is_explicit(self):
        self.fixture.record['items']['r0']['state']='fail'; self.f.write(self.ref,self.fixture.record); self.run_export(draft=True,expected='REFERENCE_CONFLICT')
    def test_draft_unknown_capability_keeps_business_pass(self):
        self.f.unknown_cap(); self.f.save(); result=self.run_export(draft=True,expected='IMPLEMENTATION_BLOCKED'); self.assertEqual(result['delivery']['eligibility']['status'],'PASS')
    def test_strict_missing_handoff(self):
        self.h.unlink(); self.run_export(expected='INVALID_HANDOFF')
    def test_strict_stale_gold(self):
        gold=self.root/'gold.json'; gold.write_text(gold.read_text()+' '); self.run_export(expected='REFERENCE_BLOCKED')
    def test_strict_mixed_budget(self):
        for i in range(4): self.f.v['methods'][f'r{i}']['dependency']='mixed'
        self.f.save(); self.run_export(expected='IMPLEMENTATION_FAIL')
    def test_strict_does_not_overwrite_draft(self):
        self.run_export(draft=True)
        before=self.out.read_bytes()
        with redirect_stderr(StringIO()), self.assertRaisesRegex(ValueError,'different content'):
            main([str(self.r),str(self.out),'--reply','Rubric prepared','--review',str(self.v)])
        self.assertEqual(before,self.out.read_bytes())

if __name__=='__main__': unittest.main()
