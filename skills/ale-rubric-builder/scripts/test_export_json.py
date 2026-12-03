import unittest
import json
import tempfile
from pathlib import Path
from contextlib import redirect_stderr
from io import StringIO
from export_json import export, main


class ExportTest(unittest.TestCase):
    def test_draft_reply_limit_preserves_text_and_retry(self):
        notice = '可编辑草案（ELIGIBILITY_BLOCKED；未通过生产验收）。\n'
        rows = [{'id': 'r1', 'source': 'expert', 'label': 'deterministic',
                 'description': 'Required sheet exists.', 'hard_gate': False, 'priority': 'critical'}]
        for size in (30000 - len(notice), 30001 - len(notice), 30000):
            with self.subTest(size=size), tempfile.TemporaryDirectory() as directory:
                source = Path(directory) / 'rubric.json'
                output = Path(directory) / 'result.json'
                source.write_text(json.dumps(rows), encoding='utf-8')
                reply = 'a' * size
                args = [str(source), str(output), '--reply', reply, '--draft']
                with redirect_stderr(StringIO()) as stderr:
                    main(args)
                    before = output.read_bytes()
                    main(args)
                self.assertEqual(output.read_bytes(), before)
                result = json.loads(before)
                self.assertEqual(result['rubrics'], rows)
                self.assertLessEqual(len(result['reply']), 30000)
                diagnostics = json.loads(stderr.getvalue().splitlines()[0])
                if size + len(notice) <= 30000:
                    self.assertEqual(result['reply'], notice + reply)
                    self.assertEqual(diagnostics['draft_notice_location'], 'reply')
                else:
                    self.assertEqual(result['reply'], reply)
                    self.assertEqual(diagnostics['draft_notice_location'], 'stderr')
                    self.assertIn('未通过生产验收', diagnostics['draft_notice'])
                with redirect_stderr(StringIO()), self.assertRaises(ValueError):
                    main([str(source), str(output), '--reply', 'a' * 30001, '--draft'])
                self.assertEqual(output.read_bytes(), before)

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
