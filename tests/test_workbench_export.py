import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = [ROOT / 'skills' / name / 'scripts/export_workbench.py' for name in ['ale-task-interviewer', 'ale-reference-interviewer']]


class WorkbenchExportTest(unittest.TestCase):
    def test_independent_scripts_match(self):
        self.assertEqual(SCRIPTS[0].read_bytes(), SCRIPTS[1].read_bytes())

    def test_legacy_draft_exports_and_repeats_without_losing_notes(self):
        for script in SCRIPTS:
            with tempfile.TemporaryDirectory() as folder:
                source, output = Path(folder) / 'input.json', Path(folder) / 'exports/result.json'
                draft = {'prompt': 'Create a CAD plan', 'economic_value': 'Confirmed value',
                         'steps': ['Read inputs', 'Deliver DWG'], 'status': 'Draft', 'notes': ['Not inspected']}
                source.write_text(json.dumps(draft), encoding='utf-8')
                command = [sys.executable, str(script), str(source), str(output), '--version', '2']
                for _ in range(2):
                    subprocess.run(command, check=True, capture_output=True)
                value = json.loads(output.read_text(encoding='utf-8'))
                self.assertEqual(value['schema'], 'ale-authoring-result/v1')
                self.assertEqual(value['version'], 2)
                self.assertEqual(value['draft']['steps'], 'Read inputs\nDeliver DWG')
                self.assertEqual(value['draft']['economicValue'], draft['economic_value'])
                self.assertEqual(value['draft']['notes'], draft['notes'])
                self.assertNotIn('software', value['draft'])
                draft['prompt'] = 'Changed'
                source.write_text(json.dumps(draft), encoding='utf-8')
                self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)

    def test_rejects_invalid_shapes(self):
        cases = [
            {'prompt': '', 'economicValue': 'Value', 'steps': 'Step'},
            {'prompt': 'Task', 'economic_value': 'Value', 'economicValue': 'Other', 'steps': 'Step'},
            {'prompt': 'Task', 'economicValue': 'Value', 'steps': [42]},
            {'prompt': 'Task', 'economicValue': 'Value', 'steps': 'Step', 'signature': 'forged'},
            {'schema': 'ale-authoring-result/v2', 'version': 1, 'draft': {}},
        ]
        for script in SCRIPTS:
            with tempfile.TemporaryDirectory() as folder:
                source, output = Path(folder) / 'input.json', Path(folder) / 'result.json'
                for case in cases:
                    source.write_text(json.dumps(case), encoding='utf-8')
                    result = subprocess.run([sys.executable, str(script), str(source), str(output)], capture_output=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
