import json
import os
import shutil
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
                         'steps': ['Read inputs', 'Deliver DWG'], 'status': 'Draft', 'notes': ['Not inspected'], 'domain': '建筑/土木'}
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
                self.assertEqual(value['draft']['domain'], draft['domain'])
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

    def test_all_domains_and_explicit_incomplete_export_from_installed_package(self):
        for script in SCRIPTS:
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                installed = root / script.parents[1].name
                shutil.copytree(script.parents[1], installed, ignore=shutil.ignore_patterns('__pycache__'))
                entry = installed / 'scripts/export_workbench.py'
                domains = json.loads((installed / 'references/workbench-catalog.json').read_text(encoding='utf-8'))['domains']
                source, output = root / 'input.json', root / 'result.json'
                base = {'prompt': 'Task', 'economicValue': 'Value', 'steps': 'Steps'}
                command = [sys.executable, str(entry), str(source), str(output)]
                for domain in domains:
                    source.write_text(json.dumps({**base, 'domain': domain}), encoding='utf-8')
                    subprocess.run(command, cwd=root, check=True, capture_output=True)
                    self.assertEqual(json.loads(output.read_text(encoding='utf-8'))['draft']['domain'], domain)
                    output.unlink()
                for domain in [None, '', '   ']:
                    value = base if domain is None else {**base, 'domain': domain}
                    source.write_text(json.dumps(value), encoding='utf-8')
                    result = subprocess.run(command, cwd=root, capture_output=True, env={**os.environ, 'PYTHONUTF8': '1'})
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('缺少领域', result.stderr.decode('utf-8'))
                    self.assertFalse(output.exists())
                    result = subprocess.run(command + ['--draft'], cwd=root, capture_output=True, check=True, env={**os.environ, 'PYTHONUTF8': '1'})
                    self.assertIn('未完成草稿', result.stderr.decode('utf-8'))
                    self.assertNotIn('domain', json.loads(output.read_text(encoding='utf-8'))['draft'])
                    output.unlink()
                for invalid in ['建筑设计', '平面设计', '3D美术游戏', '建筑/土木（更新）', 42, None]:
                    source.write_text(json.dumps({**base, 'domain': invalid}), encoding='utf-8')
                    for flags in [[], ['--draft']]:
                        result = subprocess.run(command + flags, cwd=root, capture_output=True, env={**os.environ, 'PYTHONUTF8': '1'})
                        self.assertNotEqual(result.returncode, 0)
                        self.assertFalse(output.exists())
                        if isinstance(invalid, str):
                            for domain in domains:
                                self.assertIn(domain, result.stderr.decode('utf-8'))

    def test_catalog_copies_match(self):
        catalogs = [script.parents[1] / 'references/workbench-catalog.json' for script in SCRIPTS]
        self.assertEqual(catalogs[0].read_bytes(), catalogs[1].read_bytes())


if __name__ == '__main__':
    unittest.main()
