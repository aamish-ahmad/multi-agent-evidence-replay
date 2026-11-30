"""Run the archived replay or the paired audit without external services."""

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from audit import audit
from evidence_replay import anonymize_journal, evaluate, validate_projection


def _json_bytes(value):
    return (json.dumps(value, indent=2) + '\n').encode('utf-8')


def _read_journal(archive_path):
    with zipfile.ZipFile(archive_path) as archive:
        members = [entry for entry in archive.infolist()
                   if entry.filename.rsplit('/', 1)[-1] == 'workflow_journal.jsonl']
        if len(members) != 1:
            raise ValueError('expected exactly one workflow_journal.jsonl in source archive')
        return archive.read(members[0])


def _write_projection(path, data, raw):
    companion = path.with_suffix('.source_sha256.txt')
    if path == companion or path.exists() or companion.exists():
        raise FileExistsError('choose an unused normalized path and source checksum path')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as file:
        file.write(_json_bytes(data))
    with companion.open('x', encoding='ascii', newline='\n') as file:
        file.write(hashlib.sha256(raw).hexdigest() + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-zip', type=Path, help='private source archive for explicit projection')
    parser.add_argument('--normalized', type=Path, help='projection input, or unused path with --source-zip')
    parser.add_argument('--out', type=Path, default=Path('reports'))
    parser.add_argument('--repeats', type=int, help='archived replay only (default: 50)')
    parser.add_argument('--seed', type=int, help='archived replay only (default: 20261108)')
    parser.add_argument('--audit', action='store_true', help='run the exhaustive paired audit')
    args = parser.parse_args()
    if args.source_zip and args.normalized is None:
        parser.error('--source-zip requires an explicit, unused --normalized path')
    if args.audit and (args.repeats is not None or args.seed is not None):
        parser.error('--repeats and --seed apply only to the archived replay')
    if args.repeats is not None and args.repeats <= 0:
        parser.error('--repeats must be a positive integer')

    try:
        source_path = args.normalized or Path('data/claude_agents.json')
        raw = _read_journal(args.source_zip) if args.source_zip else None
        if raw is None:
            data = json.loads(source_path.read_text(encoding='utf-8'))
        else:
            data = anonymize_journal([json.loads(line) for line in raw.splitlines() if line.strip()])

        if args.audit:
            validate_projection(data)
            result, ledger = audit(data)
            report_name, ledger_name = 'audit.json', 'audit_cases.jsonl'
        else:
            result = evaluate(data, 50 if args.repeats is None else args.repeats,
                              20261108 if args.seed is None else args.seed)
            cases = result.pop('case_ledger')
            ledger = ''.join(json.dumps(row, sort_keys=True) + '\n' for row in cases).encode('utf-8')
            report_name, ledger_name = 'metrics.json', 'replay_cases.jsonl'

        outputs = {(args.out / name).resolve() for name in (report_name, ledger_name)}
        protected = {source_path.resolve()}
        if args.source_zip:
            protected.add(args.source_zip.resolve())
        if outputs & protected:
            raise ValueError('evidence output would overwrite an input')
        if raw is not None:
            _write_projection(source_path, data, raw)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / report_name).write_bytes(_json_bytes(result))
        (args.out / ledger_name).write_bytes(ledger)
    except (ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile) as error:
        detail = 'private journal or output could not be processed' if args.source_zip else str(error)
        parser.exit(2, f'{parser.prog}: {detail}\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
