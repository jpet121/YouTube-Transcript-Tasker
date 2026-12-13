"""Save or verify a build checkpoint without relying on chat memory."""
from __future__ import annotations
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from tasker_records import digest

ROOT = Path(__file__).resolve().parents[1]


def inventory(root):
    files = {}
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if not path.is_file() or path.is_symlink():
            continue
        if any(part in ('.runtime', '__pycache__', '.git') for part in relative.parts):
            continue
        if relative.parts[:2] == ('build', 'checkpoints') or path.suffix in ('.tmp', '.lock', '.pyc'):
            continue
        files[relative.as_posix()] = {'sha256': digest(path), 'bytes': path.stat().st_size}
    return files


def save(root: Path, name: str, completed: str, next_step: str, final: bool = False,
         *, max_combined_tokens: int = 400000) -> dict:
    if not isinstance(max_combined_tokens, int) or isinstance(max_combined_tokens, bool) or max_combined_tokens <= 0:
        raise ValueError('Requested pass budget must be a positive integer')
    directory = root / 'build' / 'checkpoints'
    directory.mkdir(parents=True, exist_ok=True)
    previous = sorted(directory.glob('[0-9][0-9][0-9]-*.json'))
    number, link = 1, None
    if previous:
        number = int(previous[-1].name[:3]) + 1
        link = {'file': previous[-1].name, 'sha256': digest(previous[-1])}
    status = 'complete' if final else 'in_progress'
    safe_name = re.sub(r'[\W_]', '-', name).strip('-') or 'pass'
    continuation = (f'# Build continuation - {name}\n\n'
                    f'Status: {status.replace("_", " ")}\n\n'
                    f'Completed: {completed}\n\nNext: {next_step}\n\n'
                    'Read REQUIREMENTS.md and TASKER.md before continuing. Inspect saved run state\n'
                    'and preserve existing pull data unless explicit data-management instructions authorize cleanup.\n'
                    'Verify the latest checkpoint before editing; legitimate later changes will\n'
                    'appear as inventory differences and should be reviewed, not silently discarded.\n')
    (root / 'build' / 'CONTINUE.md').write_text(continuation, encoding='utf-8')
    data = {'schema_version': 1, 'name': name, 'saved_utc': datetime.now(timezone.utc).isoformat(),
            'build_status': status, 'completed': completed,
            'next_step': next_step, 'requested_max_combined_tokens_per_pass': max_combined_tokens,
            'measured_tokens': None, 'token_accounting': 'Unavailable; bounded passes and file checkpoints are used.',
            'previous': link,
            'files': inventory(root)}
    path = directory / f'{number:03d}-{safe_name}.json'
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (directory / 'LATEST.json').write_text(json.dumps({'file': path.name, 'sha256': digest(path)}, indent=2) + '\n', encoding='utf-8')
    return {'checkpoint': str(path), 'files': len(data['files']), 'status': data['build_status']}


def read_checkpoint(directory, pointer, previous=False):
    if Path(pointer['file']).name != pointer['file']:
        raise ValueError('Invalid previous checkpoint path' if previous else 'Invalid checkpoint path')
    path = directory / pointer['file']
    if digest(path) != pointer['sha256']:
        raise ValueError('Checkpoint chain fingerprint changed' if previous else 'Checkpoint fingerprint changed')
    return json.loads(path.read_text(encoding='utf-8'))


def verify(root):
    directory = root / 'build' / 'checkpoints'
    latest = json.loads((directory / 'LATEST.json').read_text(encoding='utf-8'))
    current = read_checkpoint(directory, latest)
    cursor = current
    while cursor.get('previous'):
        cursor = read_checkpoint(directory, cursor['previous'], previous=True)
    actual = inventory(root)
    expected = current['files']
    changed = [name for name in expected if name in actual and expected[name] != actual[name]]
    missing = sorted(set(expected) - set(actual))
    added = sorted(set(actual) - set(expected))
    return {'checkpoint': latest['file'], 'ok': not (changed or missing or added),
            'changed': changed, 'missing': missing, 'added': added, 'files': len(actual)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--name')
    parser.add_argument('--completed', default='')
    parser.add_argument('--next', dest='next_step', default='')
    parser.add_argument('--final', action='store_true')
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--max-combined-tokens', type=int, default=400000,
                        help='Requested pass budget metadata only; no measured token accounting')
    args = parser.parse_args()
    if args.verify:
        result = verify(args.root.resolve())
    elif args.name and args.completed and args.next_step:
        result = save(args.root.resolve(), args.name, args.completed, args.next_step, args.final,
                      max_combined_tokens=args.max_combined_tokens)
    else:
        parser.error('Use --verify, or supply --name, --completed and --next.')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get('ok', True) else 1


if __name__ == '__main__':
    raise SystemExit(main())
