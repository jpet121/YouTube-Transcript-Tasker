"""Real Windows process forwarding, with private data confined to a temporary fixture."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
import test_tasker as fixtures


@unittest.skipUnless(os.name=='nt','Windows command launcher')
class WindowsLauncherTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.FreshTaskerTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root=self.fixture.root
        (self.root/'scripts').mkdir()
        for name in ['tasker.py','tasker_records.py','tasker_data.py']:
            shutil.copyfile(fixtures.FACTORY/'scripts'/name,self.root/'scripts'/name)
        shutil.copyfile(fixtures.FACTORY/'Run Tasker.cmd',self.root/'Run Tasker.cmd')

    def run_launcher(self,*args):
        env=dict(os.environ,YOUTUBE_TASKER_PYTHON=sys.executable)
        return subprocess.run(['cmd.exe','/d','/c',str(self.root/'Run Tasker.cmd'),*args],
            cwd=self.root.parent,env=env,capture_output=True,text=True,encoding='utf-8',timeout=15)

    def test_status_is_noninteractive_and_uses_the_selected_python(self):
        result=self.run_launcher('status')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('"status": "empty"',result.stdout)
        self.assertNotIn('Press any key',result.stdout)

    def test_invalid_command_keeps_the_cli_failure_exit_code(self):
        result=self.run_launcher('not-a-command')
        self.assertEqual(result.returncode,2,result.stdout+result.stderr)
        self.assertNotIn('Press any key',result.stdout)
