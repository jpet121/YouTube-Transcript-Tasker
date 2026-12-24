"""Check synthetic captions in temporary, isolated workspaces."""
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from resource_fixtures import ContendedReplace, ScriptedCaptions, windows_read_lock

FACTORY = Path(__file__).resolve().parents[1] / '.tasker'
spec = importlib.util.spec_from_file_location('tasker', FACTORY / 'scripts' / 'tasker.py')
tasker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tasker)


def caption(video_id, duration=120, body='Original words remain intact: hyper-specific-and-unusually-long-token-' * 3):
    return {'video_id': video_id, 'language': 'English', 'language_code': 'en', 'is_generated': True,
            'source': 'synthetic test fixture', 'segments': [
                {'text': body, 'start': 0, 'duration': 5},
                {'text': 'The final words.', 'start': duration - 1, 'duration': 1}]}


class FreshTaskerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='youtube-tasker-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        for directory in ('_config', 'runs', 'cache/captions', 'delivery', 'references'):
            (self.root / directory).mkdir(parents=True)
        shutil.copyfile(FACTORY / '_config' / 'settings.json', self.root / '_config' / 'settings.json')
        config = tasker.read(self.root / '_config' / 'settings.json')
        config['request_delay_seconds'] = 0
        tasker.write(self.root / '_config' / 'settings.json', config)
        shutil.copyfile(FACTORY / 'references' / 'FORMATS.md', self.root / 'references' / 'FORMATS.md')
        for number, name in enumerate(tasker.STAGES, 1):
            stage = self.root / 'stages' / f'{number:02d}_{name}'
            (stage / 'output').mkdir(parents=True)
            shutil.copyfile(FACTORY / 'stages' / stage.name / 'CONTEXT.md', stage / 'CONTEXT.md')
        self.catalog = {'channel': 'https://www.youtube.com/@FreshFixture', 'captured_utc': tasker.now(),
                        'videos': [{'id': 'video000001', 'title': 'Newest', 'duration': 120},
                                   {'id': 'video000002', 'title': "Stop 'here'", 'duration': 120},
                                   {'id': 'video000003', 'title': 'Older', 'duration': 120}],
                        'streams': [{'id': 'replay00001', 'title': 'Replay', 'duration': 120, 'live_status': 'was_live'},
                                    {'id': 'live0000001', 'title': 'Still live', 'duration': 120, 'live_status': 'is_live'}]}
        for entry in self.catalog['videos'] + self.catalog['streams']:
            entry['url'] = 'https://www.youtube.com/watch?v=' + entry['id']
        self.catalog_path = self.root / 'fixture-catalog.json'
        tasker.write(self.catalog_path, self.catalog)
        self.output = io.StringIO()

    def create(self, boundary="Stop 'here'", all_videos=False, live=True):
        with redirect_stdout(self.output):
            return tasker.new_run(self.root, self.catalog['channel'], None if all_videos else boundary,
                                  all_videos, live, self.catalog_path)

    def cache(self, *ids):
        for video_id in ids:
            raw = json.dumps(caption(video_id)).encode()
            fingerprint = hashlib.sha256(raw).hexdigest()
            tasker.write_bytes(self.root / 'cache' / 'captions' / video_id / (fingerprint + '.json'), raw)

    def pipeline(self, run_id, **kwargs):
        with redirect_stdout(self.output):
            return tasker.pipeline(self.root, run_id, **kwargs)

    def finished(self):
        self.cache('video000001', 'video000002', 'replay00001')
        run_id = self.create()
        self.pipeline(run_id, offline=True)
        return run_id

    def test_empty_factory_and_required_scope(self):
        self.assertEqual(tasker.status(self.root)['status'], 'empty')
        with self.assertRaises(ValueError):
            tasker.new_run(self.root, self.catalog['channel'])
        self.assertFalse(list((self.root / 'runs').iterdir()))

    def test_equivalent_root_spelling_uses_one_canonical_workspace(self):
        self.cache('video000001','video000002','replay00001')
        run_id=self.create()
        alias=self.root/'..'/self.root.name
        with redirect_stdout(self.output):
            fixtures_state=tasker.pipeline(alias,run_id,offline=True)
        self.assertEqual(fixtures_state['status'],'complete')
        self.assertTrue(tasker.verification(alias,run_id)['ok'])

    def test_digest_preserves_path_and_string_contract(self):
        path = self.root / 'digest.txt'
        raw = b'A known independent hashing fixture.\n'
        path.write_bytes(raw)
        expected = hashlib.sha256(raw).hexdigest()
        self.assertEqual(tasker.sha(path), expected)
        self.assertEqual(tasker.sha(str(path)), expected)

    def test_atomic_write_retries_transient_locks_and_preserves_original_on_failure(self):
        target = self.root / 'manifest.json'
        target.write_bytes(b'original')
        transient = ContendedReplace(2)
        delays = []
        tasker.write_bytes(target, b'replacement', replace=transient, sleep=delays.append)
        self.assertEqual(target.read_bytes(), b'replacement')
        self.assertEqual(transient.calls, 3)
        self.assertEqual(delays, [.1, .2])
        blocked = ContendedReplace(8)
        delays.clear()
        with self.assertRaises(PermissionError):
            tasker.write_bytes(target, b'must not replace', replace=blocked, sleep=delays.append)
        self.assertEqual(blocked.calls, 8)
        self.assertEqual(len(delays), 7)
        self.assertEqual(target.read_bytes(), b'replacement')
        self.assertFalse(list(self.root.glob('*.tmp')))

    def test_replacement_fault_adapter_contract_delegates_actual_atomic_replace(self):
        source, target = self.root / 'source', self.root / 'destination'
        source.write_bytes(b'new bytes')
        target.write_bytes(b'old bytes')
        replacement = ContendedReplace(1)
        with self.assertRaises(PermissionError):
            replacement(source, target)
        self.assertEqual(source.read_bytes(), b'new bytes')
        self.assertEqual(target.read_bytes(), b'old bytes')
        replacement(source, target)
        self.assertFalse(source.exists())
        self.assertEqual(target.read_bytes(), b'new bytes')

    @unittest.skipUnless(sys.platform == 'win32', 'Actual Windows sharing violation')
    def test_atomic_write_real_windows_lock_preserves_original_and_cleans_temp(self):
        target = self.root / 'locked.json'
        target.write_bytes(b'original')
        with windows_read_lock(target):
            with self.assertRaises(PermissionError):
                tasker.write_bytes(target, b'replacement')
            self.assertEqual(target.read_bytes(), b'original')
            self.assertFalse(list(self.root.glob('*.tmp')))
        tasker.write_bytes(target, b'replacement')
        self.assertEqual(target.read_bytes(), b'replacement')

    def test_scripted_caption_adapter_contract_matches_saved_caption_interface(self):
        entry = self.catalog['videos'][0]
        data = caption(entry['id'])
        provider = ScriptedCaptions(data, PermissionError('fixture failure'))
        self.assertIs(provider(entry, {'languages': ['en']}), data)
        self.assertIs(tasker.validate_caption(data, entry, ['en']), data)
        self.assertEqual(data['segments'][0]['text'], caption(entry['id'])['segments'][0]['text'])
        with self.assertRaisesRegex(PermissionError, 'fixture failure'):
            provider(entry, {'languages': ['en']})
        self.assertEqual(provider.calls, [('video000001', ('en',)), ('video000001', ('en',))])

    def test_range_is_inclusive_and_live_is_explicit(self):
        run_id = self.finished()
        entries = tasker.selection(self.root, run_id)
        self.assertEqual([e['id'] for e in entries['entries']], ['video000001', 'video000002', 'replay00001'])
        self.assertEqual(entries['excluded_streams'][0]['id'], 'live0000001')
        report = tasker.verification(self.root, run_id)
        self.assertEqual((report['selected'], report['videos'], report['live_replays']), (3, 2, 1))
        self.assertEqual(tasker.status(self.root, run_id)['status'], 'complete')
        individual = tasker.artifact(self.root, run_id, 'assemble', 'individual/video000001.txt').read_text(encoding='utf-8')
        self.assertEqual(' '.join(individual.split('\n\n', 1)[1].split()),
                         ' '.join(' '.join(s['text'].split()) for s in caption('video000001')['segments']))
        delivery = tasker.read(tasker.artifact(self.root, run_id, 'deliver', 'delivery.json'))
        for filename, digest in delivery['files'].items():
            self.assertEqual(tasker.sha(tasker.artifact(self.root, run_id, 'deliver', filename)), digest)

    def test_absent_and_ambiguous_boundary_fetch_nothing(self):
        for boundary, ambiguous in [('Absent title', False), ('Newest', True)]:
            if ambiguous:
                self.catalog['videos'].append(dict(self.catalog['videos'][0], id='extra000001',
                    url='https://www.youtube.com/watch?v=extra000001'))
                tasker.write(self.catalog_path, self.catalog)
            network = ScriptedCaptions()
            # Invalid saved scope may be rejected at new-run validation itself.
            before = set((self.root / 'runs').iterdir())
            with self.assertRaises(ValueError):
                run_id = self.create(boundary=boundary)
                self.pipeline(run_id, caption_fetcher=network)
            self.assertEqual(network.calls, [])
            for created in set((self.root / 'runs').iterdir()) - before:
                self.assertFalse(tasker.stage_directory(self.root, created.name, 'collect').exists())

    def test_all_videos_and_deduplication(self):
        self.catalog['videos'].insert(1, dict(self.catalog['videos'][0]))
        tasker.write(self.catalog_path, self.catalog)
        self.cache('video000001', 'video000002', 'video000003')
        run_id = self.create(all_videos=True, live=False)
        self.pipeline(run_id, offline=True)
        self.assertEqual(tasker.verification(self.root, run_id)['selected'], 3)

    def test_new_runs_are_isolated_and_resume_is_idempotent(self):
        first = self.finished()
        path = tasker.artifact(self.root, first, 'assemble', 'Combined transcripts.txt')
        original_hash = tasker.sha(path)
        network = ScriptedCaptions()
        self.pipeline(first, offline=True, caption_fetcher=network)
        second = self.create()
        self.pipeline(second, offline=True, caption_fetcher=network)
        self.assertEqual(network.calls, [])
        self.assertNotEqual(first, second)
        self.assertEqual(tasker.sha(path), original_hash)
        self.assertEqual(tasker.verification(self.root, first)['selected'], 3)
        self.assertEqual(tasker.read(self.root / 'delivery' / 'LATEST.json')['run_id'], second)
        manifest = tasker.read(tasker.artifact(self.root, first, 'collect', 'caption-manifest.json'))
        for video_id, record in manifest.items():
            original = tasker.artifact(self.root, first, 'collect', f'captions/{video_id}.json')
            self.assertEqual(tasker.sha(original), record['sha256'])

    def test_missing_offline_captions_are_incomplete(self):
        run_id = self.create()
        network = ScriptedCaptions()
        with self.assertRaises(tasker.Blocked):
            self.pipeline(run_id, offline=True, caption_fetcher=network)
        self.assertEqual(network.calls, [])
        self.assertEqual(tasker.state(self.root, run_id)['status'], 'blocked')
        self.assertFalse(tasker.artifact(self.root, run_id, 'deliver', 'delivery.json').exists())

    def test_rate_limit_saves_progress_and_browser_import_resumes(self):
        run_id = self.create(all_videos=True, live=False)
        class IpBlocked(Exception):
            pass
        network = ScriptedCaptions(caption('video000001'), IpBlocked('test block'))
        with self.assertRaises(tasker.Blocked):
            self.pipeline(run_id, caption_fetcher=network)
        self.assertEqual(len(network.calls), 2)
        self.assertTrue(tasker.artifact(self.root, run_id, 'collect', 'captions/video000001.json').exists())
        report = tasker.read(tasker.artifact(self.root, run_id, 'collect', 'report.json'))
        self.assertEqual(report['completed'], 1)
        for video_id in ('video000002', 'video000003'):
            path = self.root / (video_id + '.json')
            tasker.write(path, caption(video_id))
            tasker.import_caption(self.root, run_id, path)
        network = ScriptedCaptions()
        self.pipeline(run_id, offline=True, caption_fetcher=network)
        self.assertEqual(network.calls, [])
        self.assertEqual(tasker.status(self.root, run_id)['status'], 'complete')
        # The same cooldown also applies to a different fresh run on this workspace.
        self.catalog['videos'] = [{'id': 'extra000001', 'title': 'Uncached', 'duration': 120,
                                  'url': 'https://www.youtube.com/watch?v=extra000001'}]
        tasker.write(self.catalog_path, self.catalog)
        other = self.create(all_videos=True, live=False)
        network = ScriptedCaptions()
        with self.assertRaises(tasker.Blocked):
            self.pipeline(other, caption_fetcher=network)
        self.assertEqual(network.calls, [])

    def test_browser_import_rejects_wrong_video_language_and_truncation(self):
        run_id = self.create(live=False)
        self.pipeline(run_id, offline=True, until='select')
        bad = [caption('older000001'), dict(caption('video000001'), language_code='fr'), caption('video000001', duration=10)]
        # The test selection declares a 120-second video: early end at 9 seconds is truncated.
        for number, data in enumerate(bad):
            path = self.root / f'bad-{number}.json'
            tasker.write(path, data)
            with self.assertRaises(ValueError):
                tasker.import_caption(self.root, run_id, path)

    def test_changed_outputs_receipts_and_cache_are_detected(self):
        run_id = self.finished()
        combined = tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt')
        combined.write_text(combined.read_text(encoding='utf-8') + 'Unrecorded change', encoding='utf-8')
        with self.assertRaises(ValueError):
            tasker.verification(self.root, run_id)
        self.assertEqual(tasker.status(self.root, run_id)['status'], 'integrity_changed')
        receipt = tasker.artifact(self.root, run_id, 'discover', 'receipt.json')
        payload = tasker.read(receipt)
        payload['completed_utc'] = 'changed'
        tasker.write(receipt, payload)
        with self.assertRaisesRegex(ValueError, 'receipt changed'):
            tasker.check_receipt(self.root, run_id, 'discover')
        cached = next((self.root / 'cache' / 'captions' / 'video000001').glob('*.json'))
        cached.write_text('{}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'cache changed'):
            tasker.cache_path(self.root, {'id': 'video000001'})

    def test_explicit_text_override_preserves_source_and_invalidates_later_stages(self):
        run_id = self.finished()
        source = tasker.artifact(self.root, run_id, 'collect', 'captions/video000001.json')
        original_hash = tasker.sha(source)
        tasker.text(tasker.run_directory(self.root, run_id) / 'edits' / 'video000001.txt', 'My reviewed wording.')
        with self.assertRaisesRegex(ValueError, 'input changed'):
            self.pipeline(run_id, offline=True)
        with redirect_stdout(self.output):
            tasker.rerun_stage(self.root, run_id, 'assemble', offline=True)
        self.assertEqual(tasker.state(self.root, run_id)['stages']['deliver']['status'], 'stale')
        self.assertTrue(list((tasker.run_directory(self.root, run_id) / 'history').glob('*/assemble')))
        self.pipeline(run_id, offline=True)
        self.assertEqual(tasker.sha(source), original_hash)
        combined = tasker.artifact(self.root, run_id, 'assemble', 'Combined transcripts.txt').read_text(encoding='utf-8')
        self.assertIn('My reviewed wording.', combined)
        self.assertIn('Human text override', combined)

    def test_run_lock_and_scope_validation(self):
        run_id = self.create()
        with tasker.locked(self.root, run_id):
            with self.assertRaisesRegex(ValueError, 'locked'):
                self.pipeline(run_id, offline=True)
        with self.assertRaises(ValueError):
            tasker.run_directory(self.root, '../outside')
        with self.assertRaises(ValueError):
            tasker.new_run(self.root, 'https://evil.example/@Channel', all_videos=True)
        with self.assertRaises(ValueError):
            tasker.new_run(self.root, 'https://www.youtube.com/@Different', all_videos=True, catalog=self.catalog_path)

    def test_contract_edits_require_explicit_rerun(self):
        run_id = self.finished()
        contract = self.root / 'stages' / '04_assemble' / 'CONTEXT.md'
        contract.write_text(contract.read_text(encoding='utf-8') + '\nChanged instruction.\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'input changed'):
            self.pipeline(run_id, offline=True)
        with redirect_stdout(self.output):
            tasker.rerun_stage(self.root, run_id, 'assemble', offline=True)
        self.pipeline(run_id, offline=True)
        self.assertEqual(tasker.status(self.root, run_id)['status'], 'complete')

    def test_cli_can_start_and_verify_an_isolated_run_from_another_directory(self):
        verb = 'start'
        (self.root / 'scripts').mkdir()
        shutil.copyfile(FACTORY / 'scripts' / 'tasker.py', self.root / 'scripts' / 'tasker.py')
        for name in ('tasker_records.py', 'tasker_data.py'):
            shutil.copyfile(FACTORY / 'scripts' / name, self.root / 'scripts' / name)
        self.cache('video000001', 'video000002')
        command = [sys.executable, '-B', '-X', 'utf8', str(self.root / 'scripts' / 'tasker.py')]
        start = subprocess.run(command + [verb, '--channel', self.catalog['channel'], '--through-title', "Stop 'here'",
                                         '--catalog', str(self.catalog_path), '--offline'], cwd=self.root.parent,
                               capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(start.returncode, 0, start.stderr)
        run_id = tasker.latest(self.root)
        verified = subprocess.run(command + ['verify', '--run-id', run_id], cwd=self.root.parent,
                                  capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertTrue(json.loads(verified.stdout)['ok'])

    def test_new_cli_collects_and_verifies_through_all_six_stages(self):
        verb = 'new'
        (self.root / 'scripts').mkdir()
        shutil.copyfile(FACTORY / 'scripts' / 'tasker.py', self.root / 'scripts' / 'tasker.py')
        for name in ('tasker_records.py', 'tasker_data.py'):
            shutil.copyfile(FACTORY / 'scripts' / name, self.root / 'scripts' / name)
        self.cache('video000001', 'video000002')
        command = [sys.executable, '-B', '-X', 'utf8', str(self.root / 'scripts' / 'tasker.py')]
        start = subprocess.run(command + [verb, '--channel', self.catalog['channel'], '--through-title', "Stop 'here'",
                                         '--catalog', str(self.catalog_path), '--offline'], cwd=self.root.parent,
                               capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(start.returncode, 0, start.stderr)
        run_id = tasker.latest(self.root)
        verified = subprocess.run(command + ['verify', '--run-id', run_id], cwd=self.root.parent,
                                  capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertTrue(json.loads(verified.stdout)['ok'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
