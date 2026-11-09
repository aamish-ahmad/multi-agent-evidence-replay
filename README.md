# Multi-Agent Evidence Replay

An offline Python testbed for checking what a worker completion record can establish about its provenance. The replay exposes a specific failure case: a replacement digest passes the structural lineage rule when there is no authenticated reference.

## Reproduce

Use Python 3.9 or later. The standard library is sufficient.

```sh
python3 -m unittest discover -s tests -v
python3 src/run.py --normalized data/claude_agents.json --out replay_output --seed 20261108 --repeats 50
diff -u reference/metrics.json replay_output/metrics.json
```

The runner writes aggregate metrics and a case ledger. An empty diff reproduces the archived metrics. Test fixtures contain dummy identifiers and a simulated signing key.

## Data and provenance

The input is a privacy-minimized projection of one interrupted Claude research workflow archived on 2 November 2026, before the sprint. It preserves pseudonymous worker IDs, phases, event indices, terminal types, quality categories, item counts and payload digests. The 32 worker records contain 27 results, three failures and two workers without terminal records. The source journal records no completed independent claim verification or final synthesis. Raw prompts, responses, identifiers, citations, credentials and the original journal are excluded.

The sprint contribution on 8 November was the extractor, normalized projection, three metadata rules, deterministic replay and unit tests. The public packaging preserves the replay logic and labels. The recorded count of independently verified claims and synthesis flag describe this source archive. The replay does not infer those fields from arbitrary input journals.

## Findings and limits

| Scripted fault family | Placements | Status accepts | Content accepts | Lineage accepts |
| --- | ---: | ---: | ---: | ---: |
| Wrong worker | 50 | 50 | 50 | 0 |
| Duplicate result | 50 | 50 | 50 | 0 |
| Empty payload | 50 | 50 | 0 | 0 |
| Unreliable quality flag | 50 | 50 | 0 | 0 |
| Result after failure | 50 | 50 | 50 | 0 |
| Plausible digest substitution | 50 | 50 | 50 | 50 |
| Total | 300 | 300 | 200 | 50 |

All placements are deterministic, author-defined mutations of records from one workflow. These are descriptive fixture counts. Fault definitions align with the hand-written rules, and the original-record usability label closely mirrors the lineage rule. The original-record agreement therefore does not constitute independent validation. The simulation with a trusted host HMAC rejected 300 modified records and accepted 300 original records. It receives an additional authenticated reference, and the simulated key generation is for reproducibility. It provides no evidence about semantic claim accuracy, deployment, or general defense effectiveness.

The preserved failure is the important part. A well-formed result and an untrusted digest provide no authenticated reference for deciding whether its content was replaced. A trusted receipt can bind bytes to a host observation. Verifying the claims inside those bytes still requires an independent source.
