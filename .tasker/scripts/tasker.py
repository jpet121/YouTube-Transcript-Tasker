"""Fresh, isolated YouTube transcript collections with explicit stage handoffs."""
from __future__ import annotations
import argparse
from contextlib import contextmanager, suppress
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import importlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import textwrap
import tempfile
import time
from urllib.parse import parse_qs, urlparse
from uuid import uuid4
from collections.abc import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tasker_records import DecisionRecords, workspace_lock, require, utc as now, digest as sha
from tasker_data import PullData

ROOT = Path(__file__).resolve().parents[1]
STAGES = ('discover', 'select', 'collect', 'assemble', 'verify', 'deliver')
# This exact predecessor is retained and regression-checked for unchanged collection semantics.
# Unknown revisions still fail. Existing receipts and source data are never rewritten by an upgrade.
COMPATIBLE_PREDECESSORS = ('6e611df7adea992ca9c9eafb71125d08b3ad1000c4ed1df27be1504e1ca28c26',)
DEPENDENCY_FOLDER = 'deps' if os.name == 'nt' else 'deps-' + sys.platform
sys.path.insert(0, str(ROOT / '.runtime' / DEPENDENCY_FOLDER))


class Blocked(RuntimeError):
    pass


def nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def finite_seconds(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def read(path, default=...):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        if default is ...:
            raise
        return default


def write_bytes(path: Path | str, content: bytes, *,
                replace: Callable[[Path, Path], None] | None = None,
                sleep: Callable[[float], None] | None = None) -> None:
    replace = replace or os.replace
    sleep = sleep or time.sleep
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.' + uuid4().hex + '.tmp')
    temporary.write_bytes(content)
    try:
        # Retry sync-held files seven times, then propagate the final failure.
        for delay in (.1, .2, .4, .8, 1.6, 2, 2):
            try:
                replace(temporary, path)
                return
            except PermissionError:
                sleep(delay)
        replace(temporary, path)
    finally:
        with suppress(OSError):
            temporary.unlink(missing_ok=True)


def text(path, value):
    write_bytes(path, value.encode('utf-8'))


def write(path, value):
    text(path, json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def decisions(root):
    return DecisionRecords(root, write_bytes)


def pull_data(root):
    return PullData(root, STAGES, write_bytes)


def local(root, *parts):
    path = root.joinpath(*parts).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Path escapes the tasker workspace')
    return path


def valid_id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}', value):
        raise ValueError(f'Invalid YouTube video ID: {value!r}')
    return value


def run_directory(root, run_id):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', run_id or ''):
        raise ValueError('Invalid run ID')
    return local(root, 'runs', run_id)


def stage_directory(root, run_id, stage):
    run_directory(root, run_id)
    return local(root, 'stages', f'{STAGES.index(stage)+1:02d}_{stage}', 'output', run_id)


def artifact(root, run_id, stage, filename):
    root = Path(root).resolve()
    return local(root, stage_directory(root, run_id, stage).relative_to(root), filename)


def canonical_channel(url):
    parsed = urlparse(url)
    if parsed.scheme != 'https' or parsed.hostname not in ('youtube.com', 'www.youtube.com') or parsed.username or parsed.port:
        raise ValueError('Use an https://www.youtube.com channel URL')
    path = re.sub(r'/(videos|streams|shorts|featured)/?$', '', parsed.path).rstrip('/')
    if not re.fullmatch(r'/(@[^/\s?#]+|(?:channel|c|user)/[^/\s?#]+)', path):
        raise ValueError('Use a channel URL, not a watch or playlist URL')
    return 'https://www.youtube.com' + path


def canonical_title(value):
    return ' '.join(value.translate(str.maketrans({'’': "'", '‘': "'", '“': '"', '”': '"'})).casefold().split())


def video_id_from_url(value):
    parsed = urlparse(value.strip())
    require(parsed.scheme == 'https' and not parsed.username and not parsed.password and not parsed.port,
            'Use an HTTPS YouTube watch or youtu.be video URL')
    if parsed.hostname == 'youtu.be':
        video_id = parsed.path.removeprefix('/')
    elif parsed.hostname in ('youtube.com', 'www.youtube.com', 'm.youtube.com') and parsed.path == '/watch':
        values = parse_qs(parsed.query).get('v', [])
        video_id = values[0] if len(values) == 1 else None
    else:
        raise ValueError('Use a YouTube watch or youtu.be video URL')
    return valid_id(video_id)


def requested_video_ids(video_urls):
    ids = []
    for value in video_urls or []:
        video_id = video_id_from_url(value)
        require(video_id not in ids, 'The same video was supplied twice; keep one URL per video')
        ids.append(video_id)
    return ids


def scope_mode(request: dict) -> str:
    all_videos = request.get('all_videos', False)
    require(isinstance(all_videos, bool), 'all_videos must be true or false')
    through = request.get('through_title')
    first = request.get('from_title')
    for label, title in (('Last', through), ('First', first)):
        require(title is None or nonempty_string(title), f'{label} video title must be nonempty')
    require(isinstance(request.get('include_live', False), bool), 'include_live must be true or false')
    ids = request.get('video_ids')
    if ids is None:
        ids = []
    require(isinstance(ids, list), 'Named video IDs must be a list')
    for video_id in ids:
        valid_id(video_id)
    require(len(ids) == len(set(ids)), 'Named selection contains duplicate video IDs')
    require(sum((bool(through), bool(all_videos), bool(ids))) == 1,
            'Choose a cutoff/range, explicit named IDs, or all Videos')
    require(not first or through, 'A first title requires a last title')
    if ids:
        return 'named'
    return 'all' if all_videos else 'range'


def scope_description(request: dict) -> str:
    mode = scope_mode(request)
    if mode == 'named':
        return f"exactly {len(request['video_ids'])} named videos (requested order)"
    if mode == 'all':
        # Preserve the wording verified in historical receipts; new runs identify
        # explicit snapshots so 'all' cannot be mistaken for the live channel.
        snapshot = request.get('catalog_snapshot') and request.get('scope_label_version', 1) >= 2
        return 'all Videos' + (' in the supplied catalog snapshot' if snapshot else '')
    first = request.get('from_title') or 'newest'
    return first + ' through ' + request['through_title'] + ' (inclusive)'


def is_short(item: dict) -> bool:
    return item.get('is_short') is True or urlparse(item.get('url') or '').path.startswith('/shorts/')


def event(root, run_id, kind, **details):
    path = run_directory(root, run_id) / 'events.jsonl'
    with path.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps({'utc': now(), 'event': kind, **details}, ensure_ascii=False) + '\n')


def state(root, run_id):
    return read(run_directory(root, run_id) / 'state.json')


def save_state(root, run_id, value):
    value['updated_utc'] = now()
    write(run_directory(root, run_id) / 'state.json', value)


@contextmanager
def locked(root, run_id):
    with workspace_lock(root):
        if pull_data(root).pending(): raise Blocked('Finish the pending data cleanup before collecting or rebuilding')
        path = run_directory(root, run_id) / 'run.lock'
        try:
            with path.open('x', encoding='utf-8') as stream:
                json.dump({'pid': os.getpid(), 'started_utc': now()}, stream)
        except FileExistsError:
            raise ValueError(f'Run is locked. Inspect {path}; remove a stale lock only after confirming its process has stopped.') from None
        try:
            yield
        finally:
            path.unlink(missing_ok=True)


def settings(root):
    value = read(root / '_config' / 'settings.json')
    require(bool(value.get('languages')), 'Configure at least one caption language')
    require(all(isinstance(x, str) and x for x in value['languages']), 'Configure at least one caption language')
    for name in ('request_delay_seconds', 'rate_limit_cooldown_seconds', 'line_width'):
        require(isinstance(value.get(name), (int, float)) and math.isfinite(value[name]) and value[name] >= 0,
                f'Invalid setting: {name}')
    require(value['line_width'] >= 40, 'line_width must be at least 40')
    return value


