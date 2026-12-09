"""Previewed, confirmed pull-data lifecycle. No network calls or unbounded recursive deletion."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED
from tasker_records import safe, files_under, digest, workspace_lock, utc, DecisionRecords


class PullData:
    def __init__(self, root, stages, writer):
        self.root = safe(root, '.')
        self.stages = stages
        self.writer = writer

    def read(self, relative):
        return json.loads(safe(self.root, relative).read_text(encoding='utf-8-sig'))

    def write(self, relative, value):
        self.writer(safe(self.root, relative), (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8'))

    def active(self):
        rows = []
        directory = safe(self.root, 'runs')
        if not directory.exists(): return rows
        for child in sorted(directory.iterdir()):
            safe(self.root, child.relative_to(self.root))
            if child.name == 'attempt-history': continue
            if not child.is_dir(): continue
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', child.name): raise ValueError('Invalid stored run directory')
            if not (child / 'request.json').exists() and not (child / 'state.json').exists(): continue
            request = self.read(f'runs/{child.name}/request.json')
            state = self.read(f'runs/{child.name}/state.json')
            if request.get('run_id') != child.name or state.get('run_id') != child.name:
                raise ValueError('Run identity differs from its directory')
            rows.append({'run_id': child.name, 'channel': request['channel'], 'status': state['status'],
                         'created_utc': request['created_utc']})
        return sorted(rows, key=lambda row: (row['created_utc'], row['run_id']))

    def pending(self):
        values = []
        for p in files_under(self.root, 'data/actions'):
            if p.suffix != '.json': continue
            value = self.read(p.relative_to(self.root))
            if value['status'] == 'cleaning':
                values.append({'transaction': value['id'], 'action': value['action'],
                               'confirmation_token': value['plan']['confirmation_token']})
        return values

    def list(self):
        archives = [{'path': p.relative_to(self.root).as_posix(), 'bytes': p.stat().st_size}
                    for p in files_under(self.root, 'archives') if p.suffix == '.zip']
        historical = [p.relative_to(self.root).as_posix() for p in files_under(self.root, 'runs/attempt-history') if p.name == 'request.json']
        return {'active': self.active(), 'archives': archives, 'pending_cleanup': self.pending(),
                'preserved_historical_attempts': historical}

    def assert_idle(self):
        if self.pending(): raise ValueError('Cleanup is pending; use data finish with its recorded confirmation token before starting another operation')
        self.assert_decision_log()
        for p in files_under(self.root, 'runs'):
            if p.name == 'run.lock': raise ValueError('A run is locked; cleanup is refused')

    def assert_decision_log(self):
        if DecisionRecords(self.root, self.writer).check().get('ledger_changed_outside_recorder'):
            raise ValueError('Workspace decision log changed manually; review and acknowledge it before clearing data')

    def inventory(self, paths):
        return {p.relative_to(self.root).as_posix(): {'sha256': digest(p), 'bytes': p.stat().st_size}
                for p in sorted(set(paths))}

    def token(self, plan):
        keys = ('schema_version', 'action', 'run_ids', 'active', 'files', 'archive_payloads', 'latest_sha256', 'kept_cache_video_ids')
        raw = json.dumps({'root': str(self.root), **{key: plan[key] for key in keys}},
                         sort_keys=True, separators=(',', ':')).encode('utf-8')
        return hashlib.sha256(raw).hexdigest()[:20]

    def scopes(self, run_id):
        return [f'runs/{run_id}'] + [f'stages/{n:02d}_{stage}/output/{run_id}' for n, stage in enumerate(self.stages, 1)]

    def caption_ids(self, run_id):
        ids = set()
        for scope in self.scopes(run_id):
            for p in files_under(self.root, scope):
                if p.parent.name == 'captions' and p.suffix == '.json' and re.fullmatch(r'[A-Za-z0-9_-]{11}', p.stem): ids.add(p.stem)
                if p.name == 'selection.json':
                    value = self.read(p.relative_to(self.root))
                    for entry in value.get('entries', []):
                        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', entry.get('id', '')): raise ValueError('Invalid selected video ID')
                        ids.add(entry['id'])
        return ids

    def plan(self, action, *, run_id=None, all_runs=False):
        if action not in ('archive', 'delete'): raise ValueError('Choose archive or delete')
        self.assert_idle()
        active = self.active()
        if bool(run_id) == bool(all_runs): raise ValueError('Choose --run-id or --all')
        selected = [row['run_id'] for row in active] if all_runs else [run_id]
        if not selected or any(rid not in {r['run_id'] for r in active} for rid in selected): raise ValueError('No matching active pull')
        kept_ids = set()
        for row in active:
            if row['run_id'] not in selected: kept_ids |= self.caption_ids(row['run_id'])
        # Historical attempts are intentionally outside active deletion. Protect their cache references.
        for p in files_under(self.root, 'runs/attempt-history'):
            if p.parent.name == 'captions' and p.suffix == '.json': kept_ids.add(p.stem)
            if p.name == 'request.json':
                historical_id = p.parent.name
                for n, stage in enumerate(self.stages, 1):
                    for source in files_under(self.root, f'stages/{n:02d}_{stage}/output/{historical_id}'):
                        if source.parent.name == 'captions': kept_ids.add(source.stem)
        payloads = {}
        removal = []
        for rid in selected:
            run_files = [p for scope in self.scopes(rid) for p in files_under(self.root, scope)]
            caches = []
            for video_id in self.caption_ids(rid):
                objects = files_under(self.root, 'cache/captions/' + video_id)
                caches.extend(objects)
                if video_id not in kept_ids: removal.extend(objects)
            payload = run_files + caches
            ledger = safe(self.root, 'DECISIONS.md')
            if ledger.exists(): payload.append(ledger)
            payloads[rid] = self.inventory(payload)
            removal.extend(run_files)
        pointer = safe(self.root, 'delivery/LATEST.json')
        value = {'schema_version': 1, 'action': action, 'run_ids': selected, 'active': active,
                 'files': self.inventory(removal), 'archive_payloads': payloads,
                 'latest_sha256': digest(pointer) if pointer.exists() else None,
                 'kept_cache_video_ids': sorted(kept_ids)}
        value['confirmation_token'] = self.token(value)
        value['file_count'] = len(value['files'])
        value['bytes'] = sum(item['bytes'] for item in value['files'].values())
        value['archive_count'] = len(selected) if action == 'archive' else 0
        return value

    def verify_archive(self, relative):
        path = safe(self.root, relative)
        if not path.is_relative_to(safe(self.root, 'archives')) or path.suffix != '.zip':
            raise ValueError('Choose an archive inside this workspace archives folder')
        with ZipFile(path) as z:
            names = z.namelist()
            if len(names) != len(set(names)): raise ValueError('Archive contains duplicate paths')
            for name in names:
                rel = PurePosixPath(name)
                if rel.is_absolute() or '..' in rel.parts or '\\' in name or ':' in name:
                    raise ValueError('Archive contains an unsafe path')
            manifest = json.loads(z.read('ARCHIVE_MANIFEST.json'))
            if set(names) != set(manifest['files']) | {'ARCHIVE_MANIFEST.json', 'ARCHIVE_README.txt'}:
                raise ValueError('Archive file inventory changed')
            for name, expected in manifest['files'].items():
                raw = z.read(name)
                if hashlib.sha256(raw).hexdigest() != expected['sha256'] or len(raw) != expected['bytes']:
                    raise ValueError('Archive fingerprint mismatch: ' + name)
            if z.testzip(): raise ValueError('Archive ZIP checksum failed')
        return {'ok': True, 'path': path.relative_to(self.root).as_posix(), 'sha256': digest(path),
                'run_id': manifest['run_id'], 'files': len(manifest['files'])}

    def create_archive(self, rid, payload, transaction, reason):
        directory = safe(self.root, 'archives')
        directory.mkdir(exist_ok=True)
        final = directory / f'{transaction}-{rid}.zip'
        temporary = directory / (final.name + '.tmp')
        if final.exists() or temporary.exists(): raise ValueError('Archive destination already exists')
        manifest = {'schema_version': 1, 'run_id': rid, 'created_utc': utc(), 'reason': reason,
                    'files': payload, 'scope': 'Run data plus associated caption cache and a workspace-decision snapshot; not a program/runtime backup.'}
        try:
            with ZipFile(temporary, 'x', ZIP_DEFLATED) as z:
                for name, expected in payload.items():
                    path = safe(self.root, name)
                    if digest(path) != expected['sha256']: raise ValueError('Input changed while archiving: ' + name)
                    z.write(path, name)
                z.writestr('ARCHIVE_MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=2))
                z.writestr('ARCHIVE_README.txt', 'Pull data archive. Original workspace-relative paths are retained.\n'
                    'Inspect this ZIP and its manifest before restoring into a separate tasker copy.\n'
                    'Never overwrite current work. Use a compatible tasker revision to resume.\n'
                    'DECISIONS.md at the ZIP root is a historical context snapshot, not a replacement for current operating decisions.\n'
                    'Application code, installed runtimes and credentials are not included.\n')
            # Validate every byte while the archive is still provisional. No active files have been removed.
            with ZipFile(temporary) as z:
                for name, expected in payload.items():
                    raw = z.read(name)
                    if hashlib.sha256(raw).hexdigest() != expected['sha256']: raise ValueError('Archive verification failed')
                if z.testzip(): raise ValueError('Archive ZIP checksum failed')
            temporary.rename(final)
            return self.verify_archive(final.relative_to(self.root).as_posix())
        except BaseException:
            if temporary.exists(): temporary.unlink()
            raise

    def apply(self, action, *, run_id=None, all_runs=False, confirm=None, reason='Not supplied.'):
        with workspace_lock(self.root):
            plan = self.plan(action, run_id=run_id, all_runs=all_runs)
            if confirm != plan['confirmation_token']: raise ValueError('Confirmation is missing or stale. Preview data plan and confirm that exact token.')
            transaction = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid4().hex[:8]
            journal = {'schema_version': 1, 'id': transaction, 'action': action, 'reason': reason,
                       'plan': plan, 'status': 'preparing', 'archives': [], 'removed': [], 'created_utc': utc()}
            path = 'data/actions/' + transaction + '.json'
            self.write(path, journal)
            try:
                if action == 'archive':
                    for rid, payload in plan['archive_payloads'].items():
                        journal['archives'].append(self.create_archive(rid, payload, transaction, reason))
                # All archives have been verified before the first removal, including archive-all.
                journal['status'] = 'cleaning'
                self.write(path, journal)
                return self.finish(transaction, confirm)
            except BaseException:
                if journal['status'] == 'preparing':
                    journal['status'] = 'failed_without_active_removal'
                    self.write(path, journal)
                raise

    def finish(self, transaction, confirm):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', transaction or ''): raise ValueError('Invalid transaction ID')
        with workspace_lock(self.root):
            path = 'data/actions/' + transaction + '.json'
            journal = self.read(path)
            if journal['id'] != transaction or journal['action'] != journal['plan']['action'] or self.token(journal['plan']) != journal['plan']['confirmation_token']:
                raise ValueError('Saved cleanup plan changed; preserve data and reconcile it')
            if confirm != journal['plan']['confirmation_token']: raise ValueError('Confirmation token differs from the saved cleanup plan')
            if journal['status'] == 'complete': return self.summary(journal)
            if journal['status'] != 'cleaning': raise ValueError('This action did not enter cleanup; no finish is needed')
            self.assert_decision_log()
            for p in files_under(self.root, 'runs'):
                if p.name == 'run.lock': raise ValueError('A run is locked; pending cleanup cannot continue')
            for archive in journal['archives']:
                actual = self.verify_archive(archive['path'])
                if actual['sha256'] != archive['sha256']: raise ValueError('Verified archive changed; remaining active data is preserved')
            planned = journal['plan']['files']
            for name in planned: self.assert_managed_target(name, journal['plan'])
            # Check all remaining bytes before removing any further file on a retry.
            for name, expected in planned.items():
                target = safe(self.root, name)
                if name in journal['removed']:
                    if target.exists(): raise ValueError('A removed path reappeared; preserved for review: ' + name)
                    continue
                if target.exists() and digest(target) != expected['sha256']:
                    raise ValueError('Cleanup input changed; preserve and reconcile: ' + name)
            try:
                # Keep state/request until last to keep interrupted pulls recognizable.
                order = sorted(planned, key=lambda name: (Path(name).name in ('state.json', 'request.json'), name))
                for name in order:
                    if name in journal['removed']: continue
                    target = safe(self.root, name)
                    self.assert_managed_target(name, journal['plan'])
                    if target.exists():
                        if digest(target) != planned[name]['sha256']: raise ValueError('Cleanup input changed: ' + name)
                        target.unlink()
                    journal['removed'].append(name)
                    self.write(path, journal)
                for rid in journal['plan']['run_ids']:
                    for scope in self.scopes(rid):
                        if files_under(self.root, scope): raise ValueError('New unplanned files appeared; preserved, cleanup remains pending')
                self.prune_empty(journal['plan'])
                self.repair_latest(journal['plan']['run_ids'])
                if not journal.get('decision_recorded'):
                    result = DecisionRecords(self.root, self.writer).add(
                        'Archive active pulls' if journal['action'] == 'archive' else 'Delete active pull data', journal['reason'],
                        actor='user', kind='data-management', before=', '.join(journal['plan']['run_ids']),
                        after=f"{len(journal['removed'])} managed files removed; {len(journal['archives'])} verified archives retained")
                    journal['decision_recorded'] = result['decision_id']
                journal['status'] = 'complete'
                journal['completed_utc'] = utc()
                self.write(path, journal)
                return self.summary(journal)
            except BaseException:
                # The durable journal identifies already removed files. Never report partial cleanup as complete.
                raise

    def assert_managed_target(self, name, plan):
        rel = PurePosixPath(name)
        allowed = any(name == scope or name.startswith(scope + '/') for rid in plan['run_ids'] for scope in self.scopes(rid))
        cache = len(rel.parts) == 4 and rel.parts[:2] == ('cache', 'captions') and re.fullmatch(r'[A-Za-z0-9_-]{11}', rel.parts[2])
        if not allowed and not cache: raise ValueError('Deletion target is outside the explicitly managed data')
        safe(self.root, name)

    def prune_empty(self, plan):
        parents = {str(PurePosixPath(name).parent) for name in plan['files']}
        stop = {'runs', 'cache', 'cache/captions', 'stages', '.'} | {f'stages/{n:02d}_{s}/output' for n, s in enumerate(self.stages, 1)}
        for name in sorted(parents, key=len, reverse=True):
            while name not in stop:
                directory = safe(self.root, name)
                if not directory.exists() or any(directory.iterdir()): break
                try:
                    directory.rmdir()
                except PermissionError:
                    # OneDrive can mark emptied Windows folders read-only. Change only
                    # that attribute on the validated empty managed folder; never ACLs.
                    directory = safe(self.root, name)
                    attributes = directory.stat()
                    if os.name != 'nt' or not (getattr(attributes, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_READONLY):
                        raise
                    if any(directory.iterdir()): raise
                    directory.chmod(attributes.st_mode | stat.S_IWRITE)
                    directory.rmdir()
                name = str(PurePosixPath(name).parent)

    def repair_latest(self, removed):
        pointer = safe(self.root, 'delivery/LATEST.json')
        if not pointer.exists() or self.read('delivery/LATEST.json').get('run_id') not in removed: return
        for row in reversed(self.active()):
            rel = f'stages/06_deliver/output/{row["run_id"]}'
            manifest = safe(self.root, rel + '/delivery.json')
            if row['status'] == 'complete' and manifest.exists():
                self.write('delivery/LATEST.json', {'run_id': row['run_id'], 'directory': rel, 'manifest_sha256': digest(manifest)})
                return
        pointer.unlink()

    def summary(self, journal):
        return {'status': journal['status'], 'transaction': journal['id'], 'action': journal['action'],
                'run_ids': journal['plan']['run_ids'], 'removed_files': len(journal['removed']),
                'archives': journal['archives'], 'confirmation_token': journal['plan']['confirmation_token']}
