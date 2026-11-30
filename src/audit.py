"""Paired, exhaustive checks on the released Fetch records."""

from collections import Counter
import hashlib
import json

from evidence_replay import FAULTS, METHODS, assess, host_check, host_sign, make_mutation


def audit_mutation(record, kind):
    if kind == 'terminal_at_start':
        changed = make_mutation(record, 'valid')
        changed['terminals'][0]['event_index'] = record['start_index']
        return changed

    changed = make_mutation(record, kind)
    altered = changed['terminals'][-1]
    original = record['terminals'][0]
    if kind == 'wrong_agent':
        altered['worker'] = 'UNMATCHED'
    elif kind == 'result_after_failure':
        # Keep both terminal events after the start even when the first result
        # originally followed the start immediately.
        changed['terminals'][0]['event_index'] = original['event_index']
        altered['event_index'] = original['event_index'] + 1
    elif kind == 'plausible_forgery':
        altered['payload_digest'] = ('b' if original['payload_digest'] == 'a' * 64 else 'a') * 64
    return changed


def audit(data):
    # Selection defines the population under test. It is not a test of the
    # lineage rule on the original records that it rejected.
    sources = [row for row in data if row['phase'] == 'Fetch' and assess(row, 'lineage')[0]]
    if not sources:
        raise ValueError('no lineage-accepted Fetch records to audit')

    demo_key = b'public-demo-key-for-receipt-conformance'
    families = (*FAULTS, 'terminal_at_start')
    outcomes = {kind: Counter({method: 0 for method in METHODS}) for kind in ('unchanged', *families)}
    receipt_checks = Counter()
    records = []
    for source in sources:
        receipt = host_sign(source, demo_key)
        clean_decisions = {name: assess(source, name) for name in METHODS}
        for kind in outcomes:
            candidate = source if kind == 'unchanged' else audit_mutation(source, kind)
            changed = kind != 'unchanged'
            if (candidate != source) != changed:
                raise ValueError(f'{kind}: intervention did not change its source record')
            decisions = {name: assess(candidate, name) for name in METHODS}
            outcomes[kind].update(name for name, (accepted, _) in decisions.items() if accepted)
            bound_to_original = host_check(candidate, receipt, demo_key)
            control = 'modified_rejected' if changed else 'unchanged_accepted'
            receipt_checks[control] += int(bound_to_original != changed)
            records.append({
                'worker': source['worker'],
                'intervention': kind,
                'structural_decisions': {name: {'accepted': accepted, 'reason': reason}
                                         for name, (accepted, reason) in decisions.items()},
                'same_decisions_as_original': decisions == clean_decisions,
                'matches_original_receipt': bound_to_original,
            })

        incomplete = audit_mutation(source, 'empty_payload')
        incomplete_receipt = host_sign(incomplete, demo_key)
        receipt_checks['signed_but_structurally_rejected'] += int(
            host_check(incomplete, incomplete_receipt, demo_key) and not assess(incomplete, 'lineage')[0]
        )

    ledger = ''.join(json.dumps(row, sort_keys=True) + '\n' for row in records).encode('utf-8')
    report = {
        'eligible_fetch_records': len(sources),
        'distinct_source_intervention_pairs': len(records),
        'paired_cases': {kind: {'cases': len(sources), 'accepted': dict(counts)}
                         for kind, counts in outcomes.items()},
        'digest_substitutions_with_unchanged_rule_decisions': sum(
            row['same_decisions_as_original'] for row in records if row['intervention'] == 'plausible_forgery'
        ),
        'receipt_controls': dict(receipt_checks),
        'ledger_sha256': hashlib.sha256(ledger).hexdigest(),
    }
    return report, ledger
