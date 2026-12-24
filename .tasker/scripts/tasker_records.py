"""Scoped decision records and cooperative workspace serialization. Standard library only."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import threading
from uuid import uuid4

_held = threading.local()


def require(condition, message, error=ValueError):
    if not condition:
        raise error(message)


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    path = Path(path)
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for value in iter(lambda: stream.read(1048576), b''): h.update(value)
    return h.hexdigest()


def safe(root, relative):
    root = Path(root)
    require(not (root.is_symlink() or (hasattr(root, 'is_junction') and root.is_junction())),
            'Linked workspace roots are not supported for data operations')
    root = root.resolve()
    rel = PurePosixPath(str(relative).replace('\\', '/'))
    require(not (rel.is_absolute() or '..' in rel.parts or ':' in str(rel)),
            'Path escapes the managed workspace')
    target = root.joinpath(*rel.parts)
    cursor = target
    while cursor != root:
        require(not (cursor.is_symlink() or (hasattr(cursor, 'is_junction') and cursor.is_junction())),
                'Linked paths are not allowed in managed data')
        cursor = cursor.parent
    require(target.resolve().is_relative_to(root), 'Path escapes the managed workspace')
    return target


def files_under(root, relative):
    directory = safe(root, relative)
    if not directory.exists(): return []
    if directory.is_file(): return [directory]
    found = []
    for current, dirs, files in os.walk(directory, followlinks=False):
        base = Path(current)
        for name in dirs + files: safe(root, (base / name).relative_to(root))
        found.extend(base / name for name in files)
    return sorted(found)


@contextmanager
def workspace_lock(root):
    key = str(Path(root).resolve())
    held = getattr(_held, 'roots', {})
    if key in held:
        yield
        return
    lock = safe(root, '.pull-data.lock')
    token = uuid4().hex
    try:
        with lock.open('x', encoding='utf-8') as stream:
            json.dump({'pid': os.getpid(), 'token': token, 'started_utc': utc()}, stream)
    except FileExistsError:
        raise ValueError('Workspace is locked; wait for the running operation. Inspect a stale lock before removing it.') from None
    held[key] = token
    _held.roots = held
    try:
        yield
    finally:
        held.pop(key, None)
        if lock.exists() and json.loads(lock.read_text(encoding='utf-8')).get('token') == token:
            lock.unlink()


class DecisionRecords:
    def __init__(self, root, writer):
        self.root = safe(root, '.')
        self.writer = writer

    def locations(self, run_id=None):
        if run_id:
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', run_id): raise ValueError('Invalid run ID')
            directory = safe(self.root, 'runs/' + run_id)
            if not (directory / 'request.json').is_file(): raise ValueError('Unknown active run')
            return directory / 'DECISIONS.md', directory / 'decisions.baseline.json'
        return safe(self.root, 'DECISIONS.md'), safe(self.root, 'data/decision-baselines/workspace.json')

    def workspace_paths(self):
        paths = []
        for rel in ('TASKER.md', 'AGENTS.md', 'CONTEXT.md', '_config', 'scripts', 'docs', 'references'):
            paths.extend(files_under(self.root, rel))
        paths = [p for p in paths
                 if '__pycache__' not in p.parts and p.suffix not in ('.tmp', '.pyc', '.lock')]
        for p in safe(self.root, 'stages').glob('*/CONTEXT.md'):
            paths.append(safe(self.root, p.relative_to(self.root)))
        return paths

    def snapshot(self, run_id=None):
        paths = []
        if run_id:
            self.locations(run_id)
            paths.append(safe(self.root, f'runs/{run_id}/request.json'))
            for rel in (f'runs/{run_id}/inputs', f'runs/{run_id}/edits', f'stages/02_select/output/{run_id}/selection.json'):
                paths.extend(files_under(self.root, rel))
        else:
            paths = self.workspace_paths()
        return {p.relative_to(self.root).as_posix(): {'sha256': digest(p), 'bytes': p.stat().st_size}
                for p in sorted(set(paths)) if p.is_file()}

    def check(self, run_id=None):
        ledger, baseline = self.locations(run_id)
        current = self.snapshot(run_id)
        if not baseline.exists():
            return {'scope': run_id or 'workspace', 'baseline_exists': False, 'changes': [],
                    'message': 'No decision baseline yet; no historical explanation can be inferred.', 'ledger': ledger.relative_to(self.root).as_posix()}
        saved = json.loads(baseline.read_text(encoding='utf-8'))
        ledger_changed = (digest(ledger) if ledger.exists() else None) != saved.get('ledger_sha256')
        old = saved['files']
        changes = [{'path': name, 'before': old.get(name), 'after': current.get(name),
                    'explanation': 'No recorded reason for this byte change'}
                   for name in sorted(old.keys() | current.keys()) if old.get(name) != current.get(name)]
        return {'scope': run_id or 'workspace', 'baseline_exists': True, 'changes': changes,
                'ledger': ledger.relative_to(self.root).as_posix(), 'last_decision': saved['last_decision'],
                'ledger_changed_outside_recorder': ledger_changed}

    def prepare_entry(self, run_id, why, files, supersedes, accept_log_change):
        ledger, baseline = self.locations(run_id)
        assessment = self.check(run_id)
        self.assert_log_change(assessment, why, accept_log_change)
        current = self.snapshot(run_id)
        saved = json.loads(baseline.read_text(encoding='utf-8')) if baseline.exists() else None
        original = ledger.read_text(encoding='utf-8') if ledger.exists() else (
            '# Decisions — ' + (run_id or 'workspace') + '\n\n'
            'Concise what/why/corrections. Earlier entries remain; supersession appends a new entry. '
            'Reasons not supplied are labelled. Byte baselines do not prove semantic correctness.\n\n')
        if supersedes and f'| {supersedes} |' not in original:
            raise ValueError('Superseded decision ID does not exist in this scope')
        old = saved['files'] if saved else current.copy()
        names = [PurePosixPath(str(name).replace('\\', '/')).as_posix() for name in files]
        return ledger, baseline, assessment, current, saved, original, old, names

    @staticmethod
    def assert_log_change(assessment, why, accept_log_change):
        if assessment.get('ledger_changed_outside_recorder') and not accept_log_change:
            raise ValueError('Decision log changed outside the recorder; inspect it, then record a correction with --accept-log-change and its reason')
        if accept_log_change and (not why.strip() or why == 'Not supplied.'):
            raise ValueError('Accepting a manual log change requires its actual --why')

    def entry_versions(self, names, current, old, ledger, saved, assessment):
        for name in names:
            safe(self.root, name)
            if name not in current and name not in old:
                raise ValueError('File is outside this decision tracking scope: ' + name)
        versions = {name: {'before': old.get(name), 'after': current.get(name)} for name in names}
        if assessment.get('ledger_changed_outside_recorder'):
            versions[ledger.relative_to(self.root).as_posix()] = {
                'before': saved['ledger_sha256'],
                'after_reviewed_edit': digest(ledger) if ledger.exists() else None}
        return versions

    def add(self, what, why='Not supplied.', *, run_id=None, actor='user', kind='decision',
            before='', after='', rejected='Not discussed.', files=(), supersedes='', status='recorded', accept_log_change=False):
        if actor not in ('user', 'agent', 'system'): raise ValueError('Invalid decision actor')
        if status not in ('recorded', 'proposed'): raise ValueError('Invalid decision status')
        if not what.strip(): raise ValueError('A decision/correction description is required')
        with workspace_lock(self.root):
            ledger, baseline, assessment, current, saved, original, old, names = self.prepare_entry(
                run_id, why, files, supersedes, accept_log_change)
            versions = self.entry_versions(names, current, old, ledger, saved, assessment)
            decision_id = 'D-' + uuid4().hex[:12]
            optional = [value or default for value, default in zip(
                (why, before, after, supersedes), ('Not supplied.', 'Not specified.', 'Not specified.', 'None'))]
            entry = [decision_id, utc(), kind, actor, status, what, optional[0], rejected,
                     *optional[1:], json.dumps(versions, ensure_ascii=False, sort_keys=True)]
            self.commit_entry(ledger, baseline, original, entry, names, old, current, status)
            return {'decision_id': decision_id, 'scope': run_id or 'workspace',
                    'ledger': ledger.relative_to(self.root).as_posix(), 'status': status,
                    'unexplained_changes_before_recording': len(assessment['changes'])}

    def commit_entry(self, ledger, baseline, original, entry, names, old, current, status):
        if '| ID |' not in original:
            original += '| ID | UTC | Kind | Actor | Status | What | Why | Ruled out / why | Before | After | Supersedes | File changes |\n'
            original += '| ' + ' | '.join(['---'] * 12) + ' |\n'
        cells = (str(value).replace('|', '\\|').replace('\r', '').replace('\n', ' ↵ ') for value in entry)
        content = original + '| ' + ' | '.join(cells) + ' |\n'
        ledger.parent.mkdir(parents=True, exist_ok=True)
        self.writer(ledger, content.encode('utf-8'))
        if status != 'proposed':
            for name in names:
                if name in current: old[name] = current[name]
                else: old.pop(name, None)
        value = {'schema_version': 1, 'files': old, 'last_decision': entry[0],
                 'ledger_sha256': digest(ledger), 'updated_utc': utc()}
        self.writer(baseline, (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
