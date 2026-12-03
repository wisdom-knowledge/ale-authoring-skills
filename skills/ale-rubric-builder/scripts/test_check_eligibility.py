"""Synthetic offline gate and combined-preflight regression tests."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('check_eligibility.py')

class EligibilityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name); self.path = self.root/'eligibility.json'
        for name in ('prompt.txt','sota.txt','seed.txt','intake.txt'):
            (self.root/name).write_text('synthetic requirement and evidence', encoding='utf-8')

    def point(self,i,a,b):
        def obs(role,state):
            return dict(state=state,kind='unknown' if state=='unknown' else 'artifact',file=role+'.txt',locator='line 1',observation='synthetic test')
        return dict(id=f'p{i}',criterion=f'criterion {i}',independence_key=f'key {i}',basis=[dict(source='query',file='prompt.txt',locator='line 1',quote='synthetic requirement',justification='fixture')],sota=obs('sota',a),seed=obs('seed',b),expert_confirmation=dict(status='confirmed',note='synthetic expert fixture'),disposition='accepted',reason='fixture')

    def fixture(self,a=7,b=3,c=0,d=0):
        pairs=[('pass','fail')]*a+[('fail','fail')]*b+[('pass','pass')]*c+[('fail','pass')]*d
        return dict(task_id='synthetic',outputs=dict(sota='provided',seed='provided'),review_complete=True,review_note='synthetic review',points=[self.point(i,*pair) for i,pair in enumerate(pairs)])

    def gate(self,d,status,code,*args):
        self.path.write_text(json.dumps(d),encoding='utf-8')
        p=subprocess.run([sys.executable,'-B',str(SCRIPT),str(self.path),*map(str,args)],capture_output=True,text=True,encoding='utf-8')
        r=json.loads(p.stdout); self.assertEqual((p.returncode,r['status']),(code,status),r); return r

    def test_exact_threshold(self):
        r=self.gate(self.fixture(),'PASS',0); self.assertEqual((r['counts']['sota_only'],r['counts']['both_failed']),(7,3))
    def test_above_threshold(self): self.gate(self.fixture(8,4),'PASS',0)
    def test_six_plus_three(self): self.gate(self.fixture(6,3),'FAIL',1)
    def test_seven_plus_two(self): self.gate(self.fixture(7,2),'FAIL',1)
    def test_reverse_not_counted(self): self.gate(self.fixture(6,3,0,20),'FAIL',1)
    def test_both_pass_not_counted(self): self.gate(self.fixture(7,2,20,0),'FAIL',1)
    def test_empty(self): self.gate(self.fixture(0,0),'FAIL',1)
    def test_incomplete(self):
        d=self.fixture(6,3); d['review_complete']=False; self.gate(d,'BLOCKED',2)
    def test_pending(self):
        d=self.fixture(); d['points'][0]['disposition']='pending'; d['points'][0]['expert_confirmation']['status']='pending'; self.gate(d,'BLOCKED',2)
    def test_unknown(self):
        d=self.fixture(); d['points'][0]['seed'].update(state='unknown',kind='unknown'); self.gate(d,'BLOCKED',2)
    def test_rejected(self):
        d=self.fixture(); d['points'][0]['disposition']='excluded'; d['points'][0]['expert_confirmation']['status']='rejected'; self.gate(d,'FAIL',1)
    def test_unconfirmed_accepted(self):
        d=self.fixture(); d['points'][0]['expert_confirmation']['status']='pending'; self.gate(d,'BLOCKED',2)
    def test_duplicate_key(self):
        d=self.fixture(); d['points'][1]['independence_key']=d['points'][0]['independence_key']; self.gate(d,'BLOCKED',2)
    def test_duplicate_text(self):
        d=self.fixture(); d['points'][1]['criterion']=d['points'][0]['criterion']; self.gate(d,'BLOCKED',2)
    def test_merged(self):
        d=self.fixture(); d['points'][1]['disposition']='merged'; d['points'][1]['independence_key']=d['points'][0]['independence_key']; self.gate(d,'FAIL',1)
    def test_fake_quote(self):
        d=self.fixture(); d['points'][0]['basis'][0]['quote']='not present'; self.gate(d,'BLOCKED',2)
    def test_missing_file(self):
        d=self.fixture(); d['points'][0]['seed']['file']='missing.txt'; self.gate(d,'BLOCKED',2)
    def test_outside_path(self):
        d=self.fixture(); d['points'][0]['seed']['file']='../outside.txt'; self.gate(d,'BLOCKED',2)
    def test_empty_output_not_pass(self):
        d=self.fixture(); d['outputs']['sota']='not_produced'; d['points'][0]['sota'].update(kind='empty_output',file='intake.txt'); self.gate(d,'BLOCKED',2)
    def test_both_empty(self):
        d=self.fixture(0,3); d['outputs']=dict(sota='not_produced',seed='not_produced')
        for p in d['points']:
            for role in ('sota','seed'): p[role].update(kind='empty_output',file='intake.txt')
        self.gate(d,'FAIL',1)
    def test_manifest_unreadable_not_empty(self):
        d=self.fixture(); d['outputs']['seed']='not_produced'
        (self.root/'session.json').write_text(json.dumps(dict(uuid='synthetic',roles={'sota_output':dict(delivery_state='provided_unread'),'seed_output':dict(delivery_state='unreadable')})))
        self.gate(d,'BLOCKED',2)
    def test_unreadable_without_candidates(self):
        d=self.fixture(0,0); d['outputs']['seed']='unknown'; self.gate(d,'BLOCKED',2)
    def test_manifest_wrong_uuid(self):
        (self.root/'session.json').write_text(json.dumps(dict(uuid='other',roles={}))); self.gate(self.fixture(),'BLOCKED',2)
    def draft(self,dependency='code'):
        rubric=self.root/'rubric.json'; review=self.root/'review.json'
        rubric.write_text(json.dumps([dict(id='r1',source='expert',label='deterministic',description='synthetic criterion',hard_gate=False,priority='critical')]))
        review.write_text(json.dumps(dict(rubric_sha256=hashlib.sha256(rubric.read_bytes()).hexdigest(),basis={'r1':self.point(1,'pass','fail')['basis']},methods={'r1':dict(dependency=dependency,confirmed=True,evidence='synthetic method')})))
        return ('--rubric',rubric,'--review',review)
    def test_combined_pass(self): self.gate(self.fixture(),'PASS_PREFLIGHT',0,*self.draft())
    def test_combined_gate_blocks(self):
        r=self.gate(self.fixture(6,3),'FAIL',1,*self.draft()); self.assertNotIn('rubric_preflight',r)
    def test_combined_budget_fail(self): self.gate(self.fixture(),'FAIL',1,*self.draft('judge'))
    def test_combined_requires_review(self): self.gate(self.fixture(),'BLOCKED',2,'--rubric',self.root/'rubric.json')
    def test_confirmed_sufficient_with_pending(self):
        d=self.fixture(8,3); d['points'][0]['disposition']='pending'; d['review_complete']=False; self.gate(d,'PASS',0)

if __name__=='__main__': unittest.main()
