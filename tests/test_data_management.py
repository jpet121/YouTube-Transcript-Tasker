"""Check CLI/launcher and disk outcomes with synthetic, temporary pull data."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import stat
import shutil
import subprocess
import sys
import unittest
from resource_fixtures import windows_read_lock
import test_tasker as fixtures

tasker = fixtures.tasker


class CorruptArchiveOnCleanup:
    """Persist writes and introduce one deliberate archive fault during cleanup."""
    def __init__(self, root, writer):
        self.root, self.writer = root, writer
        self.corruptions = 0

    def __call__(self, path, content):
        self.writer(path, content)
        if self.corruptions or Path(path).parent != self.root / 'data' / 'actions':
            return
        journal = json.loads(content)
        if journal['status'] == 'cleaning':
            from zipfile import ZipFile
            with ZipFile(self.root / journal['archives'][0]['path'], 'a') as archive:
                archive.writestr('UNPLANNED.txt', 'tampered')
            self.corruptions += 1


class DataManagementTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.FreshTaskerTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        (self.root / 'scripts').mkdir()
        for name in ('tasker.py', 'tasker_data.py', 'tasker_records.py'):
            shutil.copyfile(fixtures.FACTORY / 'scripts' / name, self.root / 'scripts' / name)

    def cli(self, *args, answers=None):
        command = [sys.executable, '-B', '-X', 'utf8']
        if answers is None:
            command += [str(self.root / 'scripts' / 'tasker.py')]
        else:
            # Real piped stdin exercises input(); main's documented interactive
            # argument selects the interactive lifecycle even without a console.
            bootstrap = """import sys
sys.path.insert(0, sys.argv.pop(1))
import tasker
try:
    raise SystemExit(tasker.main(sys.argv[1:], interactive=True))
except tasker.Blocked as exc:
    print('INCOMPLETE: ' + str(exc), file=sys.stderr)
    raise SystemExit(2)
except Exception as exc:
    print('ERROR: ' + str(exc), file=sys.stderr)
    raise SystemExit(1)
