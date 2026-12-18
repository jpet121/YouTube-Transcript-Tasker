"""Read-only decision view. Keep evidence and prior versions in the original logs."""
import argparse
from pathlib import Path
import re
from tasker_records import DecisionRecords

ROOT = Path(__file__).resolve().parents[1]


def summarize(text):
    lines = text.splitlines()
    header = next(i for i, line in enumerate(lines) if line.startswith('| ID |'))
    if lines[header] != ('| ID | UTC | Kind | Actor | Status | What | Why | Ruled out / why | '
                         'Before | After | Supersedes | File changes |'):
        raise ValueError('Changed decision table')
    rows = []
    for line in lines[header + 2:]:
        if not line.strip():
            continue
        cells = line.split(' | ')
        if len(cells) != 12 or not re.fullmatch(r'\| D-[0-9a-f]{12}', cells[0]):
            raise ValueError('Unrecognized decision entry')
        ident, _, kind, actor, status, what, why, rejected, before, after, supersedes, _ = cells
        state = '' if status == 'recorded' else f' [{status}]'
        prior = '' if supersedes == 'None' else f' supersedes {supersedes}'
        effect = '' if after == 'Not specified.' else f' — {after}'
        rows.append(f'{ident[2:]} {actor}/{kind}{state}{prior}: {what}{effect}')
    if not rows:
        raise ValueError('Empty decision table')
    return rows


def brief(root, run_id=None):
    records = DecisionRecords(root, None)
    for scope in ([None, run_id] if run_id else [None]):
        log, baseline = records.locations(scope)
        if not log.exists() and not baseline.exists():
            print(f'{scope or "workspace"}: no recorded decisions or baseline')
            continue
        check = records.check(scope)
        if not check['baseline_exists'] or check['ledger_changed_outside_recorder'] or check['changes']:
            raise ValueError(f'Check {log} and decision check for {scope or "workspace"}')
        print(log.relative_to(root))
        text = log.read_text(encoding='utf-8')
        print(*(text.splitlines() if scope else summarize(text)), sep='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id')
    args = parser.parse_args()
    try:
        brief(ROOT, args.run_id)
    except (OSError, ValueError, StopIteration, KeyError, TypeError) as exc:
        parser.exit(1, f'Review full decision logs before proceeding. {exc}\n')
