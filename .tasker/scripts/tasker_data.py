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
from tasker_records import safe, files_under, digest, workspace_lock, utc, DecisionRecords, require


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
            if child.name == 'attempt-history' or not child.is_dir(): continue
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', child.name): raise ValueError('Invalid stored run directory')
            if not (child / 'request.json').exists() and not (child / 'state.json').exists(): continue
            rows.append(self.active_run(child.name))
        return sorted(rows, key=lambda row: (row['created_utc'], row['run_id']))

    def active_run(self, run_id):
        request = self.read(f'runs/{run_id}/request.json')
        state = self.read(f'runs/{run_id}/state.json')
        require(request.get('run_id') == run_id and state.get('run_id') == run_id,
                'Run identity differs from its directory')
        return {'run_id': run_id, 'channel': request['channel'], 'status': state['status'],
                'created_utc': request['created_utc']}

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

    def run_files(self, run_id):
        return [p for scope in self.scopes(run_id) for p in files_under(self.root, scope)]

    def caption_ids(self, run_id):
        ids = set()
        paths = self.run_files(run_id)
        for p in paths:
            caption = (p.parent.name, p.suffix) == ('captions', '.json')
            if caption and re.fullmatch(r'[A-Za-z0-9_-]{11}', p.stem): ids.add(p.stem)
            if p.name != 'selection.json': continue
            entries = self.read(p.relative_to(self.root)).get('entries', [])
            selected = {entry.get('id', '') for entry in entries}
            if any(not re.fullmatch(r'[A-Za-z0-9_-]{11}', video_id) for video_id in selected):
                raise ValueError('Invalid selected video ID')
            ids.update(selected)
        return ids

    def kept_caption_ids(self, active, selected):
        kept_ids = set()
        for row in active:
            if row['run_id'] not in selected: kept_ids |= self.caption_ids(row['run_id'])
        return kept_ids | self.historical_caption_ids()

    def historical_caption_ids(self):
        # Preserve historical cache references outside active deletion.
        kept_ids = set()
        for p in files_under(self.root, 'runs/attempt-history'):
            if (p.parent.name, p.suffix) == ('captions', '.json'): kept_ids.add(p.stem)
            if p.name != 'request.json': continue
            sources = (source for scope in self.scopes(p.parent.name)[1:]
                       for source in files_under(self.root, scope))
            kept_ids.update(source.stem for source in sources if source.parent.name == 'captions')
        return kept_ids

    def plan_files(self, selected, kept_ids):
        payloads = {}
        removal = []
        for rid in selected:
            run_files = self.run_files(rid)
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
        return payloads, removal

    def plan(self, action, *, run_id=None, all_runs=False):
        require(action in ('archive', 'delete'), 'Choose archive or delete')
        self.assert_idle()
        active = self.active()
        require(bool(run_id) != bool(all_runs), 'Choose --run-id or --all')
        selected = [row['run_id'] for row in active if all_runs or row['run_id'] == run_id]
        require(selected, 'No matching active pull')
        kept_ids = self.kept_caption_ids(active, selected)
        payloads, removal = self.plan_files(selected, kept_ids)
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
        manifest = self.archive_manifest(path)
        return {'ok': True, 'path': path.relative_to(self.root).as_posix(), 'sha256': digest(path),
                'run_id': manifest['run_id'], 'files': len(manifest['files'])}

    @staticmethod
    def archive_manifest(path):
        with ZipFile(path) as z:
            names = z.namelist()
            if len(names) != len(set(names)): raise ValueError('Archive contains duplicate paths')
            for name in names:
                rel = PurePosixPath(name)
                require(not (rel.is_absolute() or '..' in rel.parts or '\\' in name or ':' in name),
                        'Archive contains an unsafe path')
            manifest = json.loads(z.read('ARCHIVE_MANIFEST.json'))
            if set(names) != set(manifest['files']) | {'ARCHIVE_MANIFEST.json', 'ARCHIVE_README.txt'}:
                raise ValueError('Archive file inventory changed')
            PullData.verify_archive_payloads(z, manifest['files'])
            if z.testzip(): raise ValueError('Archive ZIP checksum failed')
        return manifest

    @staticmethod
    def verify_archive_payloads(archive, files):
        for name, expected in files.items():
            raw = archive.read(name)
            if hashlib.sha256(raw).hexdigest() != expected['sha256'] or len(raw) != expected['bytes']:
                raise ValueError('Archive fingerprint mismatch: ' + name)

    def write_archive(self, temporary, payload, manifest):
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

    def create_archive(self, rid, payload, transaction, reason):
        directory = safe(self.root, 'archives')
        directory.mkdir(exist_ok=True)
        final = directory / f'{transaction}-{rid}.zip'
        temporary = directory / (final.name + '.tmp')
        if final.exists() or temporary.exists(): raise ValueError('Archive destination already exists')
        manifest = {'schema_version': 1, 'run_id': rid, 'created_utc': utc(), 'reason': reason,
                    'files': payload, 'scope': 'Run data plus associated caption cache and a workspace-decision snapshot; not a program/runtime backup.'}
        try:
            self.write_archive(temporary, payload, manifest)
            # Verify every provisional byte before removing active data.
            self.archive_manifest(temporary)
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
                    self.create_planned_archives(journal)
                # All archives have been verified before the first removal, including archive-all.
                journal['status'] = 'cleaning'
                self.write(path, journal)
                return self.finish(transaction, confirm)
            except BaseException:
                if journal['status'] == 'preparing':
                    journal['status'] = 'failed_without_active_removal'
                    self.write(path, journal)
                raise

    def create_planned_archives(self, journal):
        for rid, payload in journal['plan']['archive_payloads'].items():
            archive = self.create_archive(rid, payload, journal['id'], journal['reason'])
            journal['archives'].append(archive)

    def finish(self, transaction: str, confirm: str | None) -> dict:
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', transaction or ''): raise ValueError('Invalid transaction ID')
        with workspace_lock(self.root):
            path = 'data/actions/' + transaction + '.json'
            journal = self.read(path)
            require(journal['id'] == transaction and journal['action'] == journal['plan']['action']
                    and self.token(journal['plan']) == journal['plan']['confirmation_token'],
                    'Saved cleanup plan changed; preserve data and reconcile it')
            if confirm != journal['plan']['confirmation_token']: raise ValueError('Confirmation token differs from the saved cleanup plan')
            if journal['status'] == 'complete':
                return {'status': journal['status'], 'transaction': journal['id'], 'action': journal['action'],
                        'run_ids': journal['plan']['run_ids'], 'removed_files': len(journal['removed']),
                        'archives': journal['archives'], 'confirmation_token': journal['plan']['confirmation_token']}
            if journal['status'] != 'cleaning': raise ValueError('This action did not enter cleanup; no finish is needed')
            self.assert_cleanup_scope(journal)
            self.assert_remaining_bytes(journal)
            return self.remove_planned(path, journal)

    def assert_cleanup_scope(self, journal, cleared=False):
        self.assert_decision_log()
        for p in files_under(self.root, 'runs'):
            if p.name == 'run.lock': raise ValueError('A run is locked; pending cleanup cannot continue')
        self.assert_archives_unchanged(journal['archives'])
        planned = journal['plan']['files']
        for name in planned: self.assert_managed_target(name, journal['plan'])
        self.assert_no_unplanned_files(journal['plan'], cleared)

    def assert_no_unplanned_files(self, plan, cleared):
        paths = (target for run_id in plan['run_ids'] for target in self.run_files(run_id))
        if any(cleared or target.relative_to(self.root).as_posix() not in plan['files'] for target in paths):
            raise ValueError('New unplanned files appeared; preserved, cleanup remains pending')

    def assert_archives_unchanged(self, archives):
        for archive in archives:
            actual = self.verify_archive(archive['path'])
            if actual['sha256'] != archive['sha256']:
                raise ValueError('Verified archive changed; remaining active data is preserved')

    def assert_remaining_bytes(self, journal):
        # Check every remaining byte before deleting anything on a retry.
        for name, expected in journal['plan']['files'].items():
            target = safe(self.root, name)
            if name in journal['removed']:
                if target.exists(): raise ValueError('A removed path reappeared; preserved for review: ' + name)
                continue
            if target.exists() and digest(target) != expected['sha256']:
                raise ValueError('Cleanup input changed; preserve and reconcile: ' + name)

    def remove_planned(self, path, journal):
        planned = journal['plan']['files']
        # Remove state/request last so interrupted pulls remain recognizable.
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
        # Recheck after removal: external writers need not honor the workspace lock.
        self.assert_cleanup_scope(journal, cleared=True)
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
        return {'status': journal['status'], 'transaction': journal['id'], 'action': journal['action'],
                'run_ids': journal['plan']['run_ids'], 'removed_files': len(journal['removed']),
                'archives': journal['archives'], 'confirmation_token': journal['plan']['confirmation_token']}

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
                self.remove_empty(directory, name)
                name = str(PurePosixPath(name).parent)

    def remove_empty(self, directory, name):
        try:
            directory.rmdir()
        except PermissionError:
            # OneDrive can mark empty folders read-only; adjust that attribute only.
            directory = safe(self.root, name)
            attributes = directory.stat()
            if os.name != 'nt': raise
            readonly = getattr(attributes, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_READONLY
            if not readonly: raise
            if any(directory.iterdir()): raise
            directory.chmod(attributes.st_mode | stat.S_IWRITE)
            directory.rmdir()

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

