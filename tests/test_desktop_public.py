"""Check the public flat layout, launcher process and private Input/Output boundaries."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import test_desktop as desktop_tests
import test_public_release as release_tests


class PublicDesktopTests(unittest.TestCase):
    def setUp(self):
        self.case=desktop_tests.DesktopTests('test_new_collection_publishes_output_and_preserves_prior_results')
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    def flat_source(self):
        self.case.fixture.collect(publish=False)
        flat=self.case.fixture.temporary/'Flat source with spaces'
        shutil.copytree(self.case.engine,flat)
        shutil.copytree(self.case.front/'Input',flat/'Input')
        (flat/'PUBLIC_FILES.json').write_text('{"files":[]}',encoding='utf-8')
        shutil.copyfile(desktop_tests.TEMPLATE.parent/'Run Transcripts.cmd',flat/'Run Transcripts.cmd')
        return flat

    def test_flat_source_collection_and_verified_output(self):
        flat=self.flat_source()
        result=subprocess.run([sys.executable,'-B',str(flat/'scripts/desktop.py'),'new',
            '--offline','--catalog',str(flat/'fictional-catalog.json'),'--keep-existing'],
            env=self.case.fixture.env,capture_output=True,text=True,encoding='utf-8',timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(len(list((flat/'Output').glob('*/Transcripts.txt'))),1)
        self.assertTrue((flat/'Input/Collection request.txt').is_file())

    def test_selection_review_can_decline_before_any_caption_request(self):
        result=self.case.cli('new','--offline','--catalog',self.case.fixture.catalog_path,
            '--keep-existing','--review-selection',user_input='n\n')
        self.assertEqual(result.returncode,2,result.stdout+result.stderr)
        self.assertIn('no captions requested',result.stdout)
        run=next((self.case.engine/'runs').glob('*/state.json'))
        state=json.loads(run.read_text())
        self.assertEqual(state['stages']['select']['status'],'complete')
        self.assertEqual(state['stages']['collect']['status'],'pending')
        self.assertEqual(self.case.outputs(),[])

    @unittest.skipUnless(os.name=='nt','Windows launcher process')
    def test_visible_windows_launcher_resolves_flat_folder_with_spaces(self):
        flat=self.flat_source()
        env=dict(self.case.fixture.env,YOUTUBE_TASKER_PYTHON=sys.executable)
        result=subprocess.run(['cmd.exe','/d','/c',str(flat/'Run Transcripts.cmd'),'status'],
            cwd=flat.parent,env=env,capture_output=True,text=True,encoding='utf-8',timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Collection status: complete',result.stdout)
        self.assertNotIn('Press any key',result.stdout)


class DesktopPrivacyTests(unittest.TestCase):
    def setUp(self):
        self.case=release_tests.PublicReleaseTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    def test_reading_outputs_are_never_public_source_paths(self):
        for name in ['Output/private/Transcripts.txt','Collections/private/Transcripts.txt',
                     'Input/private.txt','output/private.txt','input/Collection request.txt']:
            self.case.manifest(self.case.names+[name])
            with self.assertRaisesRegex(ValueError,'Not a public'):
                release_tests.build_release(self.case.root,self.case.output)

    def test_filled_collection_request_blocks_publication(self):
        path=self.case.root/'Input/Collection request.txt'
        path.parent.mkdir()
        path.write_text('Channel URL = https://www.youtube.com/@PrivateSentinel\nLast video title = private title\n',encoding='utf-8')
        self.case.manifest(self.case.names+['Input/Collection request.txt'])
        self.assertFalse(release_tests.scan(self.case.root)['ok'])
        with self.assertRaisesRegex(ValueError,'check failed'):
            release_tests.build_release(self.case.root,self.case.output)


if __name__=='__main__':
    unittest.main()