def new_run(root: Path, channel: str, through_title: str | None = None, all_videos: bool = False,
            include_live: bool = False, catalog: Path | None = None, catalog_data: dict | None = None,
            *, from_title: str | None = None, video_ids: list[str] | None = None,
            video_urls: list[str] | None = None) -> str:
    channel = canonical_channel(channel)
    require(not video_urls or video_ids is None, 'Choose exact video URLs or IDs, not both')
    video_ids = requested_video_ids(video_urls) if video_urls is not None else video_ids
    scope_mode({'through_title': through_title, 'from_title': from_title,
                'all_videos': all_videos, 'video_ids': video_ids, 'include_live': include_live})
    snapshot = read(catalog) if catalog else catalog_data
    if snapshot is not None:
        validate_catalog(snapshot, channel)
    config = settings(root)
    return initialize_run(root, channel, through_title, all_videos, include_live,
                          snapshot, config, from_title, video_ids)


def initialize_run(root, channel, through_title, all_videos, include_live,
                   snapshot, config, from_title, video_ids):
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:8]
    directory = run_directory(root, run_id)
    directory.mkdir(parents=True)
    request = {'schema_version': 1, 'run_id': run_id, 'created_utc': now(), 'channel': channel,
               'through_title': through_title.strip() if through_title else None, 'all_videos': all_videos,
               'include_live': include_live, 'settings': config, 'catalog_snapshot': snapshot is not None,
               'scope_label_version': 2}
    if from_title is not None:
        request['from_title'] = from_title.strip()
    if video_ids:
        request['video_ids'] = list(video_ids)
    write(directory / 'request.json', request)
    if snapshot is not None:
        write(directory / 'inputs' / 'catalog.json', snapshot)
    save_state(root, run_id, {'schema_version': 1, 'run_id': run_id, 'created_utc': request['created_utc'],
                             'status': 'pending', 'stages': {s: {'status': 'pending'} for s in STAGES}})
    recorded_scope = {k: request[k] for k in ('channel', 'through_title', 'from_title', 'video_ids', 'all_videos', 'include_live') if k in request}
    event(root, run_id, 'created', scope=recorded_scope)
    decisions(root).add('Fresh collection scope recorded', 'Explicit collection request; no unstated reason inferred.',
        run_id=run_id, actor='system', kind='scope', after=json.dumps(recorded_scope, ensure_ascii=False),
        files=[f'runs/{run_id}/request.json'])
    print(f'New run: {run_id}', flush=True)
    return run_id


def validate_catalog(catalog: dict, channel: str) -> None:
    require(isinstance(catalog, dict), 'Catalog must be a JSON object')
    require(canonical_channel(catalog.get('channel', '')) == channel, 'Catalog channel differs from requested channel')
    captured = catalog.get('captured_utc')
    try:
        stamp = datetime.fromisoformat(captured.replace('Z', '+00:00')) if isinstance(captured, str) else None
    except ValueError:
        stamp = None
    require(stamp is not None and stamp.utcoffset() == timedelta(0),
            'Catalog needs captured_utc as an explicit UTC timestamp')
    for tab in ('videos', 'streams'):
        require(isinstance(catalog.get(tab), list), f'Catalog is missing the {tab} listing')
        for item in catalog[tab]:
            require(isinstance(item, dict), 'Every catalog item must be an object')
            valid_id(item.get('id'))
            require(nonempty_string(item.get('title')), 'Every catalog item needs a title')
            urls = (f"https://www.youtube.com/watch?v={item['id']}", f"https://www.youtube.com/shorts/{item['id']}")
            require(item.get('url') in urls, 'Every catalog URL must identify its exact video ID canonically')
            require(isinstance(item.get('is_short', False), bool), 'is_short must be true or false when supplied')
            duration = item.get('duration')
            require(duration is None or finite_seconds(duration), 'Invalid catalog duration')


def selected(catalog: dict, request: dict) -> dict:
    mode = scope_mode(request)
    videos = [item for item in catalog['videos'] if not is_short(item)]
    if mode == 'named':
        return selected_named(catalog, request, videos)
    elif mode == 'all':
        chosen = videos
    else:
        return selected_range(catalog, request, videos)
    return selected_entries(catalog, request, chosen)


def selected_named(catalog, request, videos):
    by_id = {item['id']: dict(item, kind='Video') for item in reversed(videos)}
    if request['include_live']:
        completed, _ = live_entries(catalog)
        by_id.update((item['id'], item) for item in completed)
    missing = [video_id for video_id in request['video_ids'] if video_id not in by_id]
    require(not missing, 'Requested video is not in the channel catalog (or is not a completed replay): '
            + ', '.join(missing) + '. No captions were requested.')
    entries = [dict(by_id[video_id], url=f'https://www.youtube.com/watch?v={video_id}') for video_id in request['video_ids']]
    return {'entries': entries, 'excluded_streams': []}


def selected_range(catalog, request, videos):
    # Resolve both endpoints before requesting any captions.
    positions = {}
    for key, label in (('from_title', 'First endpoint'), ('through_title', 'Cutoff')):
        title = request.get(key)
        if title is None:
            positions[key] = 0
            continue
        matches = [i for i, item in enumerate(videos) if canonical_title(item['title']) == canonical_title(title)]
        require(len(matches) == 1,
                f'{label} must match exactly one title; found {len(matches)}. No captions were requested.')
        positions[key] = matches[0]
    start, end = positions['from_title'], positions['through_title']
    require(start <= end, 'First endpoint is older than the last endpoint; no captions were requested')
    return selected_entries(catalog, request, videos[start:end + 1])


def selected_entries(catalog, request, chosen):
    entries = [dict(item, kind='Video') for item in chosen]
    excluded = []
    if request['include_live']:
        completed, excluded = live_entries(catalog)
        entries.extend(completed)
    unique = {}
    for item in entries:
        unique.setdefault(item['id'], dict(item, url=f"https://www.youtube.com/watch?v={item['id']}"))
    require(bool(unique), 'The requested selection is empty')
    return {'entries': list(unique.values()), 'excluded_streams': excluded}


def live_entries(catalog):
    entries, excluded = [], []
    for item in catalog.get('streams', []):
        if is_short(item):
            excluded.append(dict(item, reason='Shorts excluded'))
        elif item.get('live_status') in ('is_live', 'is_upcoming'):
            excluded.append(dict(item, reason=item['live_status']))
        else:
            entries.append(dict(item, kind='Live replay'))
    return entries, excluded


def selection(root, run_id):
    return read(artifact(root, run_id, 'select', 'selection.json'))


def hashes(root, paths):
    root = Path(root).resolve()
    return {p.resolve().relative_to(root).as_posix(): sha(p) for p in sorted(paths) if p.is_file()}


def output_hashes(root, run_id, stage):
    root = Path(root).resolve()
    directory = stage_directory(root, run_id, stage)
    paths = [p for p in directory.rglob('*') if p.is_file() and p.name != 'receipt.json' and p.suffix != '.tmp']
    for path in paths:
        local(root, path.relative_to(root))
    return hashes(root, paths)


def input_hashes(root, run_id, stage):
    paths = [run_directory(root, run_id) / 'request.json']
    paths.append(root / 'stages' / f'{STAGES.index(stage)+1:02d}_{stage}' / 'CONTEXT.md')
    paths.append(root / 'references' / 'FORMATS.md')
    for prior in STAGES[:STAGES.index(stage)]:
        paths.append(artifact(root, run_id, prior, 'receipt.json'))
    if stage == 'discover':
        paths.append(run_directory(root, run_id) / 'inputs' / 'catalog.json')
    if stage in ('assemble', 'verify', 'deliver'):
        paths.extend((run_directory(root, run_id) / 'edits').glob('*.txt'))
    return hashes(root, paths)


