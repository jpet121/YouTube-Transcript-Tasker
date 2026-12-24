"""Exercise portable two-file reading exports with isolated synthetic inputs."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

TEMPLATE = Path(os.environ.get('TASKER_EXPERIENCE_TEMPLATE', Path(__file__).resolve().parents[1] / '.tasker'))
PRESENTER = Path(os.environ.get('TASKER_EXPERIENCE_SOURCE', TEMPLATE / 'scripts/experience.py'))
NETWORK_GUARD = '''import sys
from pathlib import Path
def deny_network(event,args):
    if event.startswith('socket.'):
        with Path(__file__).with_name('network-attempts.txt').open('a') as stream:
            stream.write(event+'\\n')
        raise RuntimeError('Network forbidden in synthetic experience tests')
sys.addaudithook(deny_network)
'''


class ExperienceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='tasker-experience-test-')
        self.addCleanup(temporary.cleanup)
        self.temporary = Path(temporary.name).resolve()
        self.front = self.temporary / 'Tasker with spaces'
        self.engine = self.front / '.tasker'
        names = ['scripts/tasker.py', 'scripts/tasker_data.py', 'scripts/tasker_records.py',
                 '_config/settings.json', 'references/FORMATS.md']
        names.extend(str(p.relative_to(TEMPLATE)) for p in (TEMPLATE / 'stages').glob('*/CONTEXT.md'))
        for name in names:
            target = self.engine / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(TEMPLATE / name, target)
        shutil.copyfile(PRESENTER, self.engine / 'scripts/experience.py')
        config_path = self.engine / '_config/settings.json'
        config = json.loads(config_path.read_text(encoding='utf-8-sig'))
        config['request_delay_seconds'] = 0
        config_path.write_text(json.dumps(config), encoding='utf-8')
        self.ids = ['video000001', 'video000002']
        self.catalog = {'channel':'https://www.youtube.com/@ExperienceFixture',
                        'captured_utc':'2026-12-13T00:00:00+00:00', 'streams':[],
                        'videos':[{'id':value, 'title':'Fictional '+str(number), 'duration':120,
                                   'url':'https://www.youtube.com/watch?v='+value}
                                  for number,value in enumerate(self.ids, 1)]}
        self.catalog_path = self.engine / 'fictional-catalog.json'
        self.catalog_path.write_text(json.dumps(self.catalog), encoding='utf-8')
        (self.temporary / 'sitecustomize.py').write_text(NETWORK_GUARD, encoding='utf-8')
        self.env = dict(os.environ, PYTHONPATH=str(self.temporary), PYTHONDONTWRITEBYTECODE='1')

    def tearDown(self):
        attempts = self.temporary / 'network-attempts.txt'
        if getattr(self, 'guard_probe', False):
            self.assertIn('socket.', attempts.read_text())
        else:
            self.assertFalse(attempts.exists(), 'Offline test attempted network access')

    def cli(self, *args, front=None):
        root = self.front if front is None else front
        return subprocess.run([sys.executable, '-B', '-X', 'utf8',
            str(root / '.tasker/scripts/experience.py'), *args], cwd=root.parent, env=self.env,
            capture_output=True, text=True, encoding='utf-8', timeout=30)

    def core(self, *args, front=None):
        root = self.front if front is None else front
        return subprocess.run([sys.executable, '-B', '-X', 'utf8',
            str(root / '.tasker/scripts/tasker.py'), *args], cwd=root.parent, env=self.env,
            capture_output=True, text=True, encoding='utf-8', timeout=30)

    def collect(self, publish=True):
        for value in self.ids:
            caption = {'video_id':value, 'language':'English', 'language_code':'en', 'is_generated':False,
                       'source':'Synthetic experience fixture', 'segments':[
                           {'text':'Fictional original teaching for '+value+'. Preserve every useful word exactly.',
                            'start':0, 'duration':5},
                           {'text':'These final fictional words finish the lesson.', 'start':119, 'duration':1}]}
            raw = json.dumps(caption).encode('utf-8')
            path = self.engine / 'cache/captions' / value / (hashlib.sha256(raw).hexdigest()+'.json')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        command = self.cli if publish else self.core
        result = command('new', '--channel', self.catalog['channel'], '--all', '--catalog',
                         str(self.catalog_path), '--offline', '--existing-data', 'keep')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        return json.loads((self.engine / 'delivery/LATEST.json').read_text())['run_id']

    def delivery(self, run_id):
        return self.engine / 'stages/06_deliver/output' / run_id

    def faces(self):
        return sorted(p for p in (self.front / 'Collections').glob('*') if p.is_dir())

    @staticmethod
    def snapshot(root):
        return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob('*') if p.is_file()}

    def test_normal_collection_publishes_only_verified_text_and_report(self):
        run_id = self.collect()
        self.assertEqual(len(self.faces()), 1)
        folder = self.faces()[0]
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ['Collection report.csv', 'Transcripts.txt'])
        self.assertEqual((folder / 'Transcripts.txt').read_bytes(),
                         (self.delivery(run_id) / 'Combined transcripts.txt').read_bytes())
        self.assertEqual((folder / 'Collection report.csv').read_bytes(),
                         (self.delivery(run_id) / 'Collection report.csv').read_bytes())
        text = ' '.join((folder / 'Transcripts.txt').read_text(encoding='utf-8').split())
        self.assertLess(text.index('teaching for video000001'), text.index('teaching for video000002'))

    def test_explicit_run_publish_does_not_substitute_latest_run(self):
        first = self.collect(publish=False)
        second = self.collect(publish=False)
        result = self.cli('publish', '--run-id', first)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        ledger_path = self.engine / 'data/experience-exports.json'
        self.assertEqual(set(json.loads(ledger_path.read_text())['exports']), {first})
        result = self.cli('publish')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(set(json.loads(ledger_path.read_text())['exports']), {first, second})
        self.assertEqual(len(self.faces()), 2)

    def test_default_resume_publishes_the_resumed_older_run(self):
        first = self.collect(publish=False)
        self.collect(publish=False)
        result = self.core('stage', 'select', '--run-id', first, '--offline')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        result = self.cli('resume', '--offline')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        ledger = json.loads((self.engine / 'data/experience-exports.json').read_text())
        self.assertEqual(set(ledger['exports']), {first})
        self.assertEqual(len(self.faces()), 1)
        self.assertEqual((self.faces()[0] / 'Transcripts.txt').read_bytes(),
                         (self.delivery(first) / 'Combined transcripts.txt').read_bytes())

    def test_repeated_publish_is_idempotent(self):
        run_id = self.collect()
        before = self.snapshot(self.front)
        result = self.cli('publish', '--run-id', run_id)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.snapshot(self.front), before)

    def test_visible_user_edit_is_preserved_and_refused(self):
        run_id = self.collect()
        visible = self.faces()[0] / 'Transcripts.txt'
        visible.write_text('My private reading annotation.', encoding='utf-8')
        before = self.snapshot(self.front)
        result = self.cli('publish', '--run-id', run_id)
        self.assertNotEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(visible.read_text(), 'My private reading annotation.')
        self.assertEqual(self.snapshot(self.front), before)

    def test_unknown_existing_folder_is_not_adopted_or_overwritten(self):
        run_id = self.collect()
        ledger_path = self.engine / 'data/experience-exports.json'
        ledger = json.loads(ledger_path.read_text())
        ledger['exports'].pop(run_id)
        ledger['pending'] = None
        ledger_path.write_text(json.dumps(ledger), encoding='utf-8')
        before = self.snapshot(self.front)
        result = self.cli('publish', '--run-id', run_id)
        self.assertNotEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.snapshot(self.front), before)

    def test_preview_and_blocked_collection_create_no_reading_exports(self):
        args = ['new', '--channel', self.catalog['channel'], '--all', '--catalog',
                str(self.catalog_path), '--offline', '--until', 'select']
        result = self.cli(*args)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.faces(), [])
        result = self.cli('resume', '--offline')
        self.assertNotEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.faces(), [])

    def test_status_and_verification_stay_read_only(self):
        run_id = self.collect(publish=False)
        before = self.snapshot(self.front)
        for command in ('status', 'verify'):
            result = self.cli(command, '--run-id', run_id)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.snapshot(self.front), before)
        self.assertEqual(self.faces(), [])

    def test_tampered_delivered_csv_is_not_published(self):
        run_id = self.collect(publish=False)
        path = self.delivery(run_id) / 'Collection report.csv'
        path.write_bytes(path.read_bytes()+b'Unverified forged row\n')
        before = self.snapshot(self.front)
        result = self.cli('publish', '--run-id', run_id)
        self.assertNotEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.faces(), [])
        self.assertEqual(self.snapshot(self.front), before)

    def test_incomplete_state_does_not_publish_a_previous_delivery(self):
        run_id = self.collect(publish=False)
        path = self.engine / 'runs' / run_id / 'state.json'
        state = json.loads(path.read_text())
        state['status'] = 'partial'
        path.write_text(json.dumps(state), encoding='utf-8')
        result = self.cli('publish', '--run-id', run_id)
        self.assertNotEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.faces(), [])

    def test_collections_link_cannot_write_outside_the_front(self):
        self.collect(publish=False)
        outside = self.temporary / 'Outside'
        outside.mkdir()
        (outside / 'keep.txt').write_text('Preserve this file.', encoding='utf-8')
        link = self.front / 'Collections'
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError:
            if os.name != 'nt':
                self.skipTest('Directory linking unavailable')
            result = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(outside)],
                                    capture_output=True, text=True)
            if result.returncode:
                self.skipTest('Directory linking unavailable')
            self.addCleanup(link.rmdir)
        else:
            self.addCleanup(link.unlink)
        before = self.snapshot(outside)
        result = self.cli('publish')
        self.assertNotEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.snapshot(outside), before)

    def test_complete_folder_copy_keeps_relative_exports_and_verification(self):
        run_id = self.collect()
        moved = self.temporary / 'Copied to another location'
        shutil.copytree(self.front, moved)
        before = self.snapshot(moved)
        result = self.cli('publish', '--run-id', run_id, front=moved)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        result = self.core('verify', '--run-id', run_id, front=moved)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertTrue(json.loads(result.stdout)['ok'])
        self.assertEqual(self.snapshot(moved), before)

    def test_unsafe_run_id_is_refused_without_changes(self):
        before = self.snapshot(self.front)
        for value in ('../outside', '../.tasker', 'run/child'):
            with self.subTest(run_id=value):
                result = self.cli('publish', '--run-id', value)
                self.assertNotEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.snapshot(self.front), before)

    def test_recovery_finishes_a_recorded_rename_without_duplicate_folders(self):
        run_id = self.collect()
        ledger_path = self.engine / 'data/experience-exports.json'
        ledger = json.loads(ledger_path.read_text())
        record = ledger['exports'].pop(run_id)
        ledger['pending'] = {'run_id':run_id, 'folder':record['folder'], 'files':record['files'],
                             'staging':'data/experience-staging/'+'a'*32}
        ledger_path.write_text(json.dumps(ledger), encoding='utf-8')
        visible_before = self.snapshot(self.front / 'Collections')
        result = self.cli('publish', '--run-id', run_id)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.snapshot(self.front / 'Collections'), visible_before)
        self.assertEqual(len(self.faces()), 1)
        self.assertIn(run_id, json.loads(ledger_path.read_text())['exports'])
        self.assertFalse(json.loads(ledger_path.read_text()).get('pending'))

    def test_rebuilt_delivery_preserves_previous_reading_version(self):
        run_id = self.collect()
        previous = self.faces()[0] / 'Transcripts.txt'
        original = previous.read_bytes()
        override = self.engine / 'runs' / run_id / 'edits' / (self.ids[0]+'.txt')
        override.parent.mkdir(parents=True)
        override.write_text('Approved fictional corrected teaching.', encoding='utf-8')
        result = self.core('stage', 'assemble', '--run-id', run_id, '--offline')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        result = self.core('resume', '--run-id', run_id, '--offline')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        result = self.cli('publish', '--run-id', run_id)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(len(self.faces()), 2)
        self.assertEqual(previous.read_bytes(), original)
        self.assertTrue(any(b'Approved fictional corrected teaching.' in (p/'Transcripts.txt').read_bytes()
                            for p in self.faces()))

    def test_wrong_support_folder_name_is_refused(self):
        other = self.front / 'Other support'
        self.engine.rename(other)
        before = self.snapshot(self.front)
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(other/'scripts/experience.py'), 'publish'],
                                cwd=self.front, env=self.env, capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertNotEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.snapshot(self.front), before)

    def test_network_guard_blocks_a_real_socket_before_use(self):
        self.guard_probe = True
        result = subprocess.run([sys.executable, '-B', '-c', 'import socket;socket.socket()'],
                                env=self.env, capture_output=True, text=True, encoding='utf-8')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Network forbidden', result.stderr)


if __name__ == '__main__':
    unittest.main()
