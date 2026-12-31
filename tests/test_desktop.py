"""Exercise the visible launcher workflow in disposable, network-blocked folders."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import test_experience as experience_tests

TEMPLATE = experience_tests.TEMPLATE


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.fixture = experience_tests.ExperienceTests('test_normal_collection_publishes_only_verified_text_and_report')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.addCleanup(self.fixture.tearDown)
        self.front, self.engine = self.fixture.front, self.fixture.engine
        shutil.copyfile(TEMPLATE/'scripts/desktop.py', self.engine/'scripts/desktop.py')
        self.request = self.front/'Input/Collection request.txt'
        self.request.parent.mkdir()
        self.request.write_text('Channel URL = '+self.fixture.catalog['channel']+
            '\nSelection = all videos\nLast video title =\nInclude live replays = no\n',encoding='utf-8')

    def cli(self, *arguments, user_input=None):
        return subprocess.run([sys.executable,'-B','-X','utf8',str(self.engine/'scripts/desktop.py'),*map(str,arguments)],
            cwd=self.front.parent,env=self.fixture.env,input=user_input,capture_output=True,text=True,encoding='utf-8',timeout=30)

    def new(self):
        return self.cli('new','--offline','--catalog',self.fixture.catalog_path,'--keep-existing')

    def outputs(self):
        return sorted((self.front/'Output').glob('*/Transcripts.txt'))

    def test_exact_option_title(self):
        self.fixture.catalog['videos'][0]['title'] = '--all'
        self.fixture.catalog_path.write_text(json.dumps(self.fixture.catalog))
        self.fixture.collect(publish=False)
        self.request.write_text(self.request.read_text().replace('all videos','through title').replace('title =','title = --all'))
        result = self.cli('--offline','--catalog', self.fixture.catalog_path, '--keep-existing', user_input='2\ny\ny\n0\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        text = self.outputs()[0].read_text(encoding='utf-8')
        self.assertIn(self.fixture.ids[0], text)
        self.assertNotIn(self.fixture.ids[1], text)

    def test_restore_absent_but_not_partial_export(self):
        self.fixture.collect(publish=False)
        self.assertEqual(self.cli('publish').returncode, 0)
        folder = self.outputs()[0].parent
        expected = self.fixture.snapshot(folder)
        folder.rename(self.fixture.temporary/'kept')
        for _ in range(2):
            result = self.cli('publish')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(expected, self.fixture.snapshot(folder))
        self.outputs()[0].unlink()
        self.assertEqual(self.cli('publish').returncode, 2)
        self.assertFalse(self.outputs())

    @unittest.skipUnless(os.name == 'nt', 'Windows cmd launcher')
    def test_windows_missing_interpreter(self):
        launcher = self.front/'Run Transcripts.cmd'
        shutil.copyfile(TEMPLATE.parent/launcher.name, launcher)
        env = dict(os.environ, PATH=str(Path(os.environ['SystemRoot'])/'System32'))
        for args in ('', ' status'):
            result = subprocess.run('cmd.exe /d /c call "' + str(launcher) + '"' + args,
                                    env=env, cwd=self.fixture.temporary, input='x\n', text=True,
                                    capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn('Python 3.10', result.stdout)
            self.assertEqual('Press any key' in result.stdout, not args, result.stdout)

    def test_new_collection_publishes_output_and_preserves_prior_results(self):
        old = self.fixture.collect()
        kept = self.fixture.snapshot(self.front/'Collections')
        result = self.new()
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(len(self.outputs()),1)
        self.assertEqual(self.fixture.snapshot(self.front/'Collections'),kept)
        self.assertTrue((self.engine/'runs'/old/'state.json').is_file())
        ledger=json.loads((self.engine/'data/experience-exports.json').read_text())
        self.assertTrue(any(v['folder'].startswith('Output/') for v in ledger['exports'].values()))

    def test_menu_preview_cancel_creates_no_collection(self):
        before=self.fixture.snapshot(self.front)
        result=self.cli(user_input='2\nn\n0\n')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('ALL videos',result.stdout)
        self.assertEqual(self.fixture.snapshot(self.front),before)

    def test_request_size_boundary_and_bounded_read(self):
        data = self.request.read_bytes().ljust(32768)
        self.request.write_bytes(data)
        preview = self.cli(user_input='2\nn\n0\n')
        self.assertIn('ALL videos', preview.stdout)
        self.request.write_bytes(data + b' ')
        self.assertIn('too large', self.new().stdout)
        # Check the read itself, even if a full read would also reject the file.
        probe = """
