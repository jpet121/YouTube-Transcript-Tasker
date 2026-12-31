"""Run fresh collections from visible Input and publish verified reading copies to Output."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import os
import subprocess
from pathlib import Path
import sys
from uuid import uuid4

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import experience
import tasker
from tasker_records import safe, workspace_lock

FRONT = experience.FRONT
ENGINE = experience.ENGINE
REQUEST = 'Input/Collection request.txt'


def read_request(path):
    path = path if path.is_absolute() else FRONT / path
    path = safe(FRONT, path.relative_to(FRONT))
    with path.open("rb") as stream:
        raw = stream.read(32769)
    if len(raw) > 32768:
        raise ValueError('The request file is too large; keep only the four request fields.')
    fields = {}
    required = {'channel url', 'selection', 'last video title', 'include live replays'}
    for line in raw.decode('utf-8-sig').splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        key, separator, value = line.partition('=')
        key = key.strip().casefold()
        if not separator or key not in required or key in fields:
            raise ValueError('Use each of the four named fields once, with = before its value.')
        fields[key] = value.strip()
    if set(fields) != required:
        raise ValueError('The request needs Channel URL, Selection, Last video title and Include live replays.')
    tasker.canonical_channel(fields['channel url'])
    mode = fields['selection'].casefold()
    if mode not in {'through title', 'all videos'}:
        raise ValueError('Set Selection to through title or all videos.')
    if (mode == 'through title') != bool(fields['last video title']):
        raise ValueError('A range needs an exact Last video title. Clear that field when choosing all videos.')
    live = fields['include live replays'].casefold()
    if live not in {'yes', 'no'}:
        raise ValueError('Set Include live replays to yes or no.')
    return fields


def open_local(relative):
    path = safe(FRONT, relative)
    if relative == 'Output':
        path.mkdir(exist_ok=True)
    if os.name != 'nt':
        print('Open: ' + str(path))
    else:
        os.startfile(path)


def show_status():
    value = tasker.status(ENGINE)
    print('Collection status: ' + value['status'])
    if value.get('run_id'):
        print('Run: ' + value['run_id'])
        for name, stage in value.get('stages', {}).items():
            print('  ' + name + ': ' + stage['status'])
    if value.get('reason'):
        print(value['reason'])
    print('Reading files: ' + str(FRONT / 'Output'))
    return 0


def attention(message, run_id):
    output = safe(FRONT, 'Output')
    output.mkdir(exist_ok=True)
    name = 'Needs attention - ' + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S') + '-' + uuid4().hex[:6] + '.txt'
    path = safe(FRONT, 'Output/' + name)
    support = '.tasker/' if ENGINE.name == '.tasker' else ''
    prompt = (f'Read {support}TASKER.md in the YouTube Transcript Tasker folder. Resume run ' + run_id +
              ' using the normal YouTube transcript panel if needed. Verify and publish to Output.') if run_id else (
              f'Read {support}START HERE.txt and correct Input/Collection request.txt before starting again.')
    with path.open('x', encoding='utf-8') as stream:
        stream.write('COLLECTION NEEDS ATTENTION\n\n' + str(message) + '\n\n' +
                     ('Run: ' + run_id + '\n\n' if run_id else '') +
                     'Saved progress and existing reading files are preserved.\n\nNext step:\n' + prompt + '\n')
    print('Details and next step: ' + str(path))


def linux_setup():
    """Keep pip and all packages inside this installation."""
    import hashlib
    import tempfile
    import urllib.request
    import venv

    env = ENGINE / '.runtime' / 'debian-venv'
    python = env / 'bin' / 'python'
    if env.resolve() != env or (ENGINE / '.runtime' / 'deps-linux').is_symlink():
        raise ValueError('Use a local runtime directory without redirects.')
    if not python.is_file():
        venv.EnvBuilder(with_pip=False).create(env)
    def run(*args, **options):
        return subprocess.run([str(python), '-B', *args], **options)
    run('-I', '-c', 'import sys; sys.exit(sys.prefix == sys.base_prefix)', check=True)
    if run('-I', '-m', 'pip', '--version', capture_output=True).returncode:
        if run('-I', '-m', 'ensurepip', capture_output=True).returncode:
            # Minimal Debian installations can omit both pip and ensurepip.
            url = ('https://files.pythonhosted.org/packages/81/58/'
                   '267b69da183283de67d6f1567dca30b7725f556a5a96451a096e426097e4/'
                   'pip-26.3.1-py3-none-any.whl')
            with urllib.request.urlopen(url, timeout=30) as response:
                data = response.read(4000000)
            if hashlib.sha256(data).hexdigest() != '5a08f47025d7d2502ca1434017098ba9ad26ab253cbfde8065aa4accc0d22afb':
                raise ValueError('pip download failed verification. Install python3-venv and retry.')
            with tempfile.TemporaryDirectory() as folder:
                wheel = Path(folder) / url.rsplit('/', 1)[1]
                wheel.write_bytes(data)
                run('-m', 'pip', 'install', '--no-index', '--no-deps', str(wheel),
                    env=dict(os.environ, PYTHONPATH=str(wheel), PYTHONNOUSERSITE='1'),
                    cwd=folder, check=True)
    run(str(ENGINE / 'scripts' / 'tasker.py'), 'setup', check=True)
    import importlib
    importlib.invalidate_caches()
    if any(v != 'available' for v in tasker.doctor(ENGINE)['libraries'].values()):
        raise ValueError('Setup incomplete. Check the installed libraries with doctor.')


def setup_libraries():
    try:
        if sys.platform == 'linux':
            linux_setup()
        else:
            tasker.main(['setup'])
    except (subprocess.CalledProcessError, ImportError) as exc:
        raise ValueError('Setup failed. Check Python venv support and network access.') from exc


def check_libraries():
    missing = [name for name, state in tasker.doctor(ENGINE)['libraries'].items() if state != 'available']
    if not missing:
        return True
    print('Missing local libraries: ' + ', '.join(missing))
    if not sys.stdin.isatty() or input('Install them inside this folder now? [y/N]: ').strip().casefold() != 'y':
        raise ValueError('Local libraries are missing. Run the launcher and accept dependency setup when ready.')
    setup_libraries()
    return True


def new_arguments(options, request):
    arguments = ['new', '--channel', request['channel url']]
    arguments += ['--all'] if request['selection'].casefold() == 'all videos' else ['--through-title=' + request['last video title']]
    if request['include live replays'].casefold() == 'yes':
        arguments.append('--include-live')
    if options.catalog:
        arguments += ['--catalog', str(options.catalog)]
    if options.keep_existing:
        arguments += ['--existing-data', 'keep']
    return arguments


def collect(options, request=None):
    run_id = None
    previous = tasker.latest(ENGINE)
    try:
        with workspace_lock(ENGINE):
            if experience.read_ledger(ENGINE).get('pending') is not None:
                raise tasker.Blocked('A reading export is pending. Choose Recover completed output first.')
            if options.action == 'new':
                request = request or read_request(options.request)
                arguments = new_arguments(options, request)
            else:
                run_id = tasker.latest(ENGINE, incomplete=True)
                if run_id is None:
                    print('There is no incomplete collection. Choose Recover completed output if reading files are missing.')
                    return 0
                arguments = ['resume', '--run-id', run_id]
            if options.offline:
                arguments.append('--offline')
            else:
                check_libraries()
            if options.review_selection:
                arguments.append('--review-selection')
            code = tasker.main(arguments)
            if code:
                return code
            run_id = run_id or tasker.latest(ENGINE)
            result = experience.publish(run_id, output_folder='Output')
            print('\nCompleted collection: ' + str(FRONT / result['folder']))
            print('Open Transcripts.txt and Collection report.csv in that folder.')
            return 0
    except (tasker.Blocked, ValueError, OSError) as error:
        current = tasker.latest(ENGINE)
        run_id = run_id or (current if current != previous else None)
        print('Collection incomplete: ' + str(error))
        attention(error, run_id)
        return 2


def recover_output():
    ledger = experience.read_ledger(ENGINE)
    pending = ledger.get('pending')
    run_id = pending['run_id'] if pending else None
    folder = pending['folder'].split('/')[0] if pending else 'Output'
    result = experience.publish(run_id, output_folder=folder)
    print('Verified reading files: ' + str(FRONT / result['folder']))
    return 0


def menu(options):
    while True:
        print('\nYOUTUBE TRANSCRIPT TASKER\nInput: ' + str(FRONT / REQUEST) + '\nOutput: ' + str(FRONT / 'Output'))
        print('\n1. Edit Input request\n2. Start new collection\n3. Resume incomplete collection\n4. Open Output\n5. Show status\n6. Recover completed output\n0. Exit')
        try:
            choice = input('\nChoose: ').strip()
            if choice == '0':
                return 0
            if choice == '1':
                open_local(REQUEST)
            elif choice == '2':
                request = read_request(options.request)
                print('\nChannel: ' + request['channel url'])
                print('Selection: ' + ('ALL videos' if request['selection'].casefold() == 'all videos' else 'EVERY upload from newest through: ' + request['last video title']))
                print('Completed Live replays: ' + request['include live replays'])
                if input('Start this collection? [y/N]: ').strip().casefold() == 'y':
                    options.action = 'new'
                    options.review_selection = hasattr(tasker, 'command_new')
                    collect(options, request)
            elif choice == '3':
                options.action = 'resume'
                options.review_selection = hasattr(tasker, 'command_new')
                collect(options)
            elif choice == '4':
                open_local('Output')
            elif choice == '5':
                show_status()
            elif choice == '6':
                recover_output()
            else:
                print('Choose one of the listed numbers.')
        except (tasker.Blocked, ValueError, OSError) as error:
            print(str(error))


def main(arguments=None):
    experience.locations()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', choices=('menu', 'new', 'resume', 'status', 'publish', 'doctor', 'setup'), default='menu')
    parser.add_argument('--request', type=Path, default=FRONT / REQUEST)
    parser.add_argument('--catalog', type=Path)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--keep-existing', action='store_true')
    parser.add_argument('--review-selection', action='store_true')
    options = parser.parse_args(arguments)
    if options.action == 'menu':
        return menu(options)
    if options.action in ('new', 'resume'):
        return collect(options)
    if options.action == 'publish':
        return recover_output()
    if options.action == 'setup':
        setup_libraries()
        return 0
    if options.action == 'doctor':
        return tasker.main(['doctor'])
    return show_status()


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    try:
        raise SystemExit(main())
    except (tasker.Blocked, ValueError, OSError, EOFError) as error:
        print('Stopped: ' + str(error), file=sys.stderr)
        raise SystemExit(2)
    except KeyboardInterrupt:
        print('\nInterrupted. Saved progress can be resumed from the launcher.', file=sys.stderr)
        raise SystemExit(130)
