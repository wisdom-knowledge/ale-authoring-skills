"""Verify distributable catalogs against an explicit Workbench catalog file."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workbench_catalog', type=Path)
    args = parser.parse_args()
    expected = json.loads(args.workbench_catalog.read_text(encoding='utf-8-sig'))
    root = Path(__file__).resolve().parents[1]
    for name in ['ale-task-interviewer', 'ale-reference-interviewer']:
        path = root / 'skills' / name / 'references/workbench-catalog.json'
        actual = json.loads(path.read_text(encoding='utf-8'))
        if actual != expected:
            parser.error(f'{name}: catalog differs from Workbench')
    print('Both standalone catalogs match Workbench.')


if __name__ == '__main__':
    main()
