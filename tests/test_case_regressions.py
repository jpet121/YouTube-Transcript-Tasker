"""Check source-derived behavior through real CLI calls and files.

Use fictional data and prohibit network access.
"""
import hashlib
import csv
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

PRODUCT = Path(__file__).resolve().parents[1] / '.tasker'
spec = importlib.util.spec_from_file_location('case_tasker', PRODUCT / 'scripts/tasker.py')
tasker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tasker)


NETWORK_GUARD = """import sys
from pathlib import Path
def deny_network(event, args):
    if event.startswith('socket.'):
        with Path(__file__).with_name('network-attempts.txt').open('a') as out:
            out.write(event + '\\n')
        raise RuntimeError('Network forbidden in fictional offline regression')
sys.addaudithook(deny_network)
"""


class CaseRegressions(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='tasker-source-case-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / 'Tasker with spaces'
        for directory in ('scripts', '_config', 'references', 'runs', 'delivery', 'cache/captions'):
            (self.root / directory).mkdir(parents=True, exist_ok=True)
        for source in (PRODUCT / 'scripts').glob('*'):
            if source.is_file():
                shutil.copyfile(source, self.root / 'scripts' / source.name)
        for name in ('Run Tasker.cmd', 'Run Tasker.sh'):
            shutil.copyfile(PRODUCT / name, self.root / name)
        shutil.copyfile(PRODUCT / '_config/settings.json', self.root / '_config/settings.json')
        shutil.copyfile(PRODUCT / 'references/FORMATS.md', self.root / 'references/FORMATS.md')
        for stage in (PRODUCT / 'stages').glob('*/CONTEXT.md'):
            target = self.root / 'stages' / stage.parent.name
            target.mkdir(parents=True)
            shutil.copyfile(stage, target / stage.name)
        self.titles = ['A newest outside range', 'B requested beginning', 'C middle',
                       "D requested end with 'quotes' and a long title", 'E older outside range']
        self.ids = ['video000001', 'video000002', 'video000003', 'video000004', 'video000005']
        self.catalog = {'channel': 'https://www.youtube.com/@OfflineSourceCase',
                        'captured_utc': '2026-12-13T00:00:00+00:00',
                        'videos': [{'id': video_id, 'title': title, 'duration': 120,
                                    'url': 'https://www.youtube.com/watch?v=' + video_id}
                                   for video_id, title in zip(self.ids, self.titles)], 'streams': []}
        self.catalog_path = self.root / 'fictional-catalog.json'
        self.save_catalog()
        # This process guard observes attempted sockets and refuses them. It is not
        # a simulated service or a replacement for actual browser/network evidence.
        guard = self.root / 'sitecustomize.py'
        guard.write_text(NETWORK_GUARD, encoding='utf-8')
        self.env = dict(os.environ, PYTHONPATH=str(self.root), PYTHONDONTWRITEBYTECODE='1')
        self.command = [sys.executable, '-B', '-X', 'utf8', str(self.root / 'scripts/tasker.py')]

    def tearDown(self):
        attempts = self.root / 'network-attempts.txt'
        if getattr(self, 'guard_probe', False):
            self.assertIn('socket.', attempts.read_text())
        else:
            self.assertFalse(attempts.exists(), 'Product attempted network in an offline case')

    def snapshot(self, root=None):
        root = self.root if root is None else root
        return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob('*') if p.is_file()}

    def save_catalog(self):
        self.catalog_path.write_text(json.dumps(self.catalog), encoding='utf-8')

    def cli(self, *args, answers=None):
        return subprocess.run(self.command + list(args), cwd=self.root.parent, env=self.env,
                              input=answers, capture_output=True, text=True, encoding='utf-8', timeout=20)

    def fresh(self, *scope, until='select'):
        return self.cli('new', '--channel', self.catalog['channel'], *scope,
                        '--catalog', str(self.catalog_path), '--offline', '--until', until,
                        '--existing-data', 'keep')

    def chosen(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        run_id = re.search(r'^New run: (\S+)$', result.stdout, re.MULTILINE).group(1)
        path = self.root / 'stages/02_select/output' / run_id / 'selection.json'
        return run_id, json.loads(path.read_text(encoding='utf-8'))['entries']

    def test_bounded_range_does_not_include_newer_video(self):
        request = {'all_videos': False, 'from_title': self.titles[1],
                   'through_title': self.titles[3], 'include_live': False}
        actual = tasker.selected(self.catalog, request)
        self.assertEqual([entry['id'] for entry in actual['entries']], self.ids[1:4])

    def test_bounded_range_available_through_normal_cli(self):
        result = self.fresh('--from-title', self.titles[1], '--through-title', self.titles[3])
        _, entries = self.chosen(result)
        self.assertEqual([entry['id'] for entry in entries], self.ids[1:4])

    def test_exact_named_ids_keep_user_order_through_normal_cli(self):
        wanted = [self.ids[1], self.ids[3], self.ids[4]]
        args = [value for video_id in wanted for value in ('--video-id', video_id)]
        _, entries = self.chosen(self.fresh(*args))
        self.assertEqual([entry['id'] for entry in entries], wanted)

    def test_selected_titles_precede_collect_in_normal_output(self):
        result = self.fresh('--through-title', self.titles[3], until='collect')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        collect_position = result.stdout.index('Running collect')
        for title in self.titles[:4]:
            self.assertIn(title, result.stdout[:collect_position])
        self.assertNotIn(self.titles[4], result.stdout[:collect_position])
        self.assertRegex(result.stdout[:collect_position], r'Selected 4\b')

    def test_shorts_are_not_selected_from_catalog(self):
        self.catalog['videos'].insert(0, {'id': 'short000001', 'title': 'Fictional Short',
            'duration': 45, 'url': 'https://www.youtube.com/shorts/short000001', 'is_short': True})
        actual = tasker.selected(self.catalog, {'all_videos': True, 'through_title': None,
                                              'include_live': False})
        self.assertEqual([entry['id'] for entry in actual['entries']], self.ids)

    def test_required_catalog_fields_are_validated_before_creating_run(self):
        variants = {defect: json.loads(json.dumps(self.catalog))
                    for defect in ('timestamp', 'url', 'wrong-url', 'boolean-duration')}
        variants['timestamp'].pop('captured_utc')
        variants['url']['videos'][0].pop('url')
        variants['wrong-url']['videos'][0]['url'] = 'https://www.youtube.com/watch?v=other000001'
        variants['boolean-duration']['videos'][0]['duration'] = True
        for defect, bad in variants.items():
            with self.subTest(defect=defect):
                self.catalog_path.write_text(json.dumps(bad), encoding='utf-8')
                result = self.fresh('--all')
                self.assertEqual(result.returncode, 1, defect + ': ' + result.stdout + result.stderr)
                self.assertEqual(list((self.root / 'runs').iterdir()), [])

    def test_network_guard_refuses_socket_before_use(self):
        self.guard_probe = True
        result = subprocess.run([sys.executable, '-B', '-c', 'import socket; socket.socket()'],
                                env=self.env, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Network forbidden', result.stderr)

    def test_explicit_snapshot_scope_is_readable_in_combined_document(self):
        self.catalog['videos'] = self.catalog['videos'][:1]
        self.save_catalog()
        video_id = self.ids[0]
        source = {'video_id': video_id, 'language': 'English', 'language_code': 'en',
                  'is_generated': False, 'source': 'Fictional offline source',
                  'segments': [{'text': 'Fictional first words.', 'start': 0, 'duration': 1},
                               {'text': 'Fictional final words.', 'start': 119, 'duration': 1}]}
        raw = json.dumps(source).encode('utf-8')
        cache = self.root / 'cache/captions' / video_id
        cache.mkdir()
        (cache / (hashlib.sha256(raw).hexdigest() + '.json')).write_bytes(raw)
        run_id, _ = self.chosen(self.fresh('--all', until='deliver'))
        combined = (self.root / 'stages/04_assemble/output' / run_id / 'Combined transcripts.txt').read_text(encoding='utf-8')
        scope = next(line for line in combined.splitlines() if line.startswith('Selection:'))
        self.assertRegex(scope.casefold(), r'snapshot|catalog')

    def test_invalid_cli_syntax_keeps_public_usage_exit_code(self):
        result = self.cli('not-a-tasker-command')
        # Preserve the existing public argparse usage-error status.
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('invalid choice', result.stderr.casefold())

    def test_checkpoint_records_case_budget_without_rewriting_default(self):
        command = [sys.executable, '-B', str(self.root / 'scripts/checkpoint.py'),
                   '--name', 'fictional-case', '--completed', 'Fixture only', '--next', 'Continue fixture',
                   '--max-combined-tokens', '200000']
        result = subprocess.run(command, env=self.env, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        latest = json.loads((self.root / 'build/checkpoints/LATEST.json').read_text())
        receipt = json.loads((self.root / 'build/checkpoints' / latest['file']).read_text())
        self.assertEqual(receipt['requested_max_combined_tokens_per_pass'], 200000)
        self.assertIsNone(receipt['measured_tokens'])

    def test_named_selection_uses_requested_order_not_catalog_order(self):
        wanted = [self.ids[4], self.ids[1], self.ids[3]]
        args = [value for video_id in wanted for value in ('--video-id', video_id)]
        _, entries = self.chosen(self.fresh(*args))
        self.assertEqual([entry['id'] for entry in entries], wanted)

    def test_invalid_scope_types_and_ambiguous_endpoints_refuse(self):
        base = {'all_videos': True, 'include_live': False}
        for field, value in [('video_ids', False), ('video_ids', ''), ('include_live', 'yes')]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                tasker.selected(self.catalog, dict(base, **{field: value}))
        for first, last in [(self.titles[3], self.titles[1]), ('Missing', self.titles[3]),
                            (self.titles[1], 'Missing')]:
            result = self.fresh('--from-title', first, '--through-title', last)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.catalog['videos'].append(dict(self.catalog['videos'][1]))
        self.save_catalog()
        self.assertEqual(self.fresh('--from-title', self.titles[1], '--through-title', self.titles[3]).returncode, 1)
        self.assertEqual(list((self.root / 'runs').iterdir()), [])

    def test_valid_single_endpoint_newest_all_and_channel_tab_neighbors(self):
        for args, wanted in [(('--from-title', self.titles[2], '--through-title', self.titles[2]), self.ids[2:3]),
                             (('--through-title', self.titles[1]), self.ids[:2]),
                             (('--all',), self.ids)]:
            _, entries = self.chosen(self.fresh(*args))
            self.assertEqual([entry['id'] for entry in entries], wanted)
        result = self.cli('new', '--channel', self.catalog['channel'] + '/videos', '--all',
                          '--catalog', str(self.catalog_path), '--offline', '--until', 'select', '--existing-data', 'keep')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unknown_duplicate_named_ids_refuse_before_run(self):
        for ids in [(self.ids[0], self.ids[0]), ('absent00001',)]:
            args = [value for video_id in ids for value in ('--video-id', video_id)]
            result = self.fresh(*args)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(list((self.root / 'runs').iterdir()), [])

    def test_human_review_can_stop_before_captions_then_explicitly_resume(self):
        result = self.cli('new', '--channel', self.catalog['channel'], '--all', '--catalog',
                          str(self.catalog_path), '--offline', '--review-selection', '--existing-data', 'keep', answers='n\n')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertNotIn('Running collect', result.stdout)
        for title in self.titles:
            self.assertIn(title, result.stdout)
        run_id = re.search(r'^New run: (\S+)$', result.stdout, re.MULTILINE).group(1)
        self.assertFalse((self.root / 'stages/03_collect/output' / run_id).exists())
        result = self.cli('resume', '--run-id', run_id, '--offline', '--review-selection', answers='y\n')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('Running collect', result.stdout)
        self.assertIn('Selected 5', result.stdout)

    @unittest.skipUnless(os.name == 'nt', 'Actual Windows launcher only')
    def test_windows_launcher_preserves_error_exit_and_arguments(self):
        result = subprocess.run([str(self.root / 'Run Tasker.cmd'), 'not-a-tasker-command'],
                                input='\n', cwd=self.root.parent, env=self.env, capture_output=True,
                                text=True, encoding='utf-8', timeout=20)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('invalid choice', result.stderr)

    def test_fictional_demo_uses_normal_pipeline_offline(self):
        shutil.copytree(PRODUCT / 'examples', self.root / 'examples') if (PRODUCT / 'examples').exists() else None
        result = self.cli('demo')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Fictional offline demo', result.stdout)
        run_id = re.search(r'^New run: (\S+)$', result.stdout, re.MULTILINE).group(1)
        report = self.cli('verify', '--run-id', run_id)
        self.assertEqual(report.returncode, 0, report.stdout + report.stderr)
        self.assertEqual(json.loads(report.stdout)['selected'], 2)

    def test_menu_exit_is_read_only_and_demo_runs_without_ai(self):
        before = self.snapshot()
        result = self.cli(answers='0\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        after = self.snapshot()
        self.assertEqual(before, after)
        shutil.copytree(PRODUCT / 'examples', self.root / 'examples')
        result = self.cli(answers='7\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Fictional offline demo', result.stdout)

    def test_demo_keep_is_system_policy_but_explicit_keep_retains_user_reason(self):
        shutil.copytree(PRODUCT / 'examples', self.root / 'examples')
        first = self.cli('demo')
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        run_id = re.search(r'^New run: (\S+)$', first.stdout, re.MULTILINE).group(1)
        delivery = self.root / 'stages/06_deliver/output' / run_id / 'Combined transcripts.txt'
        original = delivery.read_bytes()
        repeated = self.cli('demo')
        self.assertEqual(repeated.returncode, 0, repeated.stdout + repeated.stderr)
        rows = [line.split('|') for line in (self.root / 'DECISIONS.md').read_text(encoding='utf-8').splitlines()
                if 'Keep existing pulls before a fresh collection' in line]
        self.assertEqual(rows[-1][4].strip(), 'system', 'Automatic demo safety policy is not a user-supplied choice/reason')
        self.assertEqual(rows[-1][7].strip(), 'Fictional offline demo preserves all existing pulls.')
        self.assertEqual(delivery.read_bytes(), original)
        explicit = self.cli('new', '--channel', self.catalog['channel'], '--all', '--catalog', str(self.catalog_path),
                            '--offline', '--until', 'select', '--existing-data', 'keep', '--reason', 'Explicit fictional user choice')
        self.assertEqual(explicit.returncode, 0, explicit.stdout + explicit.stderr)
        rows = [line.split('|') for line in (self.root / 'DECISIONS.md').read_text(encoding='utf-8').splitlines()
                if 'Keep existing pulls before a fresh collection' in line]
        self.assertEqual(rows[-1][4].strip(), 'user')
        self.assertEqual(rows[-1][7].strip(), 'Explicit fictional user choice')

    def seed_captions(self):
        for entry in self.catalog['videos']:
            data = {'video_id': entry['id'], 'language': 'English', 'language_code': 'en',
                    'is_generated': False, 'source': 'Invented regression fixture', 'segments': [
                        {'text': 'Exact punctuation: "cafÃ©"; first\nsecond â€” intact.', 'start': 0, 'duration': 2},
                        {'text': 'Final invented words.', 'start': 119, 'duration': 1}]}
            raw = json.dumps(data, ensure_ascii=False).encode('utf-8')
            path = self.root / 'cache/captions' / entry['id'] / (hashlib.sha256(raw).hexdigest() + '.json')
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(raw)

    def test_invalid_caption_times_and_metadata_refuse_import(self):
        run_id, _ = self.chosen(self.fresh('--through-title', self.titles[0]))
        self.seed_captions()
        valid = json.loads(next((self.root / 'cache/captions' / self.ids[0]).glob('*.json')).read_text(encoding='utf-8'))
        variants = [('empty', []), ('negative', [{'text': 'x', 'start': -1, 'duration': 120}]),
                    ('nonfinite', [{'text': 'x', 'start': float('nan'), 'duration': 120}]),
                    ('boolean', [{'text': 'x', 'start': True, 'duration': 120}]),
                    ('decreasing', [{'text': 'x', 'start': 1, 'duration': 1}, {'text': 'y', 'start': 0, 'duration': 120}]),
                    ('late', [{'text': 'x', 'start': 40, 'duration': 80}]),
                    ('early', [{'text': 'x', 'start': 0, 'duration': 5}])]
        for name, segments in variants:
            with self.subTest(name=name):
                path = self.root / 'bad-caption.json'
                path.write_text(json.dumps(dict(valid, segments=segments)), encoding='utf-8')
                result = self.cli('import-caption', '--run-id', run_id, '--file', str(path))
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertFalse((self.root / 'stages/03_collect/output' / run_id / 'captions').exists())

    def test_normal_verify_detects_each_altered_representation(self):
        self.catalog['videos'] = self.catalog['videos'][:1]
        self.save_catalog()
        self.seed_captions()
        for name in ('raw', 'combined', 'csv', 'provenance', 'checksum', 'selection', 'individual'):
            with self.subTest(name=name):
                run_id, _ = self.chosen(self.fresh('--all', until='deliver'))
                paths = {'raw': f'stages/03_collect/output/{run_id}/captions/{self.ids[0]}.json',
                         'combined': f'stages/04_assemble/output/{run_id}/Combined transcripts.txt',
                         'csv': f'stages/04_assemble/output/{run_id}/Collection report.csv',
                         'provenance': f'stages/04_assemble/output/{run_id}/provenance.json',
                         'checksum': f'stages/06_deliver/output/{run_id}/SHA256SUMS.txt',
                         'selection': f'stages/02_select/output/{run_id}/selection.json',
                         'individual': f'stages/04_assemble/output/{run_id}/individual/{self.ids[0]}.txt'}
                with (self.root / paths[name]).open('ab') as out:
                    out.write(b'\nUNRECORDED TAMPER\n')
                result = self.cli('verify', '--run-id', run_id)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                report = json.loads(self.cli('status', '--run-id', run_id).stdout)
                self.assertEqual(report['status'], 'integrity_changed')

    def test_midrun_settled_correction_effect_and_read_only_check(self):
        self.catalog['videos'] = self.catalog['videos'][:1]
        self.save_catalog()
        self.seed_captions()
        raw = next((self.root / 'cache/captions' / self.ids[0]).glob('*.json')).read_bytes()
        run_id, _ = self.chosen(self.fresh('--all'))
        edit = self.root / 'runs' / run_id / 'edits' / (self.ids[0] + '.txt')
        edit.parent.mkdir()
        edit.write_text('Approved fictional corrected wording.', encoding='utf-8')
        # This is a synthetic permitted amendment, not an invented real owner vote.
        handoff = self.root / 'synthetic-handoff.json'
        handoff.write_text(json.dumps({'run_id': run_id, 'target': str(edit.relative_to(self.root)),
                                       'sha256': hashlib.sha256(edit.read_bytes()).hexdigest()}))
        result = self.cli('decision', 'add', '--run-id', run_id, '--kind', 'correction',
                          '--what', 'Synthetic approved body correction', '--why', 'Fixture explicit amendment',
                          '--files', edit.relative_to(self.root).as_posix())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        before = self.snapshot()
        check = self.cli('decision', 'check', '--run-id', run_id)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        after = self.snapshot()
        self.assertEqual(before, after)
        result = self.cli('resume', '--run-id', run_id, '--offline')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        out = self.root / 'stages/04_assemble/output' / run_id
        combined = (out / 'Combined transcripts.txt').read_text(encoding='utf-8')
        self.assertIn('Approved fictional corrected wording.', combined)
        self.assertIn('Human text override', combined)
        self.assertEqual((self.root / 'stages/03_collect/output' / run_id / 'captions' / (self.ids[0]+'.json')).read_bytes(), raw)
        with (out / 'Collection report.csv').open(encoding='utf-8-sig', newline='') as source:
            rows = list(csv.DictReader(source))
        self.assertEqual(rows[0]['override_sha256'], hashlib.sha256(edit.read_bytes()).hexdigest())

    def test_missing_item_has_explicit_partial_documents_then_is_superseded(self):
        self.catalog['videos'] = self.catalog['videos'][:3]
        self.save_catalog()
        self.seed_captions()
        for path in (self.root / 'cache/captions' / self.ids[2]).glob('*.json'):
            path.unlink()
        result = self.fresh('--all', until='collect')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        run_id = re.search(r'^New run: (\S+)$', result.stdout, re.MULTILINE).group(1)
        partial = self.root / 'stages/03_collect/output' / run_id / 'partial'
        pointer = json.loads((partial / 'LATEST.json').read_text())
        out = self.root / pointer['directory']
        combined = (out / 'Combined transcripts.txt').read_text(encoding='utf-8')
        self.assertIn('INCOMPLETE', combined)
        self.assertIn('TRANSCRIPT MISSING', combined)
        with (out / 'Collection report.csv').open(encoding='utf-8-sig', newline='') as source:
            rows = list(csv.DictReader(source))
        self.assertEqual([row['id'] for row in rows], self.ids[:3])
        self.assertEqual([row['status'] for row in rows], ['ok', 'ok', 'missing'])
        self.assertEqual(len(list((out / 'individual').glob('*.txt'))), 2)
        self.assertFalse((self.root / 'stages/03_collect/output' / run_id / 'receipt.json').exists())
        self.assertFalse((self.root / 'stages/04_assemble/output' / run_id / 'receipt.json').exists())
        original = hashlib.sha256((out / 'Combined transcripts.txt').read_bytes()).hexdigest()
        self.seed_captions()
        result = self.cli('resume', '--run-id', run_id, '--offline')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads((partial / 'LATEST.json').read_text())['status'], 'superseded')
        self.assertEqual(hashlib.sha256((out / 'Combined transcripts.txt').read_bytes()).hexdigest(), original)

    def test_interactive_cleanup_displays_workspace_and_exact_affected_paths_before_confirmation(self):
        import test_data_management as fixtures
        cases = ((1, 'archive', '1'), (1, 'delete', '2'), (2, 'archive', '1'), (2, 'delete', '2'))
        for count, action, choice in cases:
            fixture = fixtures.DataManagementTests()
            fixture.setUp()
            self.addCleanup(fixture.doCleanups)
            ids = [fixture.fixture.finished() for _ in range(count)]
            args = ['new', '--channel', fixture.fixture.catalog['channel'], '--all', '--catalog',
                    str(fixture.fixture.catalog_path), '--offline', '--until', 'select']
            with self.subTest(count=count, action=action):
                code, plan, raw = fixture.cli('data', 'plan', '--action', action, '--all')
                self.assertEqual(code, 0, raw)
                before = self.snapshot(fixture.root)
                code, _, raw = fixture.cli(*args, answers=[choice, ''])
                self.assertEqual(code, 2, raw)
                self.assertIn(str(fixture.root.resolve()), raw)
                for rid in ids:
                    self.assertIn(f'runs/{rid}/request.json', raw)
                for name in plan['files']:
                    self.assertIn(name, raw)
                self.assertLess(raw.index(str(fixture.root.resolve())), raw.index('Type this exact token'))
                after = self.snapshot(fixture.root)
                self.assertEqual(before, after)


if __name__ == '__main__':
    unittest.main(verbosity=2)
