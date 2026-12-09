"""Run the whole pipeline on fictional captions, without network access or extra packages."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]

def run_demo(destination=None):
    target=Path(destination).resolve() if destination else ROOT/'demo-output'/(
        datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid4().hex[:8])
    if target.exists(): raise ValueError('Choose a new demo folder; existing files will not be overwritten')
    target.mkdir(parents=True)
    for name in ['scripts/tasker.py','scripts/tasker_data.py','scripts/tasker_records.py',
                 '_config/settings.json','references/FORMATS.md']:
        dst=target/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dst)
    for contract in (ROOT/'stages').glob('*/CONTEXT.md'):
        dst=target/contract.relative_to(ROOT);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(contract,dst)
    for caption in (ROOT/'examples/captions').glob('*.json'):
        raw=caption.read_bytes();video_id=json.loads(raw)['video_id'];fingerprint=hashlib.sha256(raw).hexdigest()
        dst=target/'cache/captions'/video_id/(fingerprint+'.json');dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(raw)
    command=[sys.executable,'-B',str(target/'scripts/tasker.py')]
    r=subprocess.run(command+['new','--channel','https://www.youtube.com/@ExampleChannel',
        '--video-url','https://youtu.be/video000001','--video-url','https://youtu.be/video000002',
        '--catalog',str(ROOT/'examples/catalog.json'),'--offline'],capture_output=True,text=True,encoding='utf-8')
    if r.returncode:raise RuntimeError(r.stdout+'\n'+r.stderr)
    pointer=json.loads((target/'delivery/LATEST.json').read_text(encoding='utf-8'))
    checked=subprocess.run(command+['verify','--run-id',pointer['run_id']],capture_output=True,text=True,encoding='utf-8')
    if checked.returncode:raise RuntimeError(checked.stdout+'\n'+checked.stderr)
    verification=json.loads(checked.stdout)
    if not verification['ok'] or verification['selected']!=2:raise RuntimeError('Demo verification did not pass')
    print('PASS: 2 of 2 fictional transcripts verified. No network requests were made.')
    print('Open: '+str(target/pointer['directory']/'Combined transcripts.txt'))
    print('Workspace: '+str(target))
    return target

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,help='A new destination folder; existing folders are refused')
    args=parser.parse_args()
    try:run_demo(args.output)
    except (ValueError,RuntimeError,OSError) as error:
        print('Demo stopped: '+str(error),file=sys.stderr);raise SystemExit(1)
