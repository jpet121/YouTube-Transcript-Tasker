"""Publish verified reading copies beside the hidden tasker workspace."""
from __future__ import annotations
import argparse
import csv
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
from urllib.parse import urlparse
from uuid import uuid4

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tasker
from tasker_records import files_under, safe, workspace_lock

ENGINE = Path(__file__).resolve().parents[1]
FRONT = ENGINE.parent if ENGINE.name == ".tasker" else ENGINE
LEDGER = 'data/experience-exports.json'
READING_FILES = {'Transcripts.txt': 'Combined transcripts.txt', 'Collection report.csv': 'Collection report.csv'}
OUTPUT_FOLDERS = ('Collections', 'Output')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def locations():
    require(ENGINE.name == '.tasker' or (ENGINE / 'PUBLIC_FILES.json').is_file(),
            'Use .tasker for hidden support or keep the complete flat public source layout.')
    support = '.tasker' if ENGINE.name == '.tasker' else '.'
    require(safe(FRONT, support) == ENGINE, 'Keep the complete support folder inside this collection workspace.')
    require(safe(ENGINE, 'scripts/tasker.py').is_file(), 'Keep the complete tasker source beside the publisher.')
    require(tasker.ROOT == ENGINE, 'The reading view and tasker engine must use the same workspace.')
    return ENGINE, FRONT


def read_ledger(root):
    path = safe(root, LEDGER)
    value = tasker.read(path) if path.exists() else {'schema_version': 1, 'exports': {}}
    require(type(value.get('schema_version')) is int and value['schema_version'] == 1,
            'Unknown reading-copy ledger format; preserve it for review.')
    require(isinstance(value.get('exports'), dict), 'Reading-copy export records are invalid.')
    return value


def complete_run(root, run_id):
    directory = tasker.run_directory(root, run_id)
    value = tasker.read(safe(root, directory.relative_to(root) / 'state.json'))
    require(value.get('run_id') == run_id, 'The stored run identity differs from its folder.')
    if value.get('status') != 'complete':
        raise tasker.Blocked('This collection is incomplete; finish and verify it before publishing reading copies.')
    files_under(root, directory.relative_to(root))
    for stage in tasker.STAGES:
        require(value['stages'][stage]['status'] == 'complete', 'Every stage must complete before publishing.')
        files_under(root, tasker.stage_directory(root, run_id, stage).relative_to(root))
        tasker.check_receipt(root, run_id, stage)
    require(tasker.verification(root, run_id)['ok'], 'Collection verification did not pass.')
    return directory


def verified_sources(root, run_id):
    directory = complete_run(root, run_id)
    delivery = tasker.stage_directory(root, run_id, 'deliver')
    manifest = tasker.read(safe(root, delivery.relative_to(root) / 'delivery.json'))
    require(manifest.get('run_id') == run_id, 'The delivery belongs to another run.')
    for name, expected in manifest['files'].items():
        source = safe(root, delivery.relative_to(root) / name)
        require(source.is_file() and tasker.sha(source) == expected, 'A delivered file changed: ' + name)
    sources = {name: safe(root, delivery.relative_to(root) / source) for name, source in READING_FILES.items()}
    require(set(READING_FILES.values()).issubset(manifest['files']), 'The verified delivery lacks a reading file.')
    validate_csv(root, run_id, sources['Collection report.csv'])
    request = tasker.read(safe(root, directory.relative_to(root) / 'request.json'))
    return sources, request


def validate_csv(root, run_id, path):
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8-sig'))))
    entries = tasker.selection(root, run_id)['entries']
    require(len(rows) == len(entries), 'The report row count differs from the verified selection.')
    for row, entry in zip(rows, entries):
        require(row.get('status') == 'ok', 'The report contains an incomplete transcript.')
        for key in ('id', 'kind', 'title', 'url'):
            require(row.get(key) == entry[key], 'The report differs from the verified selection: ' + key)


