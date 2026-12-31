import unittest
import csv
import json
import subprocess
import sys
from unittest.mock import patch

import test_desktop
import test_tasker

tasker = test_tasker.tasker


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.fx = test_tasker.FreshTaskerTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.root = self.fx.root

    def test_rejected_import_never_reaches_next_run(self):
        run = self.fx.finished()
        video = 'video000001'
        cache = self.root / 'cache/captions' / video
        before = set(cache.iterdir())
        other = self.root / 'other.json'
        tasker.write(other, test_tasker.caption(video, body='Rejected wording'))
        with self.assertRaisesRegex(ValueError, 'Original run caption differs'):
            tasker.import_caption(self.root, run, other)
        self.assertEqual(set(cache.iterdir()), before)
        fresh = self.fx.create()
        self.fx.pipeline(fresh, offline=True)
        self.assertNotIn('Rejected wording', tasker.artifact(
            self.root, fresh, 'deliver', 'Combined transcripts.txt').read_text(encoding='utf-8'))

    def test_gap_visible_in_verification_and_export_without_blocking(self):
        run = self.fx.finished()
        result = tasker.verification(self.root, run)
        self.assertTrue(result['ok'])
        self.assertEqual(result['caption_gaps']['video000001'], [[5, 119]])
        with tasker.artifact(self.root, run, 'deliver', 'Collection report.csv').open(
                encoding='utf-8-sig', newline='') as stream:
            self.assertIn('5-119', next(csv.DictReader(stream))['review_gaps_seconds'])

    def test_overlaps_and_inferred_browser_durations(self):
        data = test_tasker.caption('video000001')
        data['segments'][0]['duration'] = 119
        data['segments'].insert(1, dict(start=5, duration=1, text='Overlap'))
        self.assertEqual(tasker.caption_gaps(data), [])
        data['source'] = 'YouTube transcript panel'
        data['segments'][1]['duration'] = 114
        self.assertEqual(tasker.caption_gaps(data), [[5, 119]])

    def test_invalid_caption_records_failure_before_stopping(self):
        run = self.fx.create()
        data = test_tasker.caption('video000001')
        data['segments'][0]['start'] = 40
        with patch.object(tasker, 'network_caption', return_value=data):
            with self.assertRaisesRegex(ValueError, 'unexpectedly late'):
                self.fx.pipeline(run)
        report = tasker.read(tasker.artifact(self.root, run, 'collect', 'report.json'))
        self.assertEqual(report['entries'][0]['status'], 'failed')
        self.assertIn('unexpectedly late', report['entries'][0]['error'])

    def test_discovery_error_leaves_resumable_note(self):
        desktop = test_desktop.DesktopTests()
        desktop.setUp()
        self.addCleanup(desktop.doCleanups)
        code = """
import sys, types
sys.path.insert(0, sys.argv[1])
import desktop
class DownloadError(Exception): pass
class YoutubeDL:
    def __init__(self, options): pass
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def extract_info(self, *args, **kwargs): raise DownloadError('fixture discovery error')
sys.modules['yt_dlp'] = types.SimpleNamespace(YoutubeDL=YoutubeDL)
sys.modules['yt_dlp.utils'] = types.SimpleNamespace(DownloadError=DownloadError)
desktop.check_libraries = lambda: True
sys.exit(desktop.main(['new', '--keep-existing']))
"""
        result = subprocess.run([sys.executable, '-B', '-c', code, str(desktop.engine / 'scripts')],
                                env=desktop.fixture.env, text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 2, result.stderr)
        state = json.loads(next((desktop.engine/'runs').glob('*/state.json')).read_text(encoding='utf-8'))
        note = next((desktop.front/'Output').glob('Needs attention*.txt')).read_text(encoding='utf-8')
        self.assertIn(state['run_id'], note)
        self.assertIn('fixture discovery error', note)
        self.assertEqual(state['stages']['discover']['status'], 'blocked')
