"""Recover one verified caption gap from normal Chrome playback into a separate text file."""
import argparse
import base64
import math
import re
from datetime import datetime, timezone
from pathlib import Path
import sys
import textwrap

import tasker

RUNTIME = tasker.ROOT / '.runtime' / ('gap-' + sys.platform)

# Measure against the player clock. Never transcribe ads, stalled playback or another video.
CAPTURE = """async ([id, start, end, duration]) => {
    const v = document.querySelector('video');
    const ok = () => new URL(location.href).searchParams.get('v') === id &&
        !document.querySelector('.ad-showing') && Math.abs(v.duration-duration) < 2 &&
        v.playbackRate === 1;
    if (!ok()) throw Error('Unexpected player or duration');
    v.currentTime = Math.max(0, start-1.5);
    await v.play();
    const ctx = new AudioContext({sampleRate:16000});
    await ctx.resume();
    const src = ctx.createMediaStreamSource(v.captureStream());
    const node = ctx.createScriptProcessor(1024, 1, 1);
    src.connect(node);
    node.connect(ctx.destination);
    const blocks = [];
    const deadline = performance.now() + (end-start+20)*1000;
    return await new Promise((resolve, reject) => {
        const timer = setInterval(() => {
            if (!ok() || performance.now()>deadline) {
                clearInterval(timer);
                reject(Error('Playback changed or timed out'));
            }
        }, 200);
        node.onaudioprocess = e => {
            if (v.paused || v.seeking || v.readyState<3 || !ok()) return;
            const t = v.currentTime;
            if (t < start) return;
            const input = e.inputBuffer.getChannelData(0);
            const pcm = Int16Array.from(input, x=>Math.max(-32767,Math.min(32767,x*32767)));
            blocks.push(String.fromCharCode(...new Uint8Array(pcm.buffer)));
            if (t>=end) {
                clearInterval(timer);
                v.pause();
                resolve(btoa(blocks.join('')));
            }
        };
    });
}"""


def playback(video, duration, start, end):
    import numpy as np
    from playwright.sync_api import sync_playwright
    parts = []
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel='chrome', headless=True, chromium_sandbox=True)
        try:
            retry = False
            while start < end:
                stop = start + (end-start) / math.ceil((end-start)/30)
                print(f'Checking playback {start:.3f} to {stop:.3f} seconds', flush=True)
                page = browser.new_page()
                try:
                    page.goto(f'https://www.youtube.com/watch?v={video}&t={max(0,int(start)-1)}s',
                              wait_until='domcontentloaded', timeout=45000)
                    page.wait_for_function("d => Math.abs(document.querySelector('video')?.duration-d)<2",
                                           arg=duration, timeout=30000)
                    raw = page.evaluate(CAPTURE, [video, start, stop, duration])
                finally:
                    page.close()
                samples = np.frombuffer(base64.b64decode(raw), dtype='<i2')
                count = round((stop-start)*16000)
                if abs(len(samples)-count) > 4000 or not samples.any():
                    if retry:
                        raise ValueError('Unreliable playback timing or empty audio. No recovery saved.')
                    print(f'Rechecking window: received {len(samples)/16000:.3f}s of audio', flush=True)
                    retry = True
                    continue
                retry = False
                parts.append(np.pad(samples[:count], (0, max(0, count-len(samples)))))
                start = stop
        finally:
            browser.close()
    return np.concatenate(parts).astype('float32') / 32768


def recognize(audio):
    from faster_whisper import WhisperModel
    model = WhisperModel(str(RUNTIME/'model'), device='cpu', compute_type='int8',
                         local_files_only=True)
    segments, _ = model.transcribe(audio, language='en', word_timestamps=True,
                                   condition_on_previous_text=False, vad_filter=True)
    return [(w.start, w.end, w.word) for segment in segments for w in segment.words]


def stamp(seconds):
    minutes, ms = divmod(round(seconds * 1000), 60000)
    return f'{minutes:02}:{ms/1000:06.3f}'


def tokens(text):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", text.casefold().replace('’', "'"))


def overlap(left, right):
    # Keep the join anchored. Allow one dropped interior word only with three matches.
    for size in range(min(len(left), len(right), 8), 0, -1):
        if left[-size:] == right[:size]:
            return ' '.join(right[:size])
        if size >= 3:
            for longer, shorter in ((left[-size-1:], right[:size]), (right[:size+1], left[-size:])):
                if len(longer) == size + 1 and any(
                        longer[:i] + longer[i+1:] == shorter for i in range(1, size)):
                    return ' '.join(shorter)
    return ''