def reading_record(sources, request, output_folder='Collections'):
    require(output_folder in OUTPUT_FOLDERS, 'Choose Collections or Output for reading copies.')
    channel = urlparse(request['channel']).path.rstrip('/').split('/')[-1].lstrip('@')
    channel = re.sub(r'[^A-Za-z0-9_-]+', '-', channel).strip('-_')[:32] or 'Channel'
    day = request['created_utc'][:10]
    require(re.fullmatch(r'\d{4}-\d{2}-\d{2}', day), 'The run creation date is invalid.')
    hashes = {name: tasker.sha(path) for name, path in sources.items()}
    fingerprint = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()[:10]
    folder = f'{channel} - {day} - {fingerprint}'
    return {'folder': output_folder + '/' + folder, 'files': hashes}


def reading_folder(front, record):
    relative = PurePosixPath(record['folder'])
    require(len(relative.parts) == 2 and relative.parts[0] in OUTPUT_FOLDERS, 'Invalid reading-copy folder.')
    require(set(record['files']) == set(READING_FILES), 'Invalid reading-copy file inventory.')
    return safe(front, relative)


def assert_reading_files(front, record):
    folder = reading_folder(front, record)
    require(folder.is_dir(), 'The recorded reading-copy folder is missing; preserve the ledger for recovery.')
    inventory = {path.name for path in folder.iterdir()}
    require(inventory == set(READING_FILES), 'The reading-copy folder contains changed or extra files.')
    for name, expected in record['files'].items():
        path = safe(front, folder.relative_to(front) / name)
        require(path.is_file() and tasker.sha(path) == expected,
                'Your reading copy changed; preserve that edit before publishing again: ' + name)


def atomic_directory_publish(source, destination):
    if os.name == 'nt':
        os.rename(source, destination)
        return
    require(sys.platform.startswith('linux'), 'Atomic publication currently supports Windows and Linux.')
    library = ctypes.CDLL(None, use_errno=True)
    require(hasattr(library, 'renameat2'), 'This Linux runtime cannot publish without replacing an existing folder.')
    rename = library.renameat2
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    result = rename(-100, os.fsencode(source), -100, os.fsencode(destination), 1)
    if result != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(destination))


def pending_export(root, front, ledger, run_id, record):
    pending = ledger.get('pending')
    if pending is not None:
        require(pending.get('run_id') == run_id, 'Finish the pending reading export before publishing another run.')
        require({key: pending.get(key) for key in ('folder', 'files')} == record,
                'The pending reading export differs from this verified delivery; preserve it for review.')
        require(re.fullmatch(r'data/experience-staging/[0-9a-f]{32}', pending.get('staging', '')),
                'The pending staging path is invalid.')
        return pending
    require(not reading_folder(front, record).exists(),
            'An unrecorded reading folder already exists; preserve it instead of overwriting it.')
    pending = {'run_id': run_id, **record, 'staging': 'data/experience-staging/' + uuid4().hex}
    ledger['pending'] = pending
    tasker.write(safe(root, LEDGER), ledger)
    return pending


def finish_export(root, front, pending, sources):
    record = {key: pending[key] for key in ('folder', 'files')}
    destination = reading_folder(front, record)
    staging = safe(root, pending['staging'])
    if destination.exists():
        require(not staging.exists(), 'Both reading destination and staging exist; preserve them for review.')
        assert_reading_files(front, record)
        return
    staging.mkdir(parents=True, exist_ok=True)
    require({path.name for path in staging.iterdir()}.issubset(READING_FILES), 'Unexpected staging files; preserve them for review.')
    for name, source in sources.items():
        data = source.read_bytes()
        require(hashlib.sha256(data).hexdigest() == pending['files'][name], 'A verified source changed during publication.')
        tasker.write_bytes(safe(root, staging.relative_to(root) / name), data)
    assert_stage_files(root, staging, pending['files'])
    safe(front, Path(record['folder']).parent).mkdir(exist_ok=True)
    reading_folder(front, record)
    atomic_directory_publish(staging, destination)
    assert_reading_files(front, record)