# Exact source and contract hashes for receipts created before 1.3.
PUBLIC_ENGINE = {'tasker.py': '5c239ee9bf779250007b5822d2f13f2d992eeb87ba1ea6fce911fc6b9c6188f6',
 'tasker_data.py': '14d5f891c2b429b8e1468c0256deaaed911b60ff7fb4ef58c338db254ca8c8cf',
 'tasker_records.py': 'f295b7f899231095da4fae6dd45c0bf9846db48f330ecc684e2760a30da71c80'}
DESKTOP_ENGINE = {'tasker.py': '0887d63eb7d046d30a256bd0331af1fd24b653a88a97bc3737f7769d9b3edab1',
 'tasker_data.py': '757426de41924ccd4911c751af496cee013702fbb8e3a7011ba01596cad4d25a',
 'tasker_records.py': '2b00db94801845b0db13b0aedeb8ce49c1c56dc2511430691aaa6cb5c5295aa6'}
DESKTOP_SNAPSHOTS = ('3318c4bc9a7f6ec2d09d53b4c51f25a7be8ee22da851b7d208343f01a1adf823', '6e09fd5a4d96e9d4bd812f1195b3a3b8c0e57367cb856c7b296171fd4e0bef5c')
CONTRACT_UPDATES = {'references/FORMATS.md': ('e3ecd2154dc0325d967ed8db426673bd72ad975e58022032ce04b876a48ac6c0',
                           'daa893f71160d380cb39b8cce295f36457160796dc0a18ae9d9ebf8c35f9f734'),
 'stages/01_discover/CONTEXT.md': ('a3329791f0c2262b50fe970f7b07d965ceeda3b80f652ac3e68868cbc2b42028',
                                   'f1cca5cc1fb9bcf311c2fb1f066e7bea246435be84fdd3051c570285d868331d'),
 'stages/02_select/CONTEXT.md': ('32188fe9c3f884f07a538d6a3800774766e80746fff136caa09a5dba5714a23e',
                                 '2d3879f065f3ef277bcecff109568a6d6ad8973de9b83cf171d14a1881e96121'),
 'stages/03_collect/CONTEXT.md': ('cee54f64d3b03d2c656ba1fabbe476f5d3a87bd80032bd253391b2da96b20265',
                                  'a1460f5052b6f21c2e98f43652c9fd8e6cae242acd7504b130a7bc365c0ae79b'),
 'stages/04_assemble/CONTEXT.md': ('3d1632151d4019e7293704c8b0f45fd6765e12979ee340ada90a6fe8036bea61',
                                   '3c2537dbfb025e5a58316c9eb3b10e8cbdf7b84b76873d05d9daf077ec100657'),
 'stages/05_verify/CONTEXT.md': ('15d13854472f6aee33bbac365f81e041dea04f827b3be37fabb405404b57984a',
                                 'b04c77533a6adbf8a3d6beb22e11ae4ec48e3de0a60a03a9ff9c9d126e7aa89a'),
 'stages/06_deliver/CONTEXT.md': ('6ffda4f3a885186bfb99a537980b6160f8766a463d7ba11e93dd9c912d1c17a7',
                                  '488dea45d45731c5f8e0b25c6a5d0ec7e2e7fce4b3217506659ad4d5f9369a5e')}


def receipt_inputs(root, run_id, stage, receipt, changed):
    inputs = input_hashes(root, run_id, stage)
    files = receipt.get('implementation_files')
    if files is None or files == implementation_files():
        return inputs
    prior = receipt['implementation_sha256']
    require(files.get('tasker.py') == prior, changed)
    if files == PUBLIC_ENGINE:
        return inputs
    require(files == (DESKTOP_ENGINE | {'tasker.py': prior}), changed)
    if files != DESKTOP_ENGINE:
        require(prior in DESKTOP_SNAPSHOTS, changed)
        snapshot = local(root, 'references', 'implementations', prior + '.py')
        require(snapshot.is_file() and sha(snapshot) == prior, changed)
    for path, (original, updated) in CONTRACT_UPDATES.items():
        if inputs.get(path) == updated and receipt['inputs'].get(path) == original:
            inputs[path] = original
    return inputs


def check_receipt(root, run_id, stage):
    recorded = state(root, run_id)['stages'][stage].get('receipt_sha256')
    require(recorded == sha(artifact(root, run_id, stage, 'receipt.json')), f'{stage}: stage receipt changed')
    receipt = read(artifact(root, run_id, stage, 'receipt.json'))
    changed = f'{stage}: implementation changed; explicitly rerun affected stages'
    inputs = receipt_inputs(root, run_id, stage, receipt, changed)
    if 'implementation_files' not in receipt and receipt['implementation_sha256'] != sha(Path(__file__)):
        fingerprint = receipt['implementation_sha256']
        require(fingerprint in COMPATIBLE_PREDECESSORS, changed)
        snapshot = local(root, 'references', 'implementations', fingerprint + '.py')
        require(snapshot.is_file(), changed)
        require(sha(snapshot) == fingerprint, changed)
    require(receipt['inputs'] == inputs,
            f'{stage}: input changed; inspect it and explicitly rerun this stage')
    require(receipt['outputs'] == output_hashes(root, run_id, stage),
            f'{stage}: output changed; inspect it and explicitly rerun this stage')


def implementation_files():
    return {name: sha(Path(__file__).parent / name) for name in ('tasker.py', 'tasker_records.py', 'tasker_data.py')}


def mark_complete(root, run_id, stage):
    receipt = {'stage': stage, 'completed_utc': now(), 'implementation_sha256': sha(Path(__file__)),
               'implementation_files': implementation_files(),
               'inputs': input_hashes(root, run_id, stage), 'outputs': output_hashes(root, run_id, stage)}
    write(artifact(root, run_id, stage, 'receipt.json'), receipt)
    value = state(root, run_id)
    value['stages'][stage] = {'status': 'complete', 'receipt_sha256': sha(artifact(root, run_id, stage, 'receipt.json'))}
    value['status'] = 'complete' if all(v['status'] == 'complete' for v in value['stages'].values()) else 'pending'
    value.pop('reason', None)
    save_state(root, run_id, value)
    event(root, run_id, 'stage_complete', stage=stage)


def discover(root, run_id, offline=False):
    request = read(run_directory(root, run_id) / 'request.json')
    snapshot = run_directory(root, run_id) / 'inputs' / 'catalog.json'
    if snapshot.exists():
        catalog = read(snapshot)
    else:
        if offline:
            raise Blocked('Offline discovery requires --catalog with an explicit snapshot')
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import DownloadError
        catalog = {'channel': request['channel'], 'captured_utc': now(), 'ordering': 'newest-first', 'streams': []}
        for tab in ('videos', 'streams') if request['include_live'] else ('videos',):
            try:
                with YoutubeDL({'extract_flat': True, 'quiet': True, 'socket_timeout': 30, 'retries': 1,
                                'extractor_retries': 1}) as ydl:
                    info = ydl.extract_info(f"{request['channel']}/{tab}", download=False)
            except DownloadError as exc:
                raise Blocked(f'Could not list {tab}: {exc}. Check the channel and connection, then resume.') from exc
            require(bool(info), f'Could not enumerate the {tab} tab', Blocked)
            require('entries' in info, f'Could not enumerate the {tab} tab', Blocked)
            catalog[tab] = [dict({k: e.get(k) for k in ('id', 'title', 'duration', 'live_status')},
                                 url=f"https://www.youtube.com/watch?v={valid_id(e.get('id'))}",
                                 is_short=is_short(e)) for e in info['entries'] if e]
    validate_catalog(catalog, request['channel'])
    write(artifact(root, run_id, 'discover', 'catalog.json'), catalog)


