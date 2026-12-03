"""Check declared gold satisfaction at 7+3 and final rubric stages, not evaluator scores."""
import argparse
import hashlib
import json
from pathlib import Path

from check_eligibility import check_eligibility, local_file
from check_rubric import require, text, validate_contract
from judge_weight_check import read_json
from materials import load_materials


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_reference(eligibility, reference, rubric=None, gate=None):
    eligibility, reference = Path(eligibility).resolve(), Path(reference).resolve()
    root = eligibility.parent
    gate = gate if gate is not None else check_eligibility(eligibility)
    if gate['status'] != 'PASS':
        return {'status': 'INELIGIBLE' if gate['status']=='FAIL' else 'ELIGIBILITY_BLOCKED', 'eligibility': gate}
    require(reference.parent == root, 'reference record must share session directory')
    data = read_json(reference)
    require(isinstance(data, dict) and set(data)=={'task_id','eligibility_sha256','rubric_sha256','points','items'}, 'invalid reference record fields')
    require(data['task_id']==gate['task_id'] and data['eligibility_sha256']==sha(eligibility), 'stale reference task/eligibility')
    required = {pid for k, ids in gate['point_ids'].items() if k!='unresolved' for pid in ids}
    # Prefer assistant-owned material mapping over legacy UUID intake.
    allowed = None
    manifest = root / 'session.json'
    materials = load_materials(root)
    if materials is not None:
        allowed = {local_file(root, f) for f in materials['reference_files']}
    elif manifest.is_file():
        legacy = read_json(manifest)
        ref = legacy.get('roles', {}).get('reference') if isinstance(legacy, dict) and 'uuid' in legacy else None
        if ref is None:
            ref = {}
        else:
            allowed = set()
        for entry in ref.get('items', []):
            if entry.get('path'):
                allowed.add((root / entry['path']).resolve())
            archive = entry.get('archive', {})
            if archive.get('directory'):
                for member in archive.get('files', []):
                    allowed.add((root / archive['directory'] / member['path']).resolve())
    hashes = {}

    def validate_rows(rows, ids, stage):
        require(isinstance(rows, dict) and set(rows)==ids, f'{stage}: reference checks must cover all IDs exactly')
        failures, unknown = [], []
        for rid, row in rows.items():
            require(isinstance(row, dict) and set(row)=={'state','evidence','reason'}, f'{rid}: invalid reference check')
            require(row['state'] in ('pass','fail','unknown') and text(row['reason']), f'{rid}: invalid reference decision')
            ev = row['evidence']
            require(isinstance(ev, list) and (row['state']=='unknown' or bool(ev)), f'{rid}: missing reference evidence')
            for e in ev:
                require(isinstance(e, dict) and set(e)=={'file','sha256','locator','observation'}, f'{rid}: invalid reference evidence')
                require(text(e['locator']) and text(e['observation']), f'{rid}: missing reference locator/observation')
                path = local_file(root,e['file'])
                require(allowed is None or path in allowed, f'{rid}: evidence is not a Reference attachment in session')
                if path not in hashes:
                    hashes[path]=sha(path)
                require(e['sha256']==hashes[path], f'{rid}: stale reference evidence: {e["file"]}')
            if row['state']=='fail': failures.append(rid)
            if row['state']=='unknown': unknown.append(rid)
        return {'failed':sorted(failures),'unknown':sorted(unknown),'passed':len(ids)-len(failures)-len(unknown),'total':len(ids)}

    points = validate_rows(data['points'],required,'candidate')
    qualified = {k:sum(data['points'][pid]['state']=='pass' for pid in gate['point_ids'][k]) for k in ('sota_only','both_failed')}
    report = {'status':'REFERENCE_PASS','eligibility':gate,'reference_qualified_counts':qualified,'candidate_reference':points,
              'scope':'Declared gold maximum-score satisfaction, evidence paths and hashes; not independent semantic proof or actual evaluator scoring.'}
    checks=[points]
    if rubric is not None:
        rubric=Path(rubric).resolve()
        require(rubric.parent==root,'rubric must share session directory')
        require(data['rubric_sha256']==sha(rubric),'stale reference rubric hash')
        final=validate_rows(data['items'],validate_contract(read_json(rubric)),'final rubric')
        report['rubric_reference']=final
        checks.append(final)
    if any(c['failed'] for c in checks):
        report['status']='REFERENCE_CONFLICT'
    elif any(c['unknown'] for c in checks):
        report['status']='REFERENCE_BLOCKED'
    return report


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('eligibility',type=Path)
    p.add_argument('reference',type=Path)
    p.add_argument('--rubric',type=Path)
    a=p.parse_args(argv)
    try:
        report=check_reference(a.eligibility,a.reference,a.rubric)
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
        report={'status':'REFERENCE_BLOCKED','error':str(exc)}
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report['status']=='REFERENCE_PASS' else 1 if report['status']=='INELIGIBLE' else 2


if __name__=='__main__':
    raise SystemExit(main())
