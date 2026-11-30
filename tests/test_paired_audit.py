import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from audit import audit, audit_mutation
from evidence_replay import anonymize_journal, assess, evaluate, validate_projection


class PairedAuditTests(unittest.TestCase):
    def setUp(self):
        self.projection = json.loads((ROOT / 'data/claude_agents.json').read_bytes())
        self.record = next(row for row in self.projection if row['phase'] == 'Fetch')

    def test_every_eligible_record_has_one_pair_per_intervention(self):
        report, ledger = audit(self.projection)
        rows = [json.loads(line) for line in ledger.splitlines()]
        pairs = [(row['worker'], row['intervention']) for row in rows]
        self.assertEqual(len(pairs), len(set(pairs)))
        self.assertEqual(report['eligible_fetch_records'], 19)
        self.assertEqual(report['digest_substitutions_with_unchanged_rule_decisions'], 19)
        self.assertEqual(report['receipt_controls'], {
            'unchanged_accepted': 19, 'modified_rejected': 133,
            'signed_but_structurally_rejected': 19,
        })
        self.assertEqual(report['ledger_sha256'], hashlib.sha256(ledger).hexdigest())

    def test_event_order_is_checked_without_changing_other_fields(self):
        changed = audit_mutation(self.record, 'terminal_at_start')
        self.assertEqual(assess(changed, 'lineage'), (False, 'event_order'))
        self.assertEqual(assess(changed, 'content'), assess(self.record, 'content'))
        changed['terminals'][0]['event_index'] = self.record['terminals'][0]['event_index']
        self.assertEqual(changed, self.record)

    def test_failure_and_result_both_follow_start_in_paired_audit(self):
        self.assertEqual(self.record['terminals'][0]['event_index'], self.record['start_index'] + 1)
        failed, result = audit_mutation(self.record, 'result_after_failure')['terminals']
        self.assertLess(self.record['start_index'], failed['event_index'])
        self.assertLess(failed['event_index'], result['event_index'])

    def test_replaced_digest_always_changes(self):
        self.record['terminals'][0]['payload_digest'] = 'a' * 64
        changed = audit_mutation(self.record, 'plausible_forgery')
        self.assertNotEqual(changed, self.record)
        self.assertEqual(assess(changed, 'lineage'), assess(self.record, 'lineage'))

    def test_other_inputs_do_not_inherit_archived_workflow_facts(self):
        result = evaluate(self.projection[:-1], repeats=1)['original_status_counts']
        self.assertIsNone(result['independently_verified_claims'])
        self.assertIsNone(result['global_synthesis_recorded'])

    def test_projection_normalizes_untrusted_free_text_and_omits_orphans(self):
        events = [
            {'type': 'started', 'key': '1', 'agentId': 'private-one', 'phase': 'private-phase'},
            {'type': 'started', 'key': '2', 'agentId': 'private-two', 'phase': 'Fetch'},
            {'type': 'result', 'key': '2', 'agentId': 'private-two',
             'result': {'sourceQuality': 'https://private.example', 'claims': ['private claim']}},
            {'type': 'result', 'key': 'orphan', 'agentId': 'private-two', 'result': {}},
        ]
        data = anonymize_journal(events)
        validate_projection(data)
        self.assertEqual(data[0]['phase'], 'Other')
        self.assertEqual(len(data[1]['terminals']), 1)
        self.assertEqual(data[1]['terminals'][0]['source_quality'], 'other')
        self.assertNotIn('private', json.dumps(data))

    def test_invalid_projection_fails_the_cli_without_evidence_outputs(self):
        self.record['terminals'][0]['item_count'] = True
        with TemporaryDirectory() as tmp:
            temp = Path(tmp)
            source = temp / 'invalid.json'
            source.write_text(json.dumps(self.projection), encoding='utf-8')
            output = temp / 'replay'
            completed = subprocess.run(
                [sys.executable, str(ROOT / 'src/run.py'), '--normalized', str(source),
                 '--out', str(output), '--audit'], capture_output=True, text=True,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertIn('invalid terminal metadata', completed.stderr)
            self.assertFalse(output.exists())

    def test_private_source_cannot_use_implicit_bundled_output_path(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'private.zip'
            with ZipFile(source, 'w') as archive:
                archive.writestr('workflow_journal.jsonl', '')
            completed = subprocess.run(
                [sys.executable, str(ROOT / 'src/run.py'), '--source-zip', str(source)],
                cwd=tmp, capture_output=True, text=True,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertIn('requires an explicit', completed.stderr)
            self.assertFalse((Path(tmp) / 'data').exists())
