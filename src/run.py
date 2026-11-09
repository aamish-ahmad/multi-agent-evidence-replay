"""Offline replication CLI. Only stdlib; no network and no model calls."""
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from evidence_replay import anonymize_journal,evaluate

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source-zip',type=Path,default=None)
    p.add_argument('--normalized',type=Path,default=Path('data/claude_agents.json'))
    p.add_argument('--out',type=Path,default=Path('reports'))
    p.add_argument('--repeats',type=int,default=50)
    p.add_argument('--seed',type=int,default=20261108)
    args=p.parse_args()
    if args.source_zip:
        with zipfile.ZipFile(args.source_zip) as z:
            name=next((x for x in z.namelist() if x.endswith('/workflow_journal.jsonl')),None)
            if name is None:raise ValueError('missing original workflow_journal.jsonl')
            raw=z.read(name)
            data=anonymize_journal([json.loads(x) for x in raw.splitlines() if x.strip()])
            args.normalized.parent.mkdir(parents=True,exist_ok=True)
            args.normalized.write_text(json.dumps(data,indent=2)+'\n')
            args.normalized.with_suffix('.source_sha256.txt').write_text(hashlib.sha256(raw).hexdigest()+'\n')
    else:
        data=json.loads(args.normalized.read_text())
    result=evaluate(data,args.repeats,args.seed)
    args.out.mkdir(parents=True,exist_ok=True)
    cases=result.pop('case_ledger')
    (args.out/'metrics.json').write_text(json.dumps(result,indent=2)+'\n')
    (args.out/'replay_cases.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in cases))
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
