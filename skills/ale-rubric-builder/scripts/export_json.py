"""Validate a Rubric result for the web host; signing belongs to the host."""
import argparse
import json
import sys
from pathlib import Path
from check_rubric import validate_contract, check_files
from check_eligibility import check_eligibility
from check_reference import check_reference
from check_handoff import check as check_handoff
from materials import load_materials, NAME


def export(rows, reply):
    validate_contract(rows)
    if len(rows) > 100 or not reply.strip() or len(reply) > 30000:
        raise ValueError('Invalid result size or reply')
    for row in rows:
        if len(row['id']) > 40 or len(row['description']) > 2000:
            raise ValueError('Rubric exceeds web contract limits')
    return {'schema': 'ale-rubric-result/v1', 'reply': reply, 'rubrics': rows}


def delivery_report(rubric, review):
    """Use the V4 gates, with business, reference and implementation kept distinct."""
    rubric = rubric.resolve()
    root = rubric.parent
    eligibility, reference, handoff = (root / n for n in ('eligibility.json', 'reference.json', 'handoff.json'))
    report = {'status': 'ELIGIBILITY_BLOCKED'}
    errors = (OSError, ImportError, UnicodeError, ValueError, TypeError, KeyError, AttributeError)
    try:
        load_materials(root, required=True)
        gate = check_eligibility(eligibility)
        report['eligibility'] = gate
        if gate['status'] != 'PASS':
            report['status'] = 'INELIGIBLE' if gate['status'] == 'FAIL' else 'ELIGIBILITY_BLOCKED'
            return report
    except errors as error:
        report['error'] = str(error)
        return report
    try:
        gold = check_reference(eligibility, reference, rubric, gate)
        report['reference_check'] = gold
        if gold['status'] != 'REFERENCE_PASS':
            report['status'] = gold['status']
            return report
    except errors as error:
        report.update(status='REFERENCE_BLOCKED', error=str(error))
        return report
    try:
        if review is None:
            raise ValueError('strict export requires --review')
        impl = check_handoff(eligibility, rubric, review, handoff)
        report.update(implementation_check=impl, status=impl['status'])
    except errors as error:
        report.update(status='INVALID_HANDOFF', error=str(error))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rubric', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--reply', required=True)
    parser.add_argument('--review', type=Path)
    parser.add_argument('--draft', action='store_true', help='Export a structurally valid editable draft even when quality preflight is incomplete')
    args = parser.parse_args(argv)
    rows = json.loads(args.rubric.read_text(encoding='utf-8-sig'))
    value = export(rows, args.reply)
    try:
        report = check_files(args.rubric, args.review)
    except (OSError, ImportError, UnicodeError, ValueError, TypeError, KeyError) as error:
        if not args.draft:
            raise
        report = {'status': 'BLOCKED', 'error': str(error)}
    delivery = delivery_report(args.rubric, args.review)
    diagnostics = {'mode': 'draft' if args.draft else 'checked', 'preflight': report, 'delivery': delivery}
    if args.draft:
        notice = f"可编辑草案（{delivery['status']}；未通过生产验收）。\n"
        # Preserve the original reply when the notice would exceed the host limit.
        if len(notice + args.reply) <= 30000:
            value = export(rows, notice + args.reply)
            diagnostics['draft_notice_location'] = 'reply'
        else:
            diagnostics['draft_notice_location'] = 'stderr'
            diagnostics['draft_notice'] = notice.strip()
    # Diagnostics remain separate from the portable six-field result.
    print(json.dumps(diagnostics, ensure_ascii=False), file=sys.stderr)
    if not args.draft and (report['status'] != 'PASS_DRAFT' or delivery['status'] != 'READY_FOR_EVALUATOR'):
        raise ValueError('V4 strict export blocked: ' + delivery['status'] + '; preserve the draft and report the blocker')
    if args.output.resolve() == args.rubric.resolve() or (args.review and args.output.resolve() == args.review.resolve()):
        raise ValueError('Output must not overwrite input or review')
    root = args.rubric.resolve().parent
    if args.output.resolve() in {root / n for n in (NAME, 'eligibility.json', 'reference.json', 'handoff.json', 'review.json', 'session.json')}:
        raise ValueError('Output must not overwrite internal records')
    if args.output.exists():
        existing = json.loads(args.output.read_text(encoding='utf-8-sig'))
        if existing == value:
            return
        raise ValueError('Output already exists with different content; choose a new output filename')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as target:
        json.dump(value, target, ensure_ascii=False, indent=2, allow_nan=False)
        target.write('\n')


if __name__ == '__main__':
    main()
