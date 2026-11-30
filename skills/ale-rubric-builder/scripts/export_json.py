"""Validate a Rubric result for the web host; signing belongs to the host."""
import argparse
import json
import sys
from pathlib import Path
from check_rubric import validate_contract, check_files


def export(rows, reply):
    validate_contract(rows)
    if len(rows) > 100 or not reply.strip() or len(reply) > 30000:
        raise ValueError('Invalid result size or reply')
    for row in rows:
        if len(row['id']) > 40 or len(row['description']) > 2000:
            raise ValueError('Rubric exceeds web contract limits')
    return {'schema': 'ale-rubric-result/v1', 'reply': reply, 'rubrics': rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rubric', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--reply', required=True)
    parser.add_argument('--review', type=Path)
    parser.add_argument('--draft', action='store_true', help='Export a structurally valid editable draft even when quality preflight is incomplete')
    args = parser.parse_args(argv)
    value = export(json.loads(args.rubric.read_text(encoding='utf-8-sig')), args.reply)
    try:
        report = check_files(args.rubric, args.review)
    except (OSError, ImportError, UnicodeError, ValueError, TypeError, KeyError) as error:
        if not args.draft:
            raise
        report = {'status': 'BLOCKED', 'error': str(error)}
    if not args.draft and report['status'] != 'PASS_DRAFT':
        raise ValueError('Rubric preflight is not PASS_DRAFT; preserve the draft and report the blocker, or use --draft for an editable Workbench draft')
    # Diagnostics remain separate from the portable six-field result.
    print(json.dumps({'mode': 'draft' if args.draft else 'checked', 'preflight': report}, ensure_ascii=False), file=sys.stderr)
    if args.output.resolve() == args.rubric.resolve() or (args.review and args.output.resolve() == args.review.resolve()):
        raise ValueError('Output must not overwrite input or review')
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
