"""Check the reviewed public files and Git index for private runtime data or common secrets."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
RUNTIME={'runs','cache','archives','data','delivery','.runtime','demo-output','dist','.git','.venv','__pycache__','RELEASE-MANIFEST.json'}
PATTERNS=[
    ('absolute Windows home path',re.compile(r'(?i)[a-z]:[\\/]Users[\\/][^\\/\s]+')),
    ('absolute Unix home path',re.compile(r'/(?:home|Users)/[^/\s]+')),
    ('GitHub credential',re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,}')),
    ('API key shape',re.compile(r'\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}')),
    ('private key',re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')),
]

def private_path(name):
    parts=PurePosixPath(name).parts
    return (not parts or parts[0] in RUNTIME or name=='DECISIONS.md' or
            any(p=='__pycache__' for p in parts) or
            (parts[0]=='stages' and 'output' in parts) or
            (len(parts)>1 and parts[:2] in (('build','checkpoints'),('build','validation'))) or
            any(p.startswith('.env') for p in parts) or name.endswith(('.pyc','.tmp','.lock','.zip','.pdf')))

def public_path(root,name):
    rel=PurePosixPath(name)
    if rel.is_absolute() or '..' in rel.parts or '\\' in name or ':' in name or private_path(name):
        raise ValueError('Not a public source path: '+name)
    root=Path(root).resolve();path=root.joinpath(*rel.parts)
    cursor=path
    while cursor!=root:
        if cursor.is_symlink() or (hasattr(cursor,'is_junction') and cursor.is_junction()):
            raise ValueError('Linked public path refused: '+name)
        cursor=cursor.parent
    if not path.resolve().is_relative_to(root):raise ValueError('Public path escapes the source tree: '+name)
    return path

def public_files(root):
    data=json.loads((Path(root)/'PUBLIC_FILES.json').read_text(encoding='utf-8'))
    names=data['files']
    if not isinstance(names,list) or len(names)!=len(set(names)) or 'PUBLIC_FILES.json' not in names:
        raise ValueError('Public allowlist must contain unique paths and itself')
    for name in names:public_path(root,name)
    return names

def scan(root,strict_tree=False):
    root=Path(root).resolve();names=public_files(root);findings=[]
    for name in names:
        path=public_path(root,name)
        if not path.is_file():findings.append({'path':name,'reason':'missing public file'});continue
        try:text=path.read_text(encoding='utf-8-sig')
        except UnicodeError:findings.append({'path':name,'reason':'unreviewed binary file'});continue
        for label,pattern in PATTERNS:
            if pattern.search(text):findings.append({'path':name,'reason':label})
    if (root/'.git').exists():
        result=subprocess.run(['git','-C',str(root),'ls-files','-z'],capture_output=True,text=True,encoding='utf-8')
        if result.returncode:raise ValueError('Cannot inspect the Git index')
        for name in result.stdout.split('\0'):
            if name and (private_path(name) or name not in names):
                findings.append({'path':name,'reason':'Git index contains a file outside the public allowlist'})
    if strict_tree:
        for path in root.rglob('*'):
            rel=path.relative_to(root).as_posix()
            if any(part in RUNTIME for part in path.relative_to(root).parts):continue
            if path.is_file() and rel not in names and not private_path(rel):
                findings.append({'path':rel,'reason':'unlisted source-tree file'})
    return {'ok':not findings,'public_files':len(names),'findings':findings,
            'scope':'Allowlisted files and Git index; optional clean-tree check. Pattern checks do not replace human review.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--strict-tree',action='store_true')
    args=parser.parse_args()
    try:result=scan(args.root,args.strict_tree)
    except (ValueError,OSError,KeyError,json.JSONDecodeError) as error:
        result={'ok':False,'error':str(error)}
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['ok'] else 1)