import desktop
from unittest.mock import patch, mock_open
reader = mock_open(read_data=b'x' * 32769)
with patch.object(desktop.Path, 'open', reader):
    try:
        desktop.read_request(desktop.FRONT / desktop.REQUEST)
    except ValueError as error:
        if 'too large' not in str(error):
            raise
    else:
        raise AssertionError('Oversized request accepted')
reader().read.assert_called_once_with(32769)
"""
        result = subprocess.run([sys.executable, '-B', '-c', probe],
            cwd=self.engine / 'scripts', env=self.fixture.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_blank_title_never_expands_to_all_videos(self):
        self.request.write_text(self.request.read_text().replace('all videos','through title'))
        result=self.new()
        self.assertEqual(result.returncode,2)
        self.assertIn('exact Last video title',result.stdout)
        self.assertFalse(list((self.engine/'runs').glob('*/state.json')))
        self.assertEqual(len(self.outputs()),0)

    def test_invalid_request_and_linked_input_are_refused(self):
        self.request.write_text(self.request.read_text()+'Selection = all videos\n')
        result=self.new()
        self.assertEqual(result.returncode,2)
        self.assertFalse(list((self.engine/'runs').glob('*/state.json')))
        outside=self.fixture.temporary/'outside.txt';outside.write_text('not a request')
        result=self.cli('new','--request',outside,'--offline')
        self.assertEqual(result.returncode,2)
        self.assertFalse(list((self.engine/'runs').glob('*/state.json')))

    def test_blocked_collection_leaves_visible_next_step_and_resume_finishes(self):
        result=self.new()
        self.assertEqual(result.returncode,2,result.stdout+result.stderr)
        self.assertEqual(len(self.outputs()),0)
        notes=list((self.front/'Output').glob('Needs attention*.txt'))
        self.assertEqual(len(notes),1)
        run=json.loads((self.engine/'runs'/next((self.engine/'runs').iterdir()).name/'state.json').read_text())['run_id']
        self.assertIn(run,notes[0].read_text())
        self.fixture.collect(publish=False)
        result=self.cli('resume','--offline')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(len(self.outputs()),1)

    def test_recovery_makes_output_copy_without_changing_collections(self):
        self.fixture.collect()
        before=self.fixture.snapshot(self.front/'Collections')
        result=self.cli('publish')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(self.fixture.snapshot(self.front/'Collections'),before)
        self.assertEqual(len(self.outputs()),1)
        text=self.outputs()[0];text.write_text('User-edited reading copy',encoding='utf-8')
        result=self.cli('publish')
        self.assertEqual(result.returncode,2)
        self.assertEqual(text.read_text(),'User-edited reading copy')

    def test_status_and_empty_resume_are_read_only(self):
        before=self.fixture.snapshot(self.front)
        for command in ['status','resume']:
            result=self.cli(command,'--offline')
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(self.fixture.snapshot(self.front),before)

    def test_output_link_cannot_write_outside_workspace(self):
        self.fixture.collect(publish=False)
        outside=self.fixture.temporary/'outside';outside.mkdir()
        link=self.front/'Output'
        if os.name=='nt':
            result=subprocess.run(['cmd','/c','mklink','/J',str(link),str(outside)],capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
        else:
            link.symlink_to(outside,target_is_directory=True)
        try:
            result=self.cli('publish')
            self.assertEqual(result.returncode,2,result.stdout+result.stderr)
            self.assertEqual(list(outside.iterdir()),[])
        finally:
            if os.name=='nt':link.rmdir()
            else:link.unlink()


if __name__=='__main__':
    unittest.main()