def assert_stage_files(root, staging, expected):
    require({path.name for path in staging.iterdir()} == set(READING_FILES), 'The staged reading inventory changed.')
    for name, fingerprint in expected.items():
        path = safe(root, staging.relative_to(root) / name)
        require(path.is_file() and tasker.sha(path) == fingerprint, 'The staged reading file changed: ' + name)


def publish(run_id=None, output_folder='Collections'):
    root, front = locations()
    with workspace_lock(root):
        ledger = read_ledger(root)
        if run_id is None:
            pointer = safe(root, 'delivery/LATEST.json')
            if not pointer.exists():
                raise tasker.Blocked('No completed delivery is available for reading copies yet.')
            run_id = tasker.read(pointer)['run_id']
        sources, request = verified_sources(root, run_id)
        record = reading_record(sources, request, output_folder)
        previous = ledger['exports'].get(run_id)
        if previous is not None and (previous != record or reading_folder(front, previous).exists()):
            assert_reading_files(front, previous)
            if previous == record and ledger.get('pending') is None:
                return {'run_id': run_id, **record}
        pending = pending_export(root, front, ledger, run_id, record)
        finish_export(root, front, pending, sources)
        if previous is not None and previous != record:
            ledger.setdefault('history', []).append({'run_id': run_id, **previous})
        ledger['exports'][run_id] = record
        ledger.pop('pending', None)
        tasker.write(safe(root, LEDGER), ledger)
        return {'run_id': run_id, **record}


def publication_target(arguments):
    if arguments[0] not in ('new', 'start', 'resume', 'stage', 'demo'):
        return None
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--until', default='deliver')
    parser.add_argument('--run-id')
    known, remaining = parser.parse_known_args(arguments)
    if known.until != 'deliver':
        return None
    if arguments[0] == 'stage' and remaining[1] != 'deliver':
        return None
    if known.run_id is not None:
        return known.run_id
    pointer = safe(ENGINE, 'delivery/LATEST.json')
    return tasker.read(pointer)['run_id'] if pointer.exists() else None


def menu_target(previous):
    current = safe(ENGINE, 'delivery/LATEST.json')
    if not current.exists() or tasker.sha(current) == previous:
        return None
    run_id = tasker.read(current)['run_id']
    if run_id is None or tasker.state(ENGINE, run_id)['status'] != 'complete':
        return None
    return run_id


def delegate(arguments):
    if arguments and arguments[0] in ('new', 'start', 'resume', 'stage', 'demo'):
        if read_ledger(ENGINE).get('pending') is not None:
            raise tasker.Blocked('Finish the pending reading export with publish before continuing this collection.')
    pointer = safe(ENGINE, 'delivery/LATEST.json')
    previous = tasker.sha(pointer) if pointer.exists() else None
    code = tasker.main(arguments)
    if code:
        return code, None
    run_id = publication_target(arguments) if arguments else menu_target(previous)
    if run_id is None:
        return 0, None
    return 0, publish(run_id)


def main(arguments=None):
    locations()
    arguments = list(sys.argv[1:] if arguments is None else arguments)
    if arguments and arguments[0] == 'publish':
        parser = argparse.ArgumentParser(description='Publish a verified collection into the simple reading view.')
        parser.add_argument('--run-id')
        parser.add_argument('--output-folder', choices=OUTPUT_FOLDERS, default='Collections')
        options = parser.parse_args(arguments[1:])
        result = publish(options.run_id, options.output_folder)
    else:
        code, result = delegate(arguments)
        if result is None:
            return code
    print('Reading copies: ' + str(FRONT / result['folder']))
    print('Open Transcripts.txt or Collection report.csv.')
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    try:
        raise SystemExit(main())
    except tasker.Blocked as error:
        print('INCOMPLETE: ' + str(error), file=sys.stderr)
        raise SystemExit(2)
    except KeyboardInterrupt:
        print('Interrupted; preserve pending reading-copy records and retry publish.', file=sys.stderr)
        raise SystemExit(130)
    except Exception as error:
        print('ERROR: ' + str(error), file=sys.stderr)
        raise SystemExit(1)
