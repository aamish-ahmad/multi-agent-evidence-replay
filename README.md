# Multi-Agent Evidence Replay

A worker can report “done” even after its completion record changes. This repo replays records from one interrupted multi-agent workflow to see which checks catch the change.

**Result:** In 19 paired cases, replacing only the payload digest left all three metadata checks’ decisions unchanged. A simulated receipt for the original record detected every substitution.

## Run it

From the repo root, use Python 3.9 or later. No dependencies or API keys are required.

```sh
python3 -m unittest discover -s tests -v
python3 src/run.py --audit --out replay_output
diff -u reference/audit.json replay_output/audit.json
```

The audit writes 152 cases to `replay_output/audit_cases.jsonl`. Its report includes the SHA-256 of that file. To reproduce the original 300 sampled placements, run `python3 src/run.py --out replay_output` and compare `replay_output/metrics.json` with [the archived report](reference/metrics.json). [GitHub Actions](https://github.com/aamish-ahmad/multi-agent-evidence-replay/actions/workflows/replay.yml) checks both reports.

## What was tested

The [public dataset](data/claude_agents.json) contains 32 pseudonymous worker records from one interrupted Claude research workflow. It preserves event order, coarse labels, item counts, and payload digests. The original journal and payloads are private.

The audit takes all 19 Fetch records that pass the lineage check and runs each unchanged and with seven scripted changes. The status check looks for a result. The content check reads its item count and quality flag. The lineage check also requires one terminal event, the expected worker, and a terminal event after the start. All three accept a digest substitution. The lineage check rejects the other six changes in every pair. [Full results](reference/audit.json) · [Audit code](src/audit.py)

The receipt simulation uses HMAC with a public test key. With receipts computed from the original records, it accepts 19 unchanged records and rejects 133 modified records. It also authenticates 19 empty records when given receipts for those records. The lineage check rejects all 19. Matching a receipt establishes which record was authenticated. It does not establish whether the result is usable or the worker’s claims are true.

These are scripted comparisons on records from one workflow. The audit starts with records that pass lineage and reuses them across conditions, so the counts do not estimate real-world failure rates.

## Citation

Aamish Ahmad (2026), *Multi-Agent Evidence Replay*. Include the commit SHA of the version you ran.