def select(root, run_id):
    request = read(run_directory(root, run_id) / 'request.json')
    result = selected(read(artifact(root, run_id, 'discover', 'catalog.json')), request)
    write(artifact(root, run_id, 'select', 'selection.json'), result)
    decisions(root).add('Selection resolved from the saved catalog and requested scope',
        scope_description(request) + '; explicit Live preference, duplicate IDs excluded.',
        run_id=run_id, actor='system', kind='selection', after=f"{len(result['entries'])} unique entries",
        files=[artifact(root, run_id, 'select', 'selection.json').relative_to(root.resolve()).as_posix()])
    show_selection(result)


def show_selection(result: dict) -> None:
    print(f"Selected {len(result['entries'])} video(s), in this order:", flush=True)
    for number, entry in enumerate(result['entries'], 1):
        print(f"  {number}. {entry['title']}\n     {entry['url']}", flush=True)


def validate_caption(data, entry, languages):
    require(data.get('video_id') == entry['id'], 'Caption belongs to a different video')
    language = data.get('language_code', '')
    require(language in languages,
            'Caption language is outside the requested language list')
    require(isinstance(data.get('language'), str) and isinstance(data.get('is_generated'), bool),
            'Caption language/source metadata is missing')
    segments = data.get('segments')
    require(isinstance(segments, list) and bool(segments), 'Caption has no segments')
    prior = -1
    for segment in segments:
        require(nonempty_string(segment.get('text')), 'Caption segment has no text')
        for field in ('start', 'duration'):
            require(finite_seconds(segment.get(field)), 'Caption times must be finite, nonnegative seconds')
        require(segment['start'] >= prior, 'Caption timestamps are not ordered')
        prior = segment['start']
    require(segments[0]['start'] <= 30, 'Caption starts unexpectedly late; inspect for truncation')
    duration = entry.get('duration') or 0
    if duration:
        ending = max(s['start'] + s['duration'] for s in segments)
        require(ending >= duration - min(180, duration * .2), 'Caption ends unexpectedly early; inspect for truncation')
        require(ending <= duration + 10, 'Caption timestamps extend beyond the selected video duration')
    return data