"""
            command += ['-c', bootstrap, str(self.root / 'scripts')]
        process = subprocess.run(command + list(args), input='\n'.join(answers or []) + '\n',
            cwd=self.root.parent, capture_output=True, text=True, encoding='utf-8', timeout=60)
        code, raw = process.returncode, process.stdout
        data = None
        for i, value in enumerate(raw):
            if value != '{': continue
            try:
                candidate, end = json.JSONDecoder().raw_decode(raw[i:])
                if not raw[i + end:].strip(): data = candidate; break
            except ValueError:
                pass
        return code, data, raw + process.stderr

    def test_run_correction_is_explained_without_touching_original_caption(self):
        run_id = self.fixture.finished()
        caption = tasker.artifact(self.root, run_id, 'collect', 'captions/video000001.json')
        original = caption.read_bytes()
        edit = tasker.run_directory(self.root, run_id) / 'edits/video000001.txt'
        tasker.text(edit, 'Corrected spelling.')
        code, data, raw = self.cli('decision', 'check', '--run-id', run_id)
        self.assertEqual(code, 0, raw)
        self.assertEqual([v['path'] for v in data['changes']], [edit.relative_to(self.root).as_posix()])
        code, data, raw = self.cli('decision', 'add', '--run-id', run_id, '--kind', 'correction',
            '--actor', 'user', '--what', 'Correct spelling', '--why', 'User provided the proper name',
            '--files', edit.relative_to(self.root).as_posix())
        self.assertEqual(code, 0, raw)
        ledger = (self.root / 'runs' / run_id / 'DECISIONS.md').read_text(encoding='utf-8')
        self.assertIn('User provided the proper name', ledger)
        self.assertIn('correction', ledger)
        self.assertFalse(self.cli('decision', 'check', '--run-id', run_id)[1]['changes'])
        self.assertEqual(caption.read_bytes(), original)

    def test_resume_warns_about_a_manually_changed_run_decision_log(self):
        run_id = self.fixture.finished()
        ledger = self.root / 'runs' / run_id / 'DECISIONS.md'
        with ledger.open('a', encoding='utf-8') as stream:
            stream.write('\nManual change awaiting review.\n')
        code, _, raw = self.cli('resume', '--run-id', run_id, '--offline')
        self.assertEqual(code, 0, raw)
        self.assertIn('Run decision log was manually changed', raw)
        self.assertTrue(self.cli('decision', 'check', '--run-id', run_id)[1]['ledger_changed_outside_recorder'])

    def test_archive_is_verified_and_contains_run_decisions_before_active_data_is_removed(self):
        from zipfile import ZipFile
        run_id = self.fixture.finished()
        original = tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt').read_bytes()
        code, plan, raw = self.cli('data', 'plan', '--action', 'archive', '--all')
        self.assertEqual(code, 0, raw)
        self.assertTrue(tasker.run_directory(self.root, run_id).exists())
        code, result, raw = self.cli('data', 'archive', '--all', '--confirm', plan['confirmation_token'],
            '--reason', 'Keep the completed pull before a fresh one')
        self.assertEqual(code, 0, raw)
        self.assertFalse(tasker.run_directory(self.root, run_id).exists())
        self.assertEqual(self.cli('data', 'list')[1]['active'], [])
        archive_path = self.root / result['archives'][0]['path']
        with ZipFile(archive_path) as z:
            self.assertEqual(z.read(f'stages/04_assemble/output/{run_id}/Combined transcripts.txt'), original)
            self.assertIn(f'runs/{run_id}/DECISIONS.md', z.namelist())
        self.assertTrue(self.cli('data', 'verify-archive', '--archive', result['archives'][0]['path'])[1]['ok'])

    @unittest.skipUnless(os.name == 'nt', 'Windows directory read-only attribute')
    def test_archive_prunes_empty_readonly_windows_directories(self):
        run_id = self.fixture.finished()
        directory = tasker.artifact(self.root, run_id, 'collect', 'captions/video000001.json').parent
        directory.chmod(stat.S_IREAD)
        self.addCleanup(lambda: directory.chmod(stat.S_IWRITE) if directory.exists() else None)
        code, plan, raw = self.cli('data', 'plan', '--action', 'archive', '--all')
        self.assertEqual(code, 0, raw)
        code, result, raw = self.cli('data', 'archive', '--all', '--confirm', plan['confirmation_token'])
        self.assertEqual(code, 0, raw)
        self.assertEqual(result['status'], 'complete')
        self.assertFalse(directory.exists())
        self.assertTrue(self.cli('data', 'verify-archive', '--archive', result['archives'][0]['path'])[1]['ok'])

    def test_new_pull_requires_an_explicit_choice_and_cancel_preserves_existing_data(self):
        run_id = self.fixture.finished()
        original = tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt').read_bytes()
        args = ['start', '--channel', self.fixture.catalog['channel'], '--all', '--catalog',
                str(self.fixture.catalog_path), '--offline', '--until', 'select']
        code, _, raw = self.cli(*args)
        self.assertEqual(code, 2, raw)
        self.assertEqual(len(tasker.pull_data(self.root).active()), 1)
        self.assertEqual(tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt').read_bytes(), original)
        self.assertEqual(self.cli(*args, answers=['0'])[0], 2)
        self.assertEqual(len(tasker.pull_data(self.root).active()), 1)
        self.assertEqual(self.cli(*args, '--existing-data', 'keep')[0], 0)
        self.assertEqual(len(tasker.pull_data(self.root).active()), 2)

    def test_pre_upgrade_receipts_still_verify_without_rewriting_them(self):
        all_videos = False
        import importlib.util
        import shutil
        fingerprint = '6e611df7adea992ca9c9eafb71125d08b3ad1000c4ed1df27be1504e1ca28c26'
        source = fixtures.FACTORY / 'references/implementations' / (fingerprint + '.py')
        target = self.root / 'references/implementations' / source.name
        target.parent.mkdir(parents=True)
        shutil.copyfile(source, target)
        spec = importlib.util.spec_from_file_location('previous_tasker', source)
        previous = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(previous)
        self.assertEqual(tasker.sha(source), fingerprint)
        self.fixture.cache('video000001', 'video000002', 'video000003')
        with redirect_stdout(io.StringIO()):
            run_id = previous.new_run(self.root, self.fixture.catalog['channel'],
                None if all_videos else "Stop 'here'", all_videos, False, self.fixture.catalog_path)
            previous.pipeline(self.root, run_id, offline=True)
        receipt = tasker.artifact(self.root, run_id, 'deliver', 'receipt.json')
        before = receipt.read_bytes()
        self.assertTrue(tasker.verification(self.root, run_id)['ok'])
        self.assertEqual(tasker.status(self.root, run_id)['status'], 'complete')
        self.assertEqual(receipt.read_bytes(), before)
        self.assertEqual([entry['id'] for entry in tasker.selection(self.root, run_id)['entries']],
                         ['video000001', 'video000002', 'video000003'] if all_videos else ['video000001', 'video000002'])

    def test_pre_upgrade_all_receipts_still_verify_without_rewriting_them(self):
        all_videos = True
        import importlib.util
        import shutil
        fingerprint = '6e611df7adea992ca9c9eafb71125d08b3ad1000c4ed1df27be1504e1ca28c26'
        source = fixtures.FACTORY / 'references/implementations' / (fingerprint + '.py')
        target = self.root / 'references/implementations' / source.name
        target.parent.mkdir(parents=True)
        shutil.copyfile(source, target)
        spec = importlib.util.spec_from_file_location('previous_tasker', source)
        previous = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(previous)
        self.assertEqual(tasker.sha(source), fingerprint)
        self.fixture.cache('video000001', 'video000002', 'video000003')
        with redirect_stdout(io.StringIO()):
            run_id = previous.new_run(self.root, self.fixture.catalog['channel'],
                None if all_videos else "Stop 'here'", all_videos, False, self.fixture.catalog_path)
            previous.pipeline(self.root, run_id, offline=True)
        receipt = tasker.artifact(self.root, run_id, 'deliver', 'receipt.json')
        before = receipt.read_bytes()
        self.assertTrue(tasker.verification(self.root, run_id)['ok'])
        self.assertEqual(tasker.status(self.root, run_id)['status'], 'complete')
        self.assertEqual(receipt.read_bytes(), before)
        self.assertEqual([entry['id'] for entry in tasker.selection(self.root, run_id)['entries']],
                         ['video000001', 'video000002', 'video000003'] if all_videos else ['video000001', 'video000002'])

    def confirmed(self, action, run_id=None):
        scope = ['--run-id', run_id] if run_id else ['--all']
        code, plan, raw = self.cli('data', 'plan', '--action', action, *scope)
        self.assertEqual(code, 0, raw)
        return scope, plan['confirmation_token']

    def test_delete_single_preserves_shared_cache_and_repoints_latest_to_kept_pull(self):
        first = self.fixture.finished()
        second = self.fixture.finished()
        scope, token = self.confirmed('delete', second)
        code, result, raw = self.cli('data', 'delete', *scope, '--confirm', token, '--reason', 'Remove duplicate pull')
        self.assertEqual(code, 0, raw)
        self.assertFalse((self.root / 'runs' / second).exists())
        self.assertTrue(tasker.verification(self.root, first)['ok'])
        self.assertEqual(tasker.read(self.root / 'delivery/LATEST.json')['run_id'], first)
        self.assertTrue(list((self.root / 'cache/captions/video000001').glob('*.json')))

    def test_delete_all_preserves_archives_configuration_program_and_decision_history(self):
        self.fixture.finished()
        scope, token = self.confirmed('archive')
        archive_result = self.cli('data', 'archive', *scope, '--confirm', token)[1]
        archive_path = self.root / archive_result['archives'][0]['path']
        archive_bytes = archive_path.read_bytes()
        self.fixture.finished()
        self.fixture.finished()
        program = self.root / 'scripts/user-tool.py'
        tasker.text(program, '# preserve program')
        config = (self.root / '_config/settings.json').read_bytes()
        scope, token = self.confirmed('delete')
        code, result, raw = self.cli('data', 'delete', *scope, '--confirm', token, '--reason', 'Clear both active pulls')
        self.assertEqual(code, 0, raw)
        self.assertEqual(len(result['run_ids']), 2)
        self.assertEqual(self.cli('data', 'list')[1]['active'], [])
        self.assertFalse(list((self.root / 'cache/captions').rglob('*.json')))
        self.assertFalse((self.root / 'delivery/LATEST.json').exists())
        self.assertEqual(program.read_text(), '# preserve program')
        self.assertEqual((self.root / '_config/settings.json').read_bytes(), config)
        self.assertEqual(archive_path.read_bytes(), archive_bytes)
        self.assertIn('Clear both active pulls', (self.root / 'DECISIONS.md').read_text(encoding='utf-8'))

    def test_missing_or_stale_confirmation_preserves_data(self):
        run_id = self.fixture.finished()
        scope, token = self.confirmed('delete')
        self.assertEqual(self.cli('data', 'delete', *scope)[0], 1)
        tasker.text(self.root / 'runs' / run_id / 'edits/new-note.txt', 'New user work')
        self.assertEqual(self.cli('data', 'delete', *scope, '--confirm', token)[0], 1)
        self.assertTrue((self.root / 'runs' / run_id / 'state.json').exists())
        self.assertEqual(self.cli('data', 'list')[1]['pending_cleanup'], [])

    def test_invalid_new_scope_is_rejected_before_confirmed_cleanup(self):
        run_id = self.fixture.finished()
        _, token = self.confirmed('delete')
        code, _, _ = self.cli('start', '--channel', 'https://evil.invalid/@Wrong', '--all',
            '--existing-data', 'delete-all', '--confirm', token)
        self.assertEqual(code, 1)
        self.assertTrue((self.root / 'runs' / run_id / 'state.json').exists())

    def test_multiple_pull_archive_all_and_new_start_are_one_explicit_operation(self):
        ids = [self.fixture.finished(), self.fixture.finished()]
        _, token = self.confirmed('archive')
        code, _, raw = self.cli('start', '--channel', self.fixture.catalog['channel'], '--all',
            '--catalog', str(self.fixture.catalog_path), '--offline', '--until', 'select',
            '--existing-data', 'archive', '--confirm', token)
        self.assertEqual(code, 0, raw)
        data = self.cli('data', 'list')[1]
        self.assertEqual(len(data['active']), 1)
        self.assertEqual(len(data['archives']), 2)
        self.assertTrue(all(not (self.root / 'runs' / rid).exists() for rid in ids))

    @unittest.skipUnless(os.name == 'nt', 'Actual Windows deletion lock')
    def test_interrupted_delete_remains_pending_and_can_finish(self):
        run_id = self.fixture.finished()
        scope, token = self.confirmed('delete')
        blocked = tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt')
        with windows_read_lock(blocked):
            code, _, _ = self.cli('data', 'delete', *scope, '--confirm', token)
        self.assertEqual(code, 1)
        pending = self.cli('data', 'list')[1]['pending_cleanup']
        self.assertEqual(len(pending), 1)
        self.assertTrue(blocked.exists())
        code, _, _ = self.cli('start', '--channel', self.fixture.catalog['channel'], '--all',
                              '--existing-data', 'keep', '--offline')
        self.assertEqual(code, 2)
        code, result, raw = self.cli('data', 'finish', '--transaction', pending[0]['transaction'], '--confirm', token)
        self.assertEqual(code, 0, raw)
        self.assertEqual(result['status'], 'complete')
        self.assertFalse((self.root / 'runs' / run_id).exists())
        self.assertEqual(self.cli('data', 'list')[1]['pending_cleanup'], [])

    def test_corrupt_archive_before_cleanup_never_removes_active_data(self):
        run_id = self.fixture.finished()
        original = tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt').read_bytes()
        scope, token = self.confirmed('archive')
        # Use PullData's existing writer interface to change the actual archive
        # after its creation and before finish's mandatory integrity recheck.
        writer = CorruptArchiveOnCleanup(self.root, tasker.write_bytes)
        manager = tasker.PullData(self.root, tasker.STAGES, writer)
        with self.assertRaisesRegex(ValueError, 'Archive file inventory changed'):
            manager.apply('archive', all_runs=True, confirm=token)
        self.assertEqual(writer.corruptions, 1)
        self.assertEqual(tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt').read_bytes(), original)
        self.assertTrue(tasker.verification(self.root, run_id)['ok'])

    @unittest.skipUnless(os.name == 'nt', 'Actual Windows deletion lock')
    def test_pending_delete_refuses_new_work_before_further_removal(self):
        self.check_pending_new_work('delete')

    @unittest.skipUnless(os.name == 'nt', 'Actual Windows deletion lock')
    def test_pending_archive_refuses_new_work_before_further_removal(self):
        self.check_pending_new_work('archive')

    def check_pending_new_work(self, action):
        self.fixture.catalog['videos'] = self.fixture.catalog['videos'][:1]
        self.fixture.catalog['streams'] = []
        tasker.write(self.fixture.catalog_path, self.fixture.catalog)
        self.fixture.cache('video000001')
        run_id = self.fixture.create(all_videos=True, live=False)
        self.fixture.pipeline(run_id, offline=True)
        scope, token = self.confirmed(action)
        blocked = tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt')
        with windows_read_lock(blocked):
            code, _, raw = self.cli('data', action, *scope, '--confirm', token)
        self.assertEqual(code, 1, raw)
        pending = self.cli('data', 'list')[1]['pending_cleanup'][0]['transaction']
        added = self.root / 'runs' / run_id / 'edits' / 'new-user-work.txt'
        tasker.text(added, 'New fictional work created while cleanup was interrupted.')
        before = {p.relative_to(self.root).as_posix(): tasker.sha(p)
                  for p in self.root.rglob('*') if p.is_file()}
        code, _, raw = self.cli('data', 'finish', '--transaction', pending, '--confirm', token)
        self.assertEqual(code, 1, raw)
        self.assertIn('unplanned', raw.casefold())
        after = {p.relative_to(self.root).as_posix(): tasker.sha(p)
                 for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(before, after, 'Conflict must be refused before any further removal or journal update')
        self.assertTrue((self.root / 'runs' / run_id / 'request.json').exists())
        self.assertTrue((self.root / 'runs' / run_id / 'state.json').exists())
        self.assertEqual(added.read_text(), 'New fictional work created while cleanup was interrupted.')
        # Reconcile only this explicitly invented fixture file, then finish the
        # unchanged original plan. No remaining data is silently added to scope.
        added.unlink()
        code, result, raw = self.cli('data', 'finish', '--transaction', pending, '--confirm', token)
        self.assertEqual(code, 0, raw)
        self.assertEqual(result['status'], 'complete')

    def test_archive_fault_writer_contract_persists_exact_bytes_without_cleanup_phase(self):
        writer = CorruptArchiveOnCleanup(self.root, tasker.write_bytes)
        destination = self.root / 'writer-contract.json'
        writer(destination, b'{"status": "preparing"}\n')
        self.assertEqual(destination.read_bytes(), b'{"status": "preparing"}\n')
        self.assertEqual(writer.corruptions, 0)

    def test_run_lock_and_workspace_lock_refuse_cleanup(self):
        run_id = self.fixture.finished()
        lock = self.root / 'runs' / run_id / 'run.lock'
        lock.write_text('existing process', encoding='utf-8')
        self.assertEqual(self.cli('data', 'plan', '--action', 'delete', '--all')[0], 1)
        lock.unlink()
        _, token = self.confirmed('delete')
        global_lock = self.root / '.pull-data.lock'
        global_lock.write_text('{}', encoding='utf-8')
        self.assertEqual(self.cli('data', 'delete', '--all', '--confirm', token)[0], 1)
        global_lock.unlink()
        self.assertTrue(tasker.verification(self.root, run_id)['ok'])

    def test_proposals_do_not_explain_changes_and_superseding_keeps_earlier_entries(self):
        run_id = self.fixture.finished()
        edit = self.root / 'runs' / run_id / 'edits/video000001.txt'
        tasker.text(edit, 'Updated wording')
        args = ['decision', 'add', '--run-id', run_id, '--what', 'Proposed edit', '--why', 'Review pending',
                '--files', edit.relative_to(self.root).as_posix()]
        result = self.cli(*args, '--status', 'proposed')[1]
        self.assertTrue(self.cli('decision', 'check', '--run-id', run_id)[1]['changes'])
        final = self.cli('decision', 'add', '--run-id', run_id, '--what', 'Accept corrected wording',
            '--why', 'User approved the corrected name', '--supersedes', result['decision_id'],
            '--files', edit.relative_to(self.root).as_posix())[1]
        ledger = self.cli('decision', 'show', '--run-id', run_id)[1]['text']
        self.assertIn(result['decision_id'], ledger)
        self.assertIn(final['decision_id'], ledger)
        self.assertFalse(self.cli('decision', 'check', '--run-id', run_id)[1]['changes'])

    def test_manual_log_changes_are_visible_and_need_explicit_reasoned_acknowledgment(self):
        self.assertEqual(self.cli('decision', 'add', '--what', 'Initial policy', '--why', 'User preference')[0], 0)
        ledger = self.root / 'DECISIONS.md'
        with ledger.open('a', encoding='utf-8') as stream: stream.write('\nReviewed manual note.\n')
        self.assertTrue(self.cli('decision', 'check')[1]['ledger_changed_outside_recorder'])
        self.assertEqual(self.cli('decision', 'add', '--what', 'Another decision')[0], 1)
        self.assertEqual(self.cli('decision', 'add', '--what', 'Acknowledge note', '--accept-log-change')[0], 1)
        self.assertEqual(self.cli('decision', 'add', '--kind', 'correction', '--what', 'Accept reviewed manual note',
            '--why', 'User added clarifying context', '--accept-log-change')[0], 0)
        self.assertIn('Reviewed manual note.', ledger.read_text(encoding='utf-8'))
        self.assertFalse(self.cli('decision', 'check')[1]['ledger_changed_outside_recorder'])

    def test_linked_run_data_cannot_delete_an_outside_file(self):
        import tempfile
        import os
        run_id = self.fixture.finished()
        with tempfile.TemporaryDirectory(prefix='tasker-outside-fixture-') as outside:
            sentinel = Path(outside) / 'keep.txt'
            sentinel.write_text('outside must survive', encoding='utf-8')
            link = self.root / 'runs' / run_id / 'external'
            if os.name == 'nt':
                import _winapi
                _winapi.CreateJunction(outside, str(link))
            else:
                link.symlink_to(outside, target_is_directory=True)
            try:
                self.assertEqual(self.cli('data', 'plan', '--action', 'delete', '--all')[0], 1)
                self.assertEqual(sentinel.read_text(), 'outside must survive')
            finally:
                if os.name == 'nt': link.rmdir()
                else: link.unlink()

    def test_restore_archive_in_an_isolated_tasker_still_verifies(self):
        from zipfile import ZipFile
        import tempfile
        import shutil
        run_id = self.fixture.finished()
        scope, token = self.confirmed('archive')
        result = self.cli('data', 'archive', *scope, '--confirm', token)[1]
        with tempfile.TemporaryDirectory(prefix='tasker-restored-fixture-') as name:
            restored = Path(name)
            shutil.copytree(self.root / 'references', restored / 'references')
            for n, stage in enumerate(tasker.STAGES, 1):
                target = restored / 'stages' / f'{n:02d}_{stage}'
                target.mkdir(parents=True)
                shutil.copyfile(self.root / 'stages' / target.name / 'CONTEXT.md', target / 'CONTEXT.md')
            with ZipFile(self.root / result['archives'][0]['path']) as z:
                # Archive was validated by the public command before this fixture-only extraction.
                z.extractall(restored)
            self.assertTrue(tasker.verification(restored, run_id)['ok'])

    def test_confirmed_delete_policy_can_start_a_fresh_pull(self):
        old = self.fixture.finished()
        _, token = self.confirmed('delete')
        code, _, raw = self.cli('start', '--channel', self.fixture.catalog['channel'], '--all',
            '--catalog', str(self.fixture.catalog_path), '--offline', '--until', 'select',
            '--existing-data', 'delete-all', '--confirm', token)
        self.assertEqual(code, 0, raw)
        self.assertFalse((self.root / 'runs' / old).exists())
        self.assertEqual(len(self.cli('data', 'list')[1]['active']), 1)

    def test_manual_workspace_log_edit_blocks_cleanup_before_any_removal(self):
        run_id = self.fixture.finished()
        self.cli('decision', 'add', '--what', 'Initial choice', '--why', 'User request')
        ledger = self.root / 'DECISIONS.md'
        with ledger.open('a', encoding='utf-8') as stream: stream.write('\nUnacknowledged manual note.\n')
        original = tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt').read_bytes()
        code, _, _ = self.cli('data', 'plan', '--action', 'delete', '--all')
        self.assertEqual(code, 1)
        self.assertEqual(tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt').read_bytes(), original)

    def test_status_shows_workspace_changes_without_treating_an_unrelated_note_as_explanation(self):
        run_id = self.fixture.finished()
        self.cli('decision', 'add', '--what', 'Initial settings', '--why', 'Record defaults')
        settings = self.root / '_config/settings.json'
        data = tasker.read(settings)
        data['request_delay_seconds'] = 12
        tasker.write(settings, data)
        self.cli('decision', 'add', '--what', 'Unrelated note', '--why', 'No settings rationale')
        report = self.cli('status', '--run-id', run_id)[1]
        self.assertEqual([c['path'] for c in report['workspace_decision_changes']['changes']], ['_config/settings.json'])


if __name__ == '__main__':
    unittest.main()
