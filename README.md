# Multi-Agent Evidence Replay

[![Reproduce evidence](https://github.com/aamish-ahmad/multi-agent-evidence-replay/actions/workflows/replay.yml/badge.svg)](https://github.com/aamish-ahmad/multi-agent-evidence-replay/actions/workflows/replay.yml)

**What can you verify from an agent’s “done” record?** This offline Python study replays completion records from one interrupted multi-agent workflow. It checks how three rules respond when the evaluator changes a record and what an authenticated reference adds.

[Run locally](#reproduce) · [Paired audit results](reference/audit.json) · [Input data](data/claude_agents.json) · [GitHub Actions](https://github.com/aamish-ahmad/multi-agent-evidence-replay/actions/workflows/replay.yml)

| What we checked | Observed result |
| --- | --- |
| Coverage | 32 worker records in the released projection. The audit evaluates 19 eligible Fetch records across eight conditions, for 152 cases. |
| Digest substitution | All three metadata rules made exactly the same decisions in **19 of 19** substitutions. |
| Simulated host receipt | The verifier accepted 19 unchanged records and rejected 133 changed records against receipts computed from their originals. |

For example, a worker record can still have the expected worker ID, a valid event order, and five reported items after its digest changes. Those fields pass the lineage rule. Comparing with a receipt for the original record exposes the mismatch. The experiment measures record integrity in a controlled replay. Checking whether the worker’s claims are accurate requires separate evidence.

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

## Inspect the implementation

| File | What to inspect |
| --- | --- |
| [src/evidence_replay.py](src/evidence_replay.py) | Journal projection, the three metadata rules, and the original sampled replay |
| [src/audit.py](src/audit.py) | Paired interventions, reason codes, and the simulated receipt controls |
| [tests/](tests/) | Regression checks for the audit, input handling, and evidence boundaries |
| [reference/](reference/) | Expected outputs for the original replay and paired audit |

## Cite

Aamish Ahmad (2026). *Multi-Agent Evidence Replay*. GitHub research artifact. Include the [commit SHA](https://github.com/aamish-ahmad/multi-agent-evidence-replay/commits/main/) you ran so readers can reproduce the same version.