def cache_path(root, entry, languages=None):
    directory = local(root, 'cache', 'captions', entry['id'])
    candidates = sorted(directory.glob('*.json'), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in candidates:
        if not re.fullmatch(r'[a-f0-9]{64}', path.stem) or sha(path) != path.stem:
            raise ValueError(f'Caption cache changed: {path}')
    return next((p for p in candidates if languages is None or read(p).get('language_code') in languages), None)


def save_caption(root, run_id, entry, raw):
    request = read(run_directory(root, run_id) / 'request.json')
    data = validate_caption(json.loads(raw.decode('utf-8-sig')), entry, request['settings']['languages'])
    fingerprint = hashlib.sha256(raw).hexdigest()
    cache = local(root, 'cache', 'captions', entry['id'], fingerprint + '.json')
    if cache.exists() and sha(cache) != fingerprint:
        raise ValueError('Existing caption cache is corrupt')
    destination = artifact(root, run_id, 'collect', 'captions/' + entry['id'] + '.json')
    if destination.exists() and sha(destination) != fingerprint:
        raise ValueError('Original run caption differs; preserve it and use a text override for corrections')
    manifest_path = artifact(root, run_id, 'collect', 'caption-manifest.json')
    manifest = read(manifest_path) if manifest_path.exists() else {}
    if entry['id'] in manifest and manifest[entry['id']]['sha256'] != fingerprint:
        raise ValueError('Caption manifest fingerprint changed')
    if not cache.exists():
        write_bytes(cache, raw)
    if not destination.exists():
        write_bytes(destination, raw)
    manifest[entry['id']] = {'sha256': fingerprint, 'language': data['language'],
                            'segments': len(data['segments']), 'source': data.get('source', 'YouTube captions')}
    write(manifest_path, manifest)


def network_caption(entry, config):
    from requests import Session
    from requests.adapters import HTTPAdapter
    from youtube_transcript_api import YouTubeTranscriptApi
    class TimedAdapter(HTTPAdapter):
        def send(self, request, **kwargs):
            kwargs['timeout'] = (10, 30)
            return super().send(request, **kwargs)
    with Session() as session:
        session.mount('https://', TimedAdapter())
        result = YouTubeTranscriptApi(http_client=session).fetch(entry['id'], languages=config['languages'])
        return {'video_id': result.video_id, 'language': result.language, 'language_code': result.language_code,
                'is_generated': result.is_generated, 'source': 'YouTube public captions', 'segments': result.to_raw_data()}


def collect(root: Path, run_id: str, offline: bool = False, *,
            caption_fetcher: Callable[[dict, dict], dict] | None = None) -> None:
    config = read(run_directory(root, run_id) / 'request.json')['settings']
    entries = selection(root, run_id)['entries']
    report = {'selected': len(entries), 'entries': [], 'updated_utc': now(), 'completed': 0}
    progress = {'calls': 0, 'failures': 0, 'stopped': None}
    for index, entry in enumerate(entries, 1):
        row = {'id': entry['id'], 'title': entry['title'], 'status': 'pending'}
        report['entries'].append(row)
        try:
            collect_entry(root, run_id, entry, config, row, progress, offline,
                          index, len(entries), caption_fetcher or network_caption)
        except ValueError as exc:
            row.update(status='failed', error=str(exc))
            raise
        except Exception as exc:
            record_retrieval_failure(root, config, row, progress, exc)
        finally:
            report['completed'] += row['status'] == 'ok'
            report['updated_utc'] = now()
            write(artifact(root, run_id, 'collect', 'report.json'), report)
    if report['completed'] != len(entries):
        assemble(root, run_id, preview=True)
        raise Blocked((progress['stopped'] or f"Collected {report['completed']}/{len(entries)}") +
                      '; incomplete documents: collect output/partial/LATEST.json; see docs/BROWSER-FALLBACK.md')
    partial = artifact(root, run_id, 'collect', 'partial/LATEST.json')
    if partial.exists():
        write(partial, {'status': 'superseded', 'run_id': run_id, 'updated_utc': now(),
                        'reason': 'All selected captions now saved. Use the verified delivery after resume completes.'})


def record_retrieval_failure(root, config, row, progress, exc):
    progress['failures'] += 1
    row.update(status='failed', error=f'{type(exc).__name__}: {str(exc)[:1200]}')
    if type(exc).__name__ in ('IpBlocked', 'RequestBlocked'):
        until = datetime.now(timezone.utc) + timedelta(seconds=config['rate_limit_cooldown_seconds'])
        write(root / 'cache' / 'network-state.json', {'not_before_utc': until.isoformat(), 'reason': type(exc).__name__})
        progress['stopped'] = 'YouTube restricted direct caption requests; progress is saved. See docs/BROWSER-FALLBACK.md'
    elif progress['failures'] >= 3:
        progress['stopped'] = 'Stopped after three consecutive retrieval errors; progress is saved'


def collect_entry(root, run_id, entry, config, row, progress, offline, index, total, fetcher):
    destination = artifact(root, run_id, 'collect', 'captions/' + entry['id'] + '.json')
    cached = cache_path(root, entry, config['languages'])
    raw = None
    if cached:
        raw = cached.read_bytes()
    if destination.exists():
        raw = destination.read_bytes()
        fingerprint = hashlib.sha256(raw).hexdigest()
        require(cached is not None, 'Run caption has no matching integrity-checked cache object')
        require(local(root, 'cache', 'captions', entry['id'], fingerprint + '.json').exists(),
                'Run caption has no matching integrity-checked cache object')
    if raw is None:
        stopped = progress['stopped']
        if offline:
            stopped = 'No saved caption; offline mode makes no caption requests'
        if stopped:
            row.update(status='missing', error=stopped)
            return
        network_state = root / 'cache' / 'network-state.json'
        cooldown = read(network_state, {'not_before_utc': now()})
        if datetime.fromisoformat(cooldown['not_before_utc']) > datetime.now(timezone.utc):
            progress['stopped'] = 'Direct requests are cooling down; use the normal browser transcript panel or resume after the saved cooldown'
            row.update(status='missing', error=progress['stopped'])
            return
        if progress['calls']:
            time.sleep(config['request_delay_seconds'])
        print(f"[{index}/{total}] Fetching {entry['title']}", flush=True)
        progress['calls'] += 1
        raw = (json.dumps(fetcher(entry, config), ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')
    save_caption(root, run_id, entry, raw)
    row['status'] = 'ok'
    progress['failures'] = 0


def render(entry, data, override, width):
    body = override.read_text(encoding='utf-8-sig') if override.exists() else ' '.join(s['text'] for s in data['segments'])
    body = ' '.join(body.split())
    if not body:
        raise ValueError('Transcript text is empty')
    source = 'automatic' if data['is_generated'] else 'creator supplied'
    note = 'Human text override; original captions preserved' if override.exists() else 'Original caption wording; whitespace normalized'
    return (f"{entry['title']}\n{entry['url']}\nType: {entry['kind']}\n"
            f"Captions: {data['language']} ({source})\nText: {note}\n\n" +
            textwrap.fill(body, width=int(width), break_long_words=False, break_on_hyphens=False) + '\n')


def caption_gaps(data):
    # The panel infers duration from the next timestamp, so compare starts there.
    panel = data.get('source') == 'YouTube transcript panel'
    gaps = []
    covered = 0
    for index, segment in enumerate(data['segments']):
        start = segment['start']
        if index and start - covered > 30:
            gaps.append([round(covered, 3), round(start, 3)])
        covered = max(covered, start if panel else start + segment['duration'])
    return gaps


def assembly(root, run_id):
    gaps = {}
    request = read(run_directory(root, run_id) / 'request.json')
    chosen = selection(root, run_id)
    entries = chosen['entries']
    manifest_path = artifact(root, run_id, 'collect', 'caption-manifest.json')
    manifest = read(manifest_path, {})
    edits = run_directory(root, run_id) / 'edits'
    for path in edits.glob('*.txt'):
        require(path.stem in {e['id'] for e in entries}, f'Text override is outside this selection: {path.name}')
    blocks = ['YOUTUBE TRANSCRIPTS', f"Run: {run_id}", f"Channel: {request['channel']}",
              'Selection: ' + scope_description(request),
              f"Live replays requested: {request['include_live']}", '']
    documents, rows = {}, []
    for index, entry in enumerate(entries, 1):
        caption = artifact(root, run_id, 'collect', 'captions/' + entry['id'] + '.json')
        override = edits / (entry['id'] + '.txt')
        row = {'id': entry['id'], 'kind': entry['kind'], 'title': entry['title'], 'url': entry['url']}
        blocks += ['=' * 110, f'{index:03d} / {len(entries):03d}']
        if caption.exists():
            fingerprint = sha(caption)
            require(manifest.get(entry['id'], {}).get('sha256') == fingerprint, 'Original caption fingerprint changed: ' + entry['id'])
            data = validate_caption(read(caption), entry, request['settings']['languages'])
            intervals = caption_gaps(data)
            if intervals:
                gaps[entry['id']] = intervals
            documents[entry['id']] = render(entry, data, override, request['settings']['line_width'])
            blocks.append(documents[entry['id']].rstrip())
            row.update(status='ok', language=data['language'], segments=len(data['segments']), caption_sha256=fingerprint,
                       override_sha256=sha(override) if override.exists() else '')
        else:
            blocks.extend([entry['title'], entry['url'], 'TRANSCRIPT MISSING'])
            row.update(status='missing')
        rows.append(row)
        blocks.append('')
    if len(documents) != len(rows):
        blocks.insert(0, 'INCOMPLETE PREVIEW — missing captions; not verified or delivered.\n')
    return '\n'.join(blocks) + '\n', documents, rows, gaps


def assemble(root: Path, run_id: str, *, preview: bool = False) -> None:
    combined, documents, rows, gaps = assembly(root, run_id)
    partial = stage_directory(root, run_id, 'collect') / 'partial'
    if preview:
        version = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid4().hex[:8]
        out = partial / version
    else:
        out = stage_directory(root, run_id, 'assemble')
    text(out / 'Combined transcripts.txt', combined)
    for video_id, document in documents.items():
        text(out / 'individual' / (video_id + '.txt'), document)
    stream = io.StringIO(newline='')
    fields = ['id', 'kind', 'title', 'url', 'status', 'language', 'segments', 'caption_sha256', 'override_sha256']
    if gaps:
        fields.append('review_gaps_seconds')
        print('Review possible caption gaps in Collection report.csv: ' + ', '.join(gaps), flush=True)
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    for row in rows:
        intervals = gaps.get(row['id'])
        if intervals:
            warning = ', '.join(f'{start}-{end}' for start, end in intervals)
            writer.writerow(dict(row, review_gaps_seconds=warning))
        else:
            writer.writerow(row)
    text(out / 'Collection report.csv', '\ufeff' + stream.getvalue())
    write(out / 'provenance.json', {'run_id': run_id, 'entries': rows,
                                   'excluded_streams': selection(root, run_id)['excluded_streams']})
    if preview:
        write(partial / 'LATEST.json', {'status': 'incomplete', 'run_id': run_id, 'created_utc': now(),
              'directory': out.relative_to(root.resolve()).as_posix(), 'selected': len(rows),
              'missing': [row['id'] for row in rows if row['status'] != 'ok']})


def verification(root, run_id):
    check_prior_stages(root, run_id, STAGES[:4])
    request = read(run_directory(root, run_id) / 'request.json')
    expected_selection = selected(read(artifact(root, run_id, 'discover', 'catalog.json')), request)
    actual_selection = selection(root, run_id)
    require(actual_selection == expected_selection, 'Saved selection differs from the approved channel and boundary')
    combined, documents, rows, gaps = assembly(root, run_id)
    if any(r['status'] != 'ok' for r in rows):
        raise Blocked('Some selected captions are missing')
    out = stage_directory(root, run_id, 'assemble')
    require((out / 'Combined transcripts.txt').read_text(encoding='utf-8') == combined,
            'Combined text differs from its original captions or explicit overrides')
    require({p.stem for p in (out / 'individual').glob('*.txt')} == set(documents),
            'Individual transcript inventory differs from the selection')
    for video_id, document in documents.items():
        require((out / 'individual' / (video_id + '.txt')).read_text(encoding='utf-8') == document,
                'Individual transcript differs: ' + video_id)
    require(read(out / 'provenance.json')['entries'] == rows, 'Provenance differs from original caption hashes')
    return {'ok': True, 'run_id': run_id, 'verified_utc': now(), 'selected': len(rows),
            'videos': sum(r['kind'] == 'Video' for r in rows), 'live_replays': sum(r['kind'] == 'Live replay' for r in rows),
            'excluded_streams': actual_selection['excluded_streams'], 'missing': [], 'duplicate_ids': 0,
            'combined_sha256': sha(out / 'Combined transcripts.txt'),
            'caption_gaps': gaps,
            'checks': ['exact scope and order', 'stage input/output hashes', 'unique video IDs',
                       'all selected caption sources', 'timing sanity and obvious truncation',
                       'all rendered words against captions or recorded overrides', 'individual file inventory', 'provenance hashes']}


def verify_stage(root, run_id):
    write(artifact(root, run_id, 'verify', 'Verification.json'), verification(root, run_id))


def deliver(root, run_id):
    report = read(artifact(root, run_id, 'verify', 'Verification.json'))
    if not report['ok']:
        raise Blocked('Verification did not pass')
    verification(root, run_id)
    out = stage_directory(root, run_id, 'deliver')
    sources = {'Combined transcripts.txt': artifact(root, run_id, 'assemble', 'Combined transcripts.txt'),
               'Collection report.csv': artifact(root, run_id, 'assemble', 'Collection report.csv'),
               'provenance.json': artifact(root, run_id, 'assemble', 'provenance.json'),
               'Verification.json': artifact(root, run_id, 'verify', 'Verification.json'),
               'selection.json': artifact(root, run_id, 'select', 'selection.json'),
               'request.json': run_directory(root, run_id) / 'request.json'}
    for name, source in sources.items():
        write_bytes(out / name, source.read_bytes())
    fingerprints = {name: sha(out / name) for name in sources}
    text(out / 'SHA256SUMS.txt', ''.join(f'{value}  {name}\n' for name, value in fingerprints.items()))
    fingerprints['SHA256SUMS.txt'] = sha(out / 'SHA256SUMS.txt')
    write(out / 'delivery.json', {'run_id': run_id, 'delivered_utc': now(), 'files': fingerprints})
    write(root / 'delivery' / 'LATEST.json', {'run_id': run_id, 'directory': out.relative_to(root.resolve()).as_posix(),
                                            'manifest_sha256': sha(out / 'delivery.json')})


FUNCTIONS = {'select': select, 'assemble': assemble,
             'verify': verify_stage, 'deliver': deliver}


def check_prior_stages(root, run_id, stages):
    value = state(root, run_id)
    for prior in stages:
        require(value['stages'][prior]['status'] == 'complete', f'Complete {prior} first')
        check_receipt(root, run_id, prior)


def execute(root: Path, run_id: str, stage: str, offline: bool = False, *,
            caption_fetcher: Callable[[dict, dict], dict] | None = None) -> None:
    value = state(root, run_id)
    check_prior_stages(root, run_id, STAGES[:STAGES.index(stage)])
    value['stages'][stage]['status'] = 'running'
    value['status'] = 'running'
    save_state(root, run_id, value)
    event(root, run_id, 'stage_started', stage=stage)
    try:
        if stage == 'collect':
            collect(root, run_id, offline, caption_fetcher=caption_fetcher)
        elif stage == 'discover':
            discover(root, run_id, offline)
        else:
            FUNCTIONS[stage](root, run_id)
        mark_complete(root, run_id, stage)
    except BaseException as exc:
        value = state(root, run_id)
        value['stages'][stage]['status'] = 'blocked' if isinstance(exc, Blocked) else 'failed'
        value['status'] = 'blocked' if isinstance(exc, Blocked) else 'failed'
        value['reason'] = str(exc) or type(exc).__name__
        save_state(root, run_id, value)
        event(root, run_id, 'stage_stopped', stage=stage, reason=value['reason'])
        raise


def pipeline(root: Path, run_id: str, offline: bool = False, until: str = 'deliver',
             review_selection: bool = False, *,
             caption_fetcher: Callable[[dict, dict], dict] | None = None) -> dict:
    with locked(root, run_id):
        inspect_resume_decisions(root, run_id)
        for stage in STAGES[:STAGES.index(until) + 1]:
            if state(root, run_id)['stages'][stage]['status'] == 'complete':
                check_receipt(root, run_id, stage)
                continue
            if stage == 'collect' and review_selection:
                confirm_selection(root, run_id)
            print(f'Running {stage}', flush=True)
            execute(root, run_id, stage, offline, caption_fetcher=caption_fetcher)
    return state(root, run_id)


def inspect_resume_decisions(root, run_id):
    workspace_assessment = decisions(root).check()
    if workspace_assessment['changes']:
        print('Unexplained workspace changes: ' + ', '.join(v['path'] for v in workspace_assessment['changes']), flush=True)
    if workspace_assessment.get('ledger_changed_outside_recorder'):
        print('Workspace decision log was manually changed; review and explicitly acknowledge it.', flush=True)
    assessment = decisions(root).check(run_id)
    if not assessment['baseline_exists']:
        decisions(root).add('Decision baseline established for an existing pull',
            'Pre-existing choices are not inferred; this baseline only enables future byte-change comparisons.',
            run_id=run_id, actor='system', kind='baseline')
    elif assessment['changes']:
        print('Unexplained input changes: ' + ', '.join(v['path'] for v in assessment['changes']), flush=True)
    if assessment.get('ledger_changed_outside_recorder'):
        print('Run decision log was manually changed; review and explicitly acknowledge it.', flush=True)


def confirm_selection(root, run_id):
    show_selection(selection(root, run_id))
    try:
        proceed = input('Collect these exact entries? [y/N]: ').strip().casefold() in ('y', 'yes')
    except (EOFError, KeyboardInterrupt):
        proceed = False
    if not proceed:
        raise Blocked(f'Selection saved; no captions requested. Review status or resume --run-id {run_id} --review-selection.')


def rerun_stage(root, run_id, stage, offline=False):
    with locked(root, run_id):
        assessment = decisions(root).check(run_id)
        if assessment['changes']:
            decisions(root).add(f'Input changes observed before explicit {stage} rerun',
                'Reason not supplied. Record a correction/decision to explain these changes.',
                run_id=run_id, actor='system', kind='change-observed', status='proposed',
                files=[v['path'] for v in assessment['changes']])
        value = state(root, run_id)
        check_prior_stages(root, run_id, STAGES[:STAGES.index(stage)])
        history = run_directory(root, run_id) / 'history' / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid4().hex[:8])
        for affected in STAGES[STAGES.index(stage):]:
            folder = stage_directory(root, run_id, affected)
            if folder.exists():
                shutil.copytree(folder, history / affected)
        for affected in STAGES[STAGES.index(stage):]:
            value['stages'][affected] = {'status': 'pending' if affected == stage else 'stale'}
        value['status'] = 'pending'
        save_state(root, run_id, value)
        event(root, run_id, 'explicit_rerun', stage=stage)
        execute(root, run_id, stage, offline)


def import_caption(root, run_id, path):
    with locked(root, run_id):
        check_receipt(root, run_id, 'discover')
        check_receipt(root, run_id, 'select')
        raw = path.read_bytes()
        data = json.loads(raw.decode('utf-8-sig'))
        entry = next((e for e in selection(root, run_id)['entries'] if e['id'] == data.get('video_id')), None)
        if entry is None:
            raise ValueError('Imported caption is outside this run selection')
        existing = artifact(root, run_id, 'collect', 'captions/' + entry['id'] + '.json')
        if existing.exists() and existing.read_bytes() == raw:
            return {'imported': entry['id'], 'status': 'already present'}
        save_caption(root, run_id, entry, raw)
        value = state(root, run_id)
        for stage in STAGES[2:]:
            value['stages'][stage] = {'status': 'pending' if stage == 'collect' else 'stale'}
        value['status'] = 'pending'
        save_state(root, run_id, value)
        event(root, run_id, 'browser_caption_imported', video_id=entry['id'], sha256=hashlib.sha256(raw).hexdigest())
        return {'imported': entry['id'], 'status': 'saved; resume to continue'}


def latest(root, incomplete=False):
    candidates = []
    for path in (root / 'runs').glob('*/state.json'):
        value = read(path)
        if not incomplete or value['status'] != 'complete':
            candidates.append(value)
    if not candidates:
        return None
    return max(candidates, key=lambda value: value['created_utc'])['run_id']


def status(root, run_id=None):
    run_id = run_id or latest(root)
    if not run_id:
        return {'status': 'empty', 'message': 'Ready for a fresh collection. No runs have been created.',
                'workspace_decision_changes': decisions(root).check()}
    value = state(root, run_id)
    if value['status'] == 'complete':
        try:
            for stage in STAGES:
                check_receipt(root, run_id, stage)
        except (ValueError, OSError, KeyError) as exc:
            value = dict(value, status='integrity_changed', reason=str(exc))
    value['decision_changes'] = decisions(root).check(run_id)
    value['workspace_decision_changes'] = decisions(root).check()
    return value


def doctor(root):
    libraries = {}
    for name in ('yt_dlp', 'youtube_transcript_api'):
        try:
            importlib.import_module(name)
            libraries[name] = 'available'
        except ImportError:
            libraries[name] = 'missing; run setup'
    return {'python': sys.version.split()[0], 'interpreter': sys.executable,
            'python_supported': sys.version_info >= (3, 10), 'libraries': libraries,
            'root': str(root), 'production_runs': len(list((root / 'runs').glob('*/state.json'))),
            'browser_fallback': 'Requires a browser-capable AI operator; see docs/BROWSER-FALLBACK.md'}


def prepare_existing_data(root: Path, policy: str | None = None, confirmation: str | None = None,
                          reason: str = 'Not supplied.', interactive: bool = False, *,
                          keep_actor: str = 'user') -> None:
    manager = pull_data(root)
    require(not manager.pending(), 'Cleanup is pending; inspect data list and finish that recorded action first', Blocked)
    rows = manager.active()
    if not rows:
        return
    if policy is None:
        require(interactive, 'Existing pulls found. Choose --existing-data keep, archive, or delete-all. Archive/delete also require the exact data-plan --confirm token.', Blocked)
        policy = choose_existing_data(rows)
    if policy == 'keep':
        decisions(root).add('Keep existing pulls before a fresh collection', reason, actor=keep_actor, kind='data-management',
            before=', '.join(row['run_id'] for row in rows), after='Existing active pull data retained')
        return
    require(policy in ('archive', 'delete-all'), 'Invalid existing-data policy')
    action = 'archive' if policy == 'archive' else 'delete'
    if interactive and confirmation is None:
        confirmation = confirm_existing_data(root, manager.plan(action, all_runs=True))
    manager.apply(action, all_runs=True, confirm=confirmation, reason=reason)


def choose_existing_data(rows):
    print(f'Existing active pulls: {len(rows)}')
    for row in rows:
        print(f"  {row['run_id']} | {row['channel']} | {row['status']}")
    print('1. Archive existing pull(s), verify, then clear active data\n'
          + ('2. Delete this pull\n' if len(rows) == 1 else '2. Delete ALL active pulls\n')
          + '3. Keep existing pulls\n0. Cancel new pull')
    try:
        choice = input('Data choice [0]: ').strip()
    except (EOFError, KeyboardInterrupt):
        raise Blocked('Cancelled; existing pull data preserved') from None
    policy = {'1': 'archive', '2': 'delete-all', '3': 'keep'}.get(choice)
    if not policy:
        raise Blocked('Cancelled; existing pull data preserved')
    return policy


def confirm_existing_data(root, plan):
    print(f"{plan['action'].upper()}: {len(plan['run_ids'])} active pull(s), {plan['file_count']} managed files, {plan['bytes']} bytes.")
    print('Affected runs: ' + ', '.join(plan['run_ids']))
    print('Workspace: ' + str(root.resolve()))
    print('Affected files (relative to this workspace):')
    for name in plan['files']:
        print('  ' + name)
    print('Archives and program/configuration are preserved. Archive creation is verified before active removal.')
    print('Type this exact token to confirm: ' + plan['confirmation_token'])
    try:
        confirmation = input('Confirmation (blank cancels): ').strip()
    except (EOFError, KeyboardInterrupt):
        raise Blocked('Cancelled; existing pull data preserved') from None
    if confirmation != plan['confirmation_token']:
        raise Blocked('Cancelled; confirmation did not match; existing data preserved')
    return confirmation


def menu():
    print('YouTube Transcript Tasker - fresh collections\n1. New collection\n2. Resume latest incomplete run\n3. Status\n4. Verify latest run\n5. Doctor\n6. Setup dependencies\n7. Fictional offline demo\n0. Exit')
    choice = input('Choose: ').strip()
    if choice == '0':
        return 0
    if choice == '1':
        return menu_new()
    command = {'2': 'resume', '3': 'status', '4': 'verify', '5': 'doctor', '6': 'setup', '7': 'demo'}.get(choice)
    require(bool(command), 'Choose one of the listed menu items')
    return main([command] + (['--review-selection'] if command == 'resume' else []))


def menu_new():
    channel = input('Channel URL: ').strip()
    arguments = ['new', '--channel', channel, '--until', 'select'] + menu_scope()
    if input('Include completed Live replays? [y/N]: ').strip().casefold() in ('y', 'yes'):
        arguments.append('--include-live')
    main(arguments, interactive=True)
    run_id = latest(ROOT)
    count = len(selection(ROOT, run_id)['entries'])
    if input(f'Collect these {count} transcript(s)? [y/N]: ').strip().casefold() not in ('y', 'yes'):
        print(f'Selection saved as {run_id}. No captions requested. Resume this run when ready.')
        return 0
    return main(['resume', '--run-id', run_id], interactive=True)


def menu_scope():
    mode = input('Selection: 1 exact URLs; 2 newest through title; 3 all Videos; 4 bounded range; 5 exact IDs [1]: ').strip() or '1'
    if mode == '1':
        return menu_video_urls()
    if mode == '3':
        return ['--all']
    if mode == '5':
        ids = input('Exact video IDs, separated by spaces, in delivery order: ').split()
        require(bool(ids), 'Enter at least one exact video ID')
        return [argument for video_id in ids for argument in ('--video-id', video_id)]
    require(mode in ('2', '4'), 'Choose a listed selection mode')
    arguments = []
    if mode == '4':
        first = input('Exact first video title: ').strip()
        require(bool(first), 'Cancelled: an exact first title is required', Blocked)
        arguments.extend(['--from-title=' + first])
    last = input('Exact last video title: ').strip()
    require(bool(last), 'Cancelled: an exact cutoff title is required', Blocked)
    return arguments + ['--through-title=' + last]


def menu_video_urls():
    print('Paste one video URL per line. Leave a blank line when finished.')
    urls = []
    while value := input('Video URL: ').strip():
        urls.append(value)
    require(bool(urls), 'Cancelled: no video URLs supplied; no collection created', Blocked)
    requested_video_ids(urls)
    return [argument for url in urls for argument in ('--video-url', url)]


def parse_cli(arguments):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('doctor', 'setup', 'demo'):
        sub.add_parser(name)
    for name in ('status', 'verify', 'resume', 'stage', 'import-caption'):
        child = sub.add_parser(name)
        child.add_argument('--run-id')
        if name in ('resume', 'stage'):
            child.add_argument('--offline', action='store_true')
        if name == 'resume':
            child.add_argument('--until', choices=STAGES, default='deliver')
            child.add_argument('--review-selection', action='store_true', help='Review exact saved titles before collecting')
        if name == 'stage':
            child.add_argument('stage', choices=STAGES)
        if name == 'import-caption':
            child.add_argument('--file', type=Path, required=True)

    configure_new_command(sub)
    configure_decision_command(sub)
    configure_data_command(sub)
    return parser.parse_args(arguments)


def configure_new_command(sub):
    start = sub.add_parser('new', aliases=['start'], help='Create a fresh collection (start remains a compatibility alias)')
    start.add_argument('--channel', required=True)
    scope = start.add_mutually_exclusive_group(required=True)
    scope.add_argument('--through-title')
    scope.add_argument('--all', action='store_true', dest='all_videos')
    scope.add_argument('--video-id', action='append', dest='video_ids', help='Exact Video ID; repeat in requested order')
    scope.add_argument('--video-url', action='append', dest='video_urls', help='Exact HTTPS watch URL; repeat in requested order')
    start.add_argument('--from-title', help='First title of an inclusive range; requires --through-title')
    start.add_argument('--include-live', action='store_true')
    start.add_argument('--catalog', type=Path)
    start.add_argument('--offline', action='store_true')
    start.add_argument('--until', choices=STAGES, default='deliver')
    start.add_argument('--review-selection', action='store_true', help='Ask before captions; declining keeps a resumable selection')
    start.add_argument('--existing-data', choices=('keep', 'archive', 'delete-all'))
    start.add_argument('--confirm', help='Exact token from data plan for archive/delete')
    start.add_argument('--reason', default='Not supplied.')


def configure_decision_command(sub):
    decision = sub.add_parser('decision', help='Record decisions/corrections or inspect unexplained input changes')
    decision.add_argument('operation', choices=('add', 'check', 'show'))
    decision.add_argument('--run-id')
    decision.add_argument('--what')
    decision.add_argument('--why', default='Not supplied.')
    decision.add_argument('--kind', default='decision', choices=('decision', 'correction', 'change-observed'))
    decision.add_argument('--actor', default='user', choices=('user', 'agent', 'system'))
    decision.add_argument('--before', default='')
    decision.add_argument('--after', default='')
    decision.add_argument('--rejected', default='Not discussed.')
    decision.add_argument('--supersedes', default='')
    decision.add_argument('--status', default='recorded', choices=('recorded', 'proposed'))
    decision.add_argument('--files', nargs='*', default=[])
    decision.add_argument('--accept-log-change', action='store_true', help='Explicitly acknowledge a reviewed manual log edit, with --why')


def configure_data_command(sub):
    data = sub.add_parser('data', help='Preview, archive or delete active pull data')
    data.add_argument('operation', choices=('list', 'plan', 'archive', 'delete', 'verify-archive', 'finish'))
    data.add_argument('--action', choices=('archive', 'delete'))
    data.add_argument('--run-id')
    data.add_argument('--all', action='store_true', dest='all_runs')
    data.add_argument('--confirm')
    data.add_argument('--reason', default='Not supplied.')
    data.add_argument('--archive')
    data.add_argument('--transaction')


def command_data(root, args):
    manager = pull_data(root)
    if args.operation == 'list':
        return manager.list()
    if args.operation == 'plan':
        return manager.plan(args.action, run_id=args.run_id, all_runs=args.all_runs)
    if args.operation == 'verify-archive':
        require(bool(args.archive), 'Provide --archive with a saved archive path')
        return manager.verify_archive(args.archive)
    if args.operation == 'finish':
        return manager.finish(args.transaction, args.confirm)
    return manager.apply(args.operation, run_id=args.run_id, all_runs=args.all_runs, confirm=args.confirm, reason=args.reason)


def command_decision(root, args):
    records = decisions(root)
    if args.operation == 'check':
        return records.check(args.run_id)
    if args.operation == 'show':
        ledger, _ = records.locations(args.run_id)
        return {'scope': args.run_id or 'workspace',
                'text': ledger.read_text(encoding='utf-8') if ledger.exists() else 'No decisions recorded yet.'}
    require(bool(args.what), 'decision add requires --what')
    return records.add(args.what, args.why, run_id=args.run_id, kind=args.kind, actor=args.actor,
        before=args.before, after=args.after, rejected=args.rejected, files=args.files,
        supersedes=args.supersedes, status=args.status, accept_log_change=args.accept_log_change)


def command_demo(root):
    print('Fictional offline demo: no accounts, AI, downloads or cleanup.', flush=True)
    folder = root / 'examples' / 'offline'
    catalog = read(folder / 'catalog.json')
    captions = read(folder / 'captions.json')
    channel = canonical_channel(catalog['channel'])
    validate_catalog(catalog, channel)
    entries = selected(catalog, {'all_videos': True, 'include_live': False})['entries']
    for entry in entries:
        validate_caption(captions[entry['id']], entry, settings(root)['languages'])
    with workspace_lock(root):
        prepare_existing_data(root, 'keep', reason='Fictional offline demo preserves all existing pulls.', keep_actor='system')
        run_id = new_run(root, channel, all_videos=True, catalog_data=catalog)
        pipeline(root, run_id, offline=True, until='select')
        with tempfile.TemporaryDirectory(prefix='tasker-fictional-captions-') as temporary:
            for entry in entries:
                path = Path(temporary) / (entry['id'] + '.json')
                write(path, captions[entry['id']])
                import_caption(root, run_id, path)
        return pipeline(root, run_id, offline=True)


def command_new(root, args, interactive):
    # Capture supplied inputs before approved cleanup can remove their old location.
    channel = canonical_channel(args.channel)
    video_ids = requested_video_ids(args.video_urls) if args.video_urls is not None else args.video_ids
    requested_scope = {'through_title': args.through_title, 'from_title': args.from_title,
                       'all_videos': args.all_videos, 'video_ids': video_ids, 'include_live': args.include_live}
    scope_mode(requested_scope)
    settings(root)
    snapshot = read(args.catalog) if args.catalog else None
    if snapshot is not None:
        validate_catalog(snapshot, channel)
        selected(snapshot, requested_scope)
    with workspace_lock(root):
        prepare_existing_data(root, args.existing_data, args.confirm, args.reason,
                              sys.stdin.isatty() if interactive is None else interactive)
        run_id = new_run(root, channel, args.through_title, args.all_videos, args.include_live,
                         catalog_data=snapshot, from_title=args.from_title, video_ids=video_ids)
        return pipeline(root, run_id, args.offline, args.until, args.review_selection)


def command_run(root, args):
    if args.command == 'status':
        return status(root, args.run_id)
    run_id = args.run_id or latest(root, incomplete=args.command == 'resume')
    if run_id is None:
        return {'status': 'empty', 'message': 'No incomplete run to resume' if args.command == 'resume' else 'No run exists yet'}
    if args.command == 'resume':
        return pipeline(root, run_id, args.offline, args.until, args.review_selection)
    if args.command == 'stage':
        rerun_stage(root, run_id, args.stage, args.offline)
        return status(root, run_id)
    if args.command == 'import-caption':
        return import_caption(root, run_id, args.file)
    return command_verify(root, run_id)


def command_verify(root, run_id):
    result = verification(root, run_id)
    for stage in ('verify', 'deliver'):
        if state(root, run_id)['stages'][stage]['status'] == 'complete':
            check_receipt(root, run_id, stage)
    return result


def command_workspace(root, args, interactive):
    if args.command == 'data':
        return command_data(root, args)
    if args.command == 'decision':
        return command_decision(root, args)
    if args.command == 'demo':
        return command_demo(root)
    if args.command in ('new', 'start'):
        return command_new(root, args, interactive)
    if args.command == 'setup':
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--target', str(root / '.runtime' / DEPENDENCY_FOLDER),
                        '--requirement', str(root / 'requirements.txt'), '--disable-pip-version-check'], check=True)
        importlib.invalidate_caches()
    return doctor(root)


def main(arguments=None, interactive=None):
    arguments = sys.argv[1:] if arguments is None else arguments
    if not arguments:
        return menu()
    args = parse_cli(arguments)
    if args.command in ('status', 'verify', 'resume', 'stage', 'import-caption'):
        result = command_run(ROOT, args)
    else:
        result = command_workspace(ROOT, args, interactive)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    try:
        raise SystemExit(main())
    except Blocked as exc:
        print(f'INCOMPLETE: {exc}', file=sys.stderr)
        raise SystemExit(2)
    except KeyboardInterrupt:
        print('Interrupted. Saved progress can be resumed.', file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        raise SystemExit(1)
