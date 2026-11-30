# Multi-Agent Evidence Replay

[![Reproduce evidence](https://github.com/aamish-ahmad/multi-agent-evidence-replay/actions/workflows/replay.yml/badge.svg)](https://github.com/aamish-ahmad/multi-agent-evidence-replay/actions/workflows/replay.yml)

An offline study of what worker completion records can establish about an interrupted multi-agent workflow. In the paired audit, changing just the payload digest left all three metadata rules' decisions unchanged in **19 of 19** eligible worker records. An authenticated reference to the original record is what makes that change detectable in the receipt simulation.

## Reproduce

Run from the repository root with Python 3.9 or later. The replay uses the standard library and the checked-in projection.

```sh
python3 -m unittest discover -s tests -v
python3 src/run.py --out replay_output
python3 src/run.py --audit --out replay_output
diff -u reference/metrics.json replay_output/metrics.json
diff -u reference/audit.json replay_output/audit.json
```

The default command reproduces the original 300 sampled placements and writes `replay_cases.jsonl`. The paired audit writes 152 rows to `audit_cases.jsonl`, with per-rule decisions and reason codes. Its report includes the ledger's SHA-256 so a comparison with the [checked-in report](reference/audit.json) also checks the ledger bytes.

## Data and scope

The [released projection](data/claude_agents.json) comes from one interrupted Claude research workflow archived on 2 November 2026. It contains 32 pseudonymous worker records, 27 with results, three with failures, and two without terminal events. The original study, built on 8 November, records that the source journal contained zero completed independent claim verifications and no final synthesis. These two observations are preserved for the exact archived projection. The runner reports them as unknown for other inputs.

The public projection includes event order, coarse phase and quality labels, item counts, and payload fingerprints. The raw journal and underlying payloads are private, so public reproduction starts from the projection and tests the replay only. When projecting a different, authorized journal locally, `--source-zip` requires an explicit unused `--normalized` path. The extractor limits phase and quality fields to fixed categories and omits terminals without a matching start. Review derived metadata before sharing it. Even a payload digest can reveal that a known payload was present.

## Paired audit

The status rule looks for a result. The content rule checks item count and the quality flag on the last result. The lineage rule additionally requires a single terminal event, a matching worker, and a terminal index strictly after the start. These are transparent checks on reported fields.

The audit takes every Fetch record that the lineage rule accepts, then evaluates it unchanged and with seven scripted changes. Each row below therefore has exactly one case per eligible source record. Selecting already-accepted records makes the unchanged cases controls for this comparison. Original-record agreement in the [archived replay](reference/metrics.json) is agreement with a structural proxy that shares checks with the rules.

| Case | Cases | Status accepts | Content accepts | Lineage accepts |
| --- | ---: | ---: | ---: | ---: |
| Unchanged control | 19 | 19 | 19 | 19 |
| Wrong worker | 19 | 19 | 19 | 0 |
| Duplicate result | 19 | 19 | 19 | 0 |
| Empty payload metadata | 19 | 19 | 0 | 0 |
| Unreliable quality flag | 19 | 19 | 0 | 0 |
| Result after failure | 19 | 19 | 19 | 0 |
| Terminal at start index | 19 | 19 | 19 | 0 |
| Digest substitution | 19 | 19 | 19 | 19 |

The counts describe this one projection under these interventions. Multiple cases reuse each original record, and the visible faults are deliberately aligned with structural checks. The archived 300 placements sampled the same finite pool with replacement. Neither run estimates live failure rates or independently checks factual claims.

## What a receipt establishes

The HMAC simulation gives the verifier an extra input: a receipt computed over the original record. It accepted all 19 unchanged controls and rejected all 133 modified cases against the original receipts. A second control authenticated 19 deliberately empty records with their own receipts. The lineage rule still rejected all 19. Together, these checks distinguish a record matching what the signer saw from the record satisfying even basic usability checks.

The simulation uses a public test key. Any real assurance would depend on a trusted signer, protected keys, and binding the receipt to the correct workflow and observation. The archived workflow had no such receipt evidence. Evaluating accuracy of the worker's underlying claims requires separate evidence.
