"""Check shell/process fixtures; avoid Linux-environment or browser execution claims."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / '.tasker'
SHELL = os.environ.get('TASKER_TEST_SHELL') or ('C:/Program Files/Git/bin/bash.exe' if os.name == 'nt' else shutil.which('sh'))


@unittest.skipUnless(SHELL and Path(SHELL).exists(), 'A POSIX shell is required')
class DebianLauncherTests(unittest.TestCase):
    @staticmethod
    def posix(path):
        if os.name != 'nt':
            return str(path)
        unix = subprocess.check_output([SHELL, '-c', 'cygpath -u "$1"', 'sh', str(path.resolve())], text=True).strip()
        # Match the launcher's physical spelling, including Git Bash /tmp mounts.
        return subprocess.check_output([SHELL, '-c',
            'CDPATH= cd -P -- "$(dirname -- "$1")" && printf "%s/%s\\n" "$(pwd -P)" "$(basename -- "$1")"',
            'sh', unix], text=True).strip()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='tasker-shell-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / 'Tasker with spaces'
        (self.root / 'scripts').mkdir(parents=True)
        (self.root / 'scripts/tasker.py').write_text('# inert fixture\n', encoding='utf-8')
        shutil.copyfile(ROOT / 'Run Tasker.sh', self.root / 'Run Tasker.sh')
        self.bin = Path(temporary.name) / 'mock-bin'
        self.bin.mkdir()
        runner = self.bin / 'runner-template'
        runner.write_text('''#!/bin/sh
if [ "${1:-}" = "-c" ]; then exit 0; fi
printf '%s\\n' "$@" > "$TEST_LOG"
exit "${TEST_EXIT_CODE:-0}"
''', encoding='utf-8')
        python = self.bin / 'python3'
        python.write_text('''#!/bin/sh
if [ "${1:-}" = "-c" ]; then exit "${TEST_OLD_PYTHON:-0}"; fi
if [ "${1:-}" = "-m" ] && [ "${2:-}" = "venv" ]; then
    [ "${TEST_VENV_FAILURE:-0}" -eq 0 ] || exit 1
    mkdir -p "$3/bin"
    cp "$TEST_RUNNER" "$3/bin/python"
    chmod +x "$3/bin/python"
    printf '%s\\n' created >> "$TEST_CREATED"
    exit 0
fi
if [ "$1" = "-B" ]; then
    printf '%s\\n' "$@" > "$TEST_LOG"
    exit 0
fi
exit 98
''', encoding='utf-8')
        terminal = self.bin / 'xfce4-terminal'
        terminal.write_text('#!/bin/sh\nprintf \'%s\\n\' "$@" > "$TEST_LOG"\n', encoding='utf-8')
        for path in (runner, python, terminal):
            path.chmod(0o755)
        self.folder = self.posix(self.root)
        self.log = Path(temporary.name) / 'arguments.txt'
        self.created = Path(temporary.name) / 'created.txt'
        self.env = dict(os.environ, PATH=self.posix(self.bin) + ':/usr/bin:/bin', DISPLAY='', WAYLAND_DISPLAY='',
                        TEST_RUNNER=self.posix(runner), TEST_LOG=self.posix(self.log), TEST_CREATED=self.posix(self.created))
        self.env.pop('YOUTUBE_TASKER_PYTHON', None)
        for key in ('TEST_EXIT_CODE', 'TEST_OLD_PYTHON', 'TEST_VENV_FAILURE'):
            self.env.pop(key, None)

    def launch(self, *arguments):
        return subprocess.run([SHELL, self.folder + '/Run Tasker.sh', *arguments], cwd=self.root.parent,
                              env=self.env, capture_output=True, text=True, encoding='utf-8', timeout=20)

    def test_new_environment_and_status_dispatch(self):
        result = self.launch('status')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.created.read_text().splitlines(), ['created'])
        self.assertEqual(self.log.read_text().splitlines(), [self.folder + '/scripts/tasker.py', 'status'])

    def test_spaces_quotes_and_shell_text_are_literal_arguments(self):
        title = "A 'quoted' title $(touch SHOULD_NOT_EXIST) ; stays literal"
        arguments = ['start', '--channel', 'https://www.youtube.com/@Example', '--through-title', title, '--include-live']
        result = self.launch(*arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), [self.folder + '/scripts/tasker.py', *arguments])
        self.assertFalse((self.root.parent / 'SHOULD_NOT_EXIST').exists())

    def test_existing_environment_is_reused_and_exit_code_is_preserved(self):
        self.assertEqual(self.launch('doctor').returncode, 0)
        self.env['TEST_EXIT_CODE'] = '23'
        self.assertEqual(self.launch('resume').returncode, 23)
        self.assertEqual(self.created.read_text().splitlines(), ['created'])

    def test_older_python_is_rejected(self):
        self.env['TEST_OLD_PYTHON'] = '1'
        result = self.launch('status')
        self.assertEqual(result.returncode, 1)
        self.assertIn('older or could not run', result.stderr)
        self.assertFalse(self.created.exists())

    def test_setup_routes_to_desktop_dependency_installer(self):
        (self.root / 'scripts/desktop.py').write_text('# fixture')
        result = self.launch('setup')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), ['-B', self.folder + '/scripts/desktop.py', 'setup'])
        self.assertFalse(self.created.exists())

    def test_missing_venv_support_has_actionable_error(self):
        self.env['TEST_VENV_FAILURE'] = '1'
        result = self.launch('setup')
        self.assertEqual(result.returncode, 1)
        self.assertIn('sudo apt install python3-venv', result.stderr)

    def test_missing_python_is_reported(self):
        self.env['YOUTUBE_TASKER_PYTHON'] = '/not-an-installed-tasker-python'
        result = self.launch('status')
        self.assertEqual(result.returncode, 1)
        self.assertIn('python3 python3-venv', result.stderr)

    def test_graphical_menu_dispatches_to_xfce_terminal(self):
        self.env['DISPLAY'] = ':fixture'
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        arguments = self.log.read_text().splitlines()
        self.assertIn('--hold', arguments)
        self.assertIn('--working-directory=' + self.folder, arguments)
        self.assertEqual(arguments[-3:], ['--execute', '/bin/sh', self.folder + '/Run Tasker.sh'])
        self.assertFalse(self.created.exists())

    def test_shell_syntax(self):
        result = subprocess.run([SHELL, '-n', str(ROOT / 'Run Tasker.sh')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(b'\r\n', (ROOT / 'Run Tasker.sh').read_bytes())

    def test_standalone_script_requires_the_complete_workspace(self):
        (self.root / 'scripts/tasker.py').unlink()
        result = self.launch('status')
        self.assertEqual(result.returncode, 1)
        self.assertIn('complete YouTube Transcript Tasker folder', result.stderr)
        self.assertFalse(self.created.exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
