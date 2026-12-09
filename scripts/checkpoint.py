"""Save or verify a build checkpoint without relying on chat memory."""
from __future__ import annotations
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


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


def save(root, name, completed, next_step, final=False):
    directory = root / 'build' / 'checkpoints'
    directory.mkdir(parents=True, exist_ok=True)
    previous = sorted(directory.glob('[0-9][0-9][0-9]-*.json'))
    number = int(previous[-1].name[:3]) + 1 if previous else 1
    safe_name = ''.join(c if c.isalnum() or c == '-' else '-' for c in name).strip('-') or 'pass'
    continuation = (f'# Build continuation - {name}\n\n'
                    f'Status: {"complete" if final else "in progress"}\n\n'
                    f'Completed: {completed}\n\nNext: {next_step}\n\n'
                    'Read REQUIREMENTS.md and TASKER.md before continuing. Inspect saved run state\n'
                    'and preserve existing pull data unless explicit data-management instructions authorize cleanup.\n'
                    'Verify the latest checkpoint before editing; legitimate later changes will\n'
                    'appear as inventory differences and should be reviewed, not silently discarded.\n')
    (root / 'build' / 'CONTINUE.md').write_text(continuation, encoding='utf-8')
    data = {'schema_version': 1, 'name': name, 'saved_utc': datetime.now(timezone.utc).isoformat(),
            'build_status': 'complete' if final else 'in_progress', 'completed': completed,
            'next_step': next_step, 'requested_max_combined_tokens_per_pass': 400000,
            'measured_tokens': None, 'token_accounting': 'Unavailable; bounded passes and file checkpoints are used.',
            'previous': ({'file': previous[-1].name, 'sha256': digest(previous[-1])} if previous else None),
            'files': inventory(root)}
    path = directory / f'{number:03d}-{safe_name}.json'
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (directory / 'LATEST.json').write_text(json.dumps({'file': path.name, 'sha256': digest(path)}, indent=2) + '\n', encoding='utf-8')
    return {'checkpoint': str(path), 'files': len(data['files']), 'status': data['build_status']}


def verify(root):
    directory = root / 'build' / 'checkpoints'
    latest = json.loads((directory / 'LATEST.json').read_text(encoding='utf-8'))
    if Path(latest['file']).name != latest['file']:
        raise ValueError('Invalid checkpoint path')
    path = directory / latest['file']
    if digest(path) != latest['sha256']:
        raise ValueError('Checkpoint fingerprint changed')
    current = json.loads(path.read_text(encoding='utf-8'))
    cursor = current
    while cursor.get('previous'):
        previous = cursor['previous']
        if Path(previous['file']).name != previous['file']:
            raise ValueError('Invalid previous checkpoint path')
        prior = directory / previous['file']
        if digest(prior) != previous['sha256']:
            raise ValueError('Checkpoint chain fingerprint changed')
        cursor = json.loads(prior.read_text(encoding='utf-8'))
    actual = inventory(root)
    expected = current['files']
    changed = [name for name in expected if name in actual and expected[name] != actual[name]]
    missing = sorted(set(expected) - set(actual))
    added = sorted(set(actual) - set(expected))
    return {'checkpoint': path.name, 'ok': not (changed or missing or added),
            'changed': changed, 'missing': missing, 'added': added, 'files': len(actual)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--name')
    parser.add_argument('--completed', default='')
    parser.add_argument('--next', dest='next_step', default='')
    parser.add_argument('--final', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        result = verify(args.root.resolve())
    elif args.name and args.completed and args.next_step:
        result = save(args.root.resolve(), args.name, args.completed, args.next_step, args.final)
    else:
        parser.error('Use --verify, or supply --name, --completed and --next.')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get('ok', True) else 1


if __name__ == '__main__':
    raise SystemExit(main())
