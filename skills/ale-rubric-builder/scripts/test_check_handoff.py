"""Offline handoff checks with actual synthetic field observations, not LLM/expert tests."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('check_handoff.py')

class HandoffTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.paths = [self.root / n for n in ('eligibility.json','rubric.draft.json','review.json','handoff.json')]
        fields = [f'field{i}' for i in range(12)]
        query = '\n'.join(f'{f} must equal 1' for f in fields)
        (self.root/'prompt.txt').write_text(query,encoding='utf-8')
        samples = {'gold':dict.fromkeys(fields,1), 'sota':{f:int(i<7 or i==10) for i,f in enumerate(fields)}, 'seed':{f:int(i>=10) for i,f in enumerate(fields)}}
        for role, data in samples.items(): self.write(self.root/f'{role}.json',data)
        (self.root/'tool.txt').write_text('Synthetic fixture: deterministic JSON field reader, not production capability',encoding='utf-8')
        self.e = dict(task_id='synthetic', outputs=dict(sota='provided',seed='provided'), review_complete=True,review_note='Synthetic confirmed fixture',points=[])
        self.r=[]; self.v=dict(basis={},methods={}); self.h=dict(schema_version=1,task_id='synthetic',items={})
        for i,f in enumerate(fields):
            rid,pid=f'r{i}',f'p{i}'
            basis=[dict(source='query',file='prompt.txt',locator=f'line {i+1}',quote=f'{f} must equal 1',justification='Explicit field requirement')]
            evidence=[]; obs={}
            for role in samples:
                actual=json.loads((self.root/f'{role}.json').read_text())[f]
                evidence.append(dict(role=role,status='observed',file=f'{role}.json',locator=f,observation=f'{f}={actual}'))
                if role!='gold': obs[role]=dict(state='pass' if actual==1 else 'fail',kind='artifact',file=f'{role}.json',locator=f,observation=f'{f}={actual}')
            self.e['points'].append(dict(id=pid,criterion=f'{f} equals 1',independence_key=f, basis=basis,**obs,expert_confirmation=dict(status='confirmed',note='Synthetic expert fixture'),disposition='accepted',reason='Explicit independent field'))
            self.r.append(dict(id=rid,source='expert',label='deterministic',description=f'{f} must equal 1',hard_gate=False,priority='critical'))
            self.v['basis'][rid]=basis; self.v['methods'][rid]=dict(dependency='code',confirmed=True,evidence='Synthetic tool fixture')
            self.h['items'][rid]=dict(point_ids=[pid],object=f,condition='value equals 1',boundary='exact integer 1',evidence=evidence,representations=['JSON numeric value'],candidate_method='Read JSON field and compare',capability=dict(status='verified',source='Synthetic fixture v1',file='tool.txt',locator='line 1'),tolerance=dict(status='explicit',basis='Query exact value'),blockers=[])
    @staticmethod
    def write(path,data): path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    @staticmethod
    def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
    def save(self):
        e,r,v,h=self.paths
        self.write(e,self.e); self.write(r,self.r); self.v['rubric_sha256']=self.sha(r); self.write(v,self.v)
        self.h['input_sha256']={k:self.sha(p) for k,p in zip(('eligibility','rubric','review'),(e,r,v))}; self.write(h,self.h)
    def run_check(self,status,code=2,save=True):
        if save: self.save()
        p=subprocess.run([sys.executable,'-B',str(SCRIPT),'--diagnostic-v3',*map(str,self.paths)],capture_output=True,text=True,encoding='utf-8')
        report=json.loads(p.stdout); self.assertEqual((p.returncode,report['status']),(code,status),report); return report
    def test_ready_actual_synthetic_observations(self):
        r=self.run_check('READY_FOR_EVALUATOR',0); self.assertEqual(r['eligibility']['counts'],dict(sota_only=7,both_failed=3,both_passed=1,seed_only=1,unresolved=0)); self.assertEqual(len(r['mapped_point_ids']),12)
    def test_ineligible_even_without_handoff(self):
        self.e['points'][0]['disposition']='excluded'; self.write(self.paths[0],self.e); self.run_check('INELIGIBLE',1,False)
    def test_pending_business(self):
        self.e['points'][0]['disposition']='pending'; self.run_check('ELIGIBILITY_BLOCKED')
    def unknown_cap(self):
        self.h['items']['r0']['capability'].update(status='documented_unverified',source='Documentation only',file='',locator='')
        self.v['methods']['r0'].update(dependency='unknown',confirmed=False)
    def test_unknown_capability_keeps_business_pass(self):
        self.unknown_cap(); r=self.run_check('IMPLEMENTATION_BLOCKED'); self.assertEqual(r['eligibility']['status'],'PASS')
    def test_doc_does_not_attest_code(self):
        self.unknown_cap(); self.v['methods']['r0'].update(dependency='code',confirmed=True); self.run_check('INVALID_HANDOFF')
    def test_missing_capability_evidence(self):
        self.h['items']['r0']['capability']['file']='missing.txt'; self.run_check('INVALID_HANDOFF')
    def test_unknown_gold(self):
        self.h['items']['r0']['evidence'][0].update(status='unknown',file='',locator='',observation='No preview'); self.run_check('IMPLEMENTATION_BLOCKED')
    def test_fake_non_delivery(self):
        self.h['items']['r0']['evidence'][2]['status']='not_produced'; self.run_check('INVALID_HANDOFF')
    def test_evidence_path_escape(self):
        self.h['items']['r0']['evidence'][0]['file']='../escape'; self.run_check('INVALID_HANDOFF')
    def test_tolerance_pending(self):
        self.h['items']['r0']['tolerance']['status']='requires_calibration'; self.run_check('IMPLEMENTATION_BLOCKED')
    def test_unmapped_difference(self):
        self.h['items']['r0']['point_ids']=[]; self.run_check('INVALID_HANDOFF')
    def test_unmapped_reverse_advantage(self):
        self.h['items']['r11']['point_ids']=[]; self.run_check('INVALID_HANDOFF')
    def test_missing_rubric_mapping(self):
        del self.h['items']['r0']; self.run_check('INVALID_HANDOFF')
    def test_unknown_point(self):
        self.h['items']['r0']['point_ids']=['fake']; self.run_check('INVALID_HANDOFF')
    def test_stale_review(self):
        self.save(); self.paths[2].write_text(self.paths[2].read_text()+' '); self.run_check('INVALID_HANDOFF',save=False)
    def test_stale_eligibility(self):
        self.save(); self.paths[0].write_text(self.paths[0].read_text()+' '); self.run_check('INVALID_HANDOFF',save=False)
    def test_mixed_full_weight(self):
        for i in range(4): self.v['methods'][f'r{i}']['dependency']='mixed'
        r=self.run_check('IMPLEMENTATION_FAIL',1); self.assertEqual(r['eligibility']['status'],'PASS')
    def test_legal_representation_gap(self):
        self.h['items']['r0']['blockers']=['Legal alternative representation not supported']; self.run_check('IMPLEMENTATION_BLOCKED')

if __name__=='__main__': unittest.main()