def assess(words, offset, start, end, segments):
    # Use the same midpoint rule for the report and the exported words.
    timed = [(offset+a, offset+b, w) for a, b, w in words if w.strip()]
    inside = [(a, b, w) for a, b, w in timed if start <= (a+b)/2 < end]
    spoken = tokens(' '.join(w for _, _, w in inside))
    if not spoken:
        raise ValueError('No words recognized in the gap. Silence or missed speech is possible. Nothing saved.')
    warnings = []
    if len(spoken) < (end-start)/2:
        warnings.append('Sparse recognition (fewer than 30 words per minute).')
    cursor = start
    for a, b, word in inside:
        if not tokens(word):
            continue
        if a-cursor >= 10:
            warnings.append(f'No words recognized from {stamp(cursor)} to {stamp(a)}.')
        cursor = max(cursor, b)
    if end-cursor >= 10:
        warnings.append(f'No words recognized from {stamp(cursor)} to {stamp(end)}.')

    before = [s for s in segments if s['start'] <= start]
    after = [s for s in segments if s['start'] >= end-0.0005]
    left = tokens(' '.join(s['text'] for s in before[-3:]))
    right = tokens(' '.join(s['text'] for s in after[:3]))
    checks = []
    boundary_issue = False
    for label, edge, adjacent, repeated, delay in (
            ('Start', start, left[-1:], overlap(left, spoken), inside[0][0]-start),
            ('End', end, right[:1], overlap(spoken, right), end-inside[-1][1])):
        issues = []
        if repeated:
            issues.append(f'possible repeated text “{repeated}”')
        if delay >= 2:
            issues.append(f'{delay:.1f}s without recognized words')
        if any(a < edge < b for a, b, _ in timed):
            issues.append('word crosses cutoff')
        # Compare only immediately adjacent context. Never insert the outside word.
        if label == 'Start':
            context = [w for a, b, w in timed if (a+b)/2 < edge and b >= edge-1]
            neighbor = tokens(' '.join(context))[-1:]
        else:
            context = [w for a, b, w in timed if (a+b)/2 >= edge and a <= edge+1]
            neighbor = tokens(' '.join(context))[:1]
        if not adjacent or not neighbor:
            issues.append('insufficient adjacent wording to verify join')
        elif neighbor != adjacent:
            issues.append('adjacent wording differs, possible missing word')
        checks.append(label + ': ' + (', '.join(issues) if issues else 'no mismatch detected') + '.')
        boundary_issue |= bool(issues)
    status = 'REVIEW NEEDED' if warnings or boundary_issue else 'No obvious gaps detected'
    unit = 'word' if len(spoken) == 1 else 'words'
    summary = [f'Coverage: {status} | {len(spoken)} {unit} in {end-start:.3f}s',
               'Completeness is unverified. Pauses may be genuine silence.']
    return inside, '\n'.join(summary + warnings + checks)


def render(inside, start):
    lines = []
    block = []
    for left, _, word in inside:
        if not block:
            label = stamp(max(start, left))
        block.append(word)
        if len(block) >= 40 or (len(block) >= 16 and word.rstrip().endswith(('.', '!', '?'))):
            lines.append(f'[{label}] ' + textwrap.fill(''.join(block).strip(), 92))
            block = []
    if block:
        lines.append(f'[{label}] ' + textwrap.fill(''.join(block).strip(), 92))
    return '\n\n'.join(lines)


def recover(root, run, video, start, end, output):
    tasker.valid_id(video)
    if output.exists() or output.is_symlink():
        raise ValueError('Choose a new output filename.')
    front = root.parent if root.name == '.tasker' else root
    if output.resolve().is_relative_to(front.resolve()):
        raise ValueError('Save the recovery outside the original collection workspace.')
    report = tasker.verification(root, run)
    if [start, end] not in report['caption_gaps'].get(video, []):
        raise ValueError('Select an exact gap from the verified run.')
    entry = next(v for v in tasker.selection(root, run)['entries'] if v['id'] == video)
    duration = entry.get('duration')
    if not duration or not math.isfinite(duration) or end > duration:
        raise ValueError('A known video duration is required.')
    source = tasker.artifact(root, run, 'collect', 'captions/' + video + '.json')
    digest = tasker.sha(source)
    offset = max(0, start-3)
    audio = playback(video, duration, offset, min(end+3, duration-0.25))
    inside, summary = assess(recognize(audio), offset, start, end, tasker.read(source)['segments'])
    body = render(inside, start)
    if digest != tasker.sha(source):
        raise ValueError('The original caption changed during recovery.')
    header = (f'RECOVERED TEXT | {stamp(start)} – {stamp(end)}\n{entry["title"]}\n'
              f'https://www.youtube.com/watch?v={video}&t={int(start)}s\n\n'
              'Automatic transcription of playback audio using faster-whisper small.en.\n'
              'Separate from YouTube captions. Wording and timestamps may be approximate.\n')
    footer = (f'END RECOVERED TEXT\n\nSource run: {run}\nOriginal caption SHA-256: {digest}\n'
              f'Recovered UTC: {datetime.now(timezone.utc).isoformat()}\n')
    with output.open('x', encoding='utf-8') as stream:
        stream.write(header + '\n' + summary + '\n\n' + body + '\n\n' + footer)
    print(summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--video', required=True)
    parser.add_argument('--gap', type=float, nargs=2, required=True, metavar=('START_SECONDS','END_SECONDS'))
    parser.add_argument('--output', type=Path, required=True, help='New .txt file outside the Tasker folder')
    args = parser.parse_args()
    if args.output.suffix.lower() != '.txt':
        parser.error('Use a new .txt file for recovered text.')
    sys.path.insert(0, str(RUNTIME/'packages'))
    recover(tasker.ROOT, args.run_id, args.video, *args.gap, args.output)
    print('Recovered text:', args.output)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        sys.exit(f'Recovery stopped: {error}')
