"""Check independent business eligibility and evaluator handoff declarations.
Exit 0 ready for implementation (not production), 1 ineligible or known budget fail,
2 blocked/invalid. No remote access, scoring or evaluator implementation.
"""
import argparse
import hashlib
import json
from pathlib import Path

from check_eligibility import check_eligibility, local_file
from check_rubric import check_files, require, text
from judge_weight_check import read_json


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strings(value):
    return isinstance(value, list) and all(text(x) for x in value)


def check(eligibility, rubric, review, handoff):
    eligibility, rubric, review, handoff = [Path(p).resolve() for p in (eligibility, rubric, review, handoff)]
    root = eligibility.parent
    gate = check_eligibility(eligibility)
    report = {'eligibility': gate, 'status': 'ELIGIBILITY_BLOCKED', 'implementation': 'NOT_STARTED',
              'scope': 'Declaration/coverage-map checks only; not semantic validation, tool execution, or production acceptance.'}
    if gate['status'] != 'PASS':
        report['status'] = 'INELIGIBLE' if gate['status'] == 'FAIL' else 'ELIGIBILITY_BLOCKED'
        return report
    require(all(p.parent == root for p in (rubric, review, handoff)), 'all records must share session directory')
    draft = check_files(rubric, review)
    report['rubric_preflight'] = draft
    review_data = read_json(review)
    outputs = read_json(eligibility)['outputs']
    ids = {r['id'] for r in read_json(rubric)}
    required_points = {pid for bucket, points in gate['point_ids'].items() if bucket != 'unresolved' for pid in points}
    data = read_json(handoff)
    require(isinstance(data, dict) and set(data) == {'schema_version','task_id','input_sha256','items'}, 'invalid handoff fields')
    require(type(data['schema_version']) is int and data['schema_version'] == 1, 'unsupported handoff version')
    require(data['task_id'] == gate['task_id'], 'handoff task mismatch')
    require(data['input_sha256'] == {'eligibility':sha(eligibility),'rubric':sha(rubric),'review':sha(review)}, 'stale handoff hashes')
    items = data['items']
    require(isinstance(items, dict) and set(items) == ids, 'handoff must cover all rubric IDs exactly')
    fields = {'point_ids','object','condition','boundary','evidence','representations','candidate_method','capability','tolerance','blockers'}
    mapped, blockers = set(), []
    for rid, item in items.items():
        require(isinstance(item, dict) and set(item) == fields, f'{rid}: invalid handoff item')
        for k in ('object','condition','boundary','candidate_method'):
            require(text(item[k]), f'{rid}: missing {k}')
        point_ids = item['point_ids']
        require(strings(point_ids) and len(point_ids) == len(set(point_ids)), f'{rid}: invalid point_ids')
        require(set(point_ids) <= required_points, f'{rid}: mapping to unknown/unaccepted point')
        mapped.update(point_ids)
        require(strings(item['representations']) and item['representations'], f'{rid}: record legal representations or reason not applicable')
        require(strings(item['blockers']), f'{rid}: invalid blockers')
        blockers.extend(f'{rid}: {b}' for b in item['blockers'])
        ev = item['evidence']
        require(isinstance(ev, list) and ev, f'{rid}: missing evidence records')
        roles = set()
        for e in ev:
            require(isinstance(e, dict) and set(e) == {'role','status','file','locator','observation'}, f'{rid}: invalid evidence record')
            require(e['role'] in ('gold','sota','seed','query','input'), f'{rid}: invalid evidence role')
            require(e['status'] in ('observed','unknown','not_produced'), f'{rid}: invalid evidence status')
            require(text(e['observation']), f'{rid}: missing observation')
            roles.add(e['role'])
            if e['status'] != 'unknown':
                require(text(e['locator']), f'{rid}: missing evidence locator')
                local_file(root, e['file'])
                if e['status'] == 'not_produced':
                    require(e['role'] in ('sota','seed') and outputs[e['role']] == 'not_produced', f'{rid}: non-delivery conflicts with intake')
            else:
                require(isinstance(e['file'], str) and isinstance(e['locator'], str), f'{rid}: unknown evidence fields must be strings')
                blockers.append(f'{rid}: {e["role"]} evidence unknown: {e["observation"]}')
        require({'gold','sota','seed'} <= roles, f'{rid}: record gold/sota/seed evidence or explicit unknown')
        cap = item['capability']
        require(isinstance(cap, dict) and set(cap) == {'status','source','file','locator'}, f'{rid}: invalid capability')
        require(cap['status'] in ('verified','documented_unverified','unknown'), f'{rid}: invalid capability status')
        require(text(cap['source']) and isinstance(cap['file'], str) and isinstance(cap['locator'], str), f'{rid}: invalid capability evidence')
        method = review_data['methods'][rid]
        if cap['status'] == 'verified':
            require(text(cap['locator']), f'{rid}: verified capability needs versioned source locator')
            local_file(root, cap['file'])
        else:
            require(method['dependency'] == 'unknown' and method['confirmed'] is False, f'{rid}: unverified capability cannot confirm dependency')
            blockers.append(f'{rid}: production capability {cap["status"]}: {cap["source"]}')
        tol = item['tolerance']
        require(isinstance(tol, dict) and set(tol) == {'status','basis'} and text(tol['basis']), f'{rid}: invalid tolerance')
        require(tol['status'] in ('explicit','expert_confirmed','not_applicable','requires_calibration'), f'{rid}: invalid tolerance status')
        if tol['status'] == 'requires_calibration':
            blockers.append(f'{rid}: tolerance requires calibration')
    missing = sorted(required_points - mapped)
    require(not missing, f'unmapped accepted points: {missing}')
    report.update(mapped_point_ids=sorted(mapped), implementation_blockers=blockers)
    if draft['status'] == 'FAIL':
        report.update(status='IMPLEMENTATION_FAIL', implementation='FAIL')
    elif draft['status'] != 'PASS_DRAFT' or blockers:
        report.update(status='IMPLEMENTATION_BLOCKED', implementation='BLOCKED')
    else:
        report.update(status='READY_FOR_EVALUATOR', implementation='READY_FOR_IMPLEMENTATION')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('eligibility','rubric','review','handoff'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--reference', type=Path, help='Default: reference.json in the session directory')
    parser.add_argument('--diagnostic-v3', action='store_true', help='Legacy diagnostic only; not a V4 delivery gate')
    args = parser.parse_args(argv)
    try:
        report = check(args.eligibility,args.rubric,args.review,args.handoff)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ImportError) as exc:
        # Preserve independent business outcome even when downstream records are invalid.
        report = {'status':'INVALID_HANDOFF', 'implementation':'BLOCKED', 'error':str(exc)}
        try:
            report['eligibility'] = check_eligibility(args.eligibility)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            report['status'] = 'ELIGIBILITY_BLOCKED'
    if args.diagnostic_v3:
        report['diagnostic_only'] = True
    elif report.get('eligibility', {}).get('status') == 'PASS' and report['status'] != 'INVALID_HANDOFF':
        from check_reference import check_reference
        try:
            reference = args.reference or args.eligibility.resolve().parent / 'reference.json'
            gold = check_reference(args.eligibility, reference, args.rubric, report['eligibility'])
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            gold = {'status':'REFERENCE_BLOCKED', 'error':str(exc)}
        report['reference_check'] = gold
        if gold['status'] != 'REFERENCE_PASS':
            report['handoff_status'] = report['status']
            report['status'] = gold['status']
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report['status']=='READY_FOR_EVALUATOR' else 1 if report['status'] in ('INELIGIBLE','IMPLEMENTATION_FAIL') else 2


if __name__ == '__main__':
    raise SystemExit(main())
