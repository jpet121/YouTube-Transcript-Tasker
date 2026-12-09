"""Build or verify a source-only ZIP from the explicit public allowlist."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED,BadZipFile
from check_public import public_files,public_path,scan,private_path

ROOT=Path(__file__).resolve().parents[1]
def fingerprint(raw):return hashlib.sha256(raw).hexdigest()

def verify_archive(path):
    with ZipFile(path) as z:
        names=z.namelist()
        if not names or len(names)!=len(set(names)):raise ValueError('Empty or duplicate archive inventory')
        for name in names:
            rel=PurePosixPath(name)
            if rel.is_absolute() or '..' in rel.parts or '\\' in name or ':' in name:
                raise ValueError('Unsafe archive path')
        prefixes={PurePosixPath(name).parts[0] for name in names}
        if len(prefixes)!=1:raise ValueError('Archive needs one root folder')
        prefix=prefixes.pop()+'/'
        manifest=json.loads(z.read(prefix+'RELEASE-MANIFEST.json'))
        expected={prefix+name for name in manifest['files']}|{prefix+'RELEASE-MANIFEST.json'}
        if set(names)!=expected:raise ValueError('Archive inventory differs from its manifest')
        for name,record in manifest['files'].items():
            rel=PurePosixPath(name)
            if rel.is_absolute() or '..' in rel.parts or '\\' in name or ':' in name or private_path(name):
                raise ValueError('Private or unsafe archive member: '+name)
            raw=z.read(prefix+name)
            if fingerprint(raw)!=record['sha256'] or len(raw)!=record['bytes']:
                raise ValueError('Archive fingerprint differs: '+name)
        if z.testzip():raise ValueError('ZIP checksum failed')
    return {'ok':True,'files':len(manifest['files']),'version':manifest['version'],
            'sha256':fingerprint(Path(path).read_bytes())}

def build_release(root=ROOT,output=None):
    root=Path(root).resolve();checked=scan(root,strict_tree=True)
    if not checked['ok']:raise ValueError('Public-source check failed: '+json.dumps(checked['findings']))
    version=(root/'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+',version):raise ValueError('VERSION must be a numeric semantic version')
    output=Path(output).resolve() if output else root/'dist'
    output.mkdir(parents=True,exist_ok=True)
    path=output/f'YouTube-Transcript-Tasker-v{version}.zip'
    if path.exists():raise ValueError('Release ZIP exists; choose a new output folder or version')
    prefix='YouTube-Transcript-Tasker/'
    files={name:public_path(root,name).read_bytes() for name in sorted(public_files(root))}
    manifest={'schema_version':1,'version':version,
              'files':{name:{'sha256':fingerprint(raw),'bytes':len(raw)} for name,raw in files.items()}}
    def add(z,name,raw):
        info=ZipInfo(prefix+name,date_time=(2026,1,1,0,0,0))
        info.create_system=3;info.compress_type=ZIP_DEFLATED
        info.external_attr=(0o100755 if name.endswith('.sh') else 0o100644)<<16
        z.writestr(info,raw)
    with ZipFile(path,'x') as z:
        for name,raw in files.items():add(z,name,raw)
        add(z,'RELEASE-MANIFEST.json',(json.dumps(manifest,indent=2)+'\n').encode('utf-8'))
    verified=verify_archive(path)
    (output/'SHA256SUMS.txt').write_text(verified['sha256']+'  '+path.name+'\n',encoding='utf-8')
    return {'zip':str(path),**verified}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--verify',type=Path,help='Inspect a ZIP without extracting or changing it')
    args=parser.parse_args()
    try:result=verify_archive(args.verify) if args.verify else build_release(output=args.output)
    except (ValueError,OSError,KeyError,BadZipFile,json.JSONDecodeError) as error:
        print('Release stopped: '+str(error));raise SystemExit(1)
    print(json.dumps(result,indent=2))
