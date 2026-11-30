import unittest
import json
import tempfile
from pathlib import Path
from contextlib import redirect_stderr
from io import StringIO
from export_json import export, main


class ExportTest(unittest.TestCase):
    def test_draft_exports_without_review_and_retries_idempotently(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'rubric.json'
            output = Path(directory) / 'exports' / 'rubric-v1.json'
            rows = [{'id': 'r1', 'source': 'expert', 'label': 'deterministic',
                     'description': 'Required sheet exists.', 'hard_gate': False, 'priority': 'critical'}]
            source.write_text(json.dumps(rows), encoding='utf-8')
            args = [str(source), str(output), '--reply', 'Draft', '--draft']
            with redirect_stderr(StringIO()) as report:
                main(args)
                main(args)
            self.assertEqual(json.loads(output.read_text())['rubrics'], rows)
            self.assertIn('BLOCKED', report.getvalue())
            with self.assertRaises(ValueError):
                main([str(source), str(output), '--reply', 'Checked'])
            with redirect_stderr(StringIO()), self.assertRaisesRegex(ValueError, 'different content'):
                main([str(source), str(output), '--reply', 'Changed', '--draft'])

    def test_draft_cannot_export_invalid_rows_or_overwrite_input(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'rubric.json'
            source.write_text('[{"id":"invalid"}]', encoding='utf-8')
            with self.assertRaises(ValueError):
                main([str(source), str(source), '--reply', 'Draft', '--draft'])
            self.assertEqual(source.read_text(), '[{"id":"invalid"}]')

    def test_preserves_six_fields_and_versions_host_output(self):
        rows = [{'id': 'r1', 'source': 'expert', 'label': 'deterministic',
                 'description': 'Output contains the requested sheet.', 'hard_gate': False, 'priority': 'critical'}]
        result = export(rows, 'Confirmed')
        self.assertEqual(result['schema'], 'ale-rubric-result/v1')
        self.assertEqual(result['rubrics'], rows)
        self.assertNotIn('signature', result)
        with self.assertRaises(ValueError):
            export([{**rows[0], 'signature': 'fake'}], 'Confirmed')


if __name__ == '__main__':
    unittest.main()
