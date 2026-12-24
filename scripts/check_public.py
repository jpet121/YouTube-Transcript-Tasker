"""Check the reviewed public files and Git index for private runtime data or common secrets."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tasker/scripts"))
from tasker_records import safe
ROOT = Path(__file__).resolve().parents[1]
RUNTIME = {'Output', 'Collections', 'runs', 'cache', 'archives', 'data', 'delivery', '.runtime', 'demo-output', 'dist', '.git', '.venv', '__pycache__', 'RELEASE-MANIFEST.json'}
PATTERNS = [('absolute Windows home path', re.compile('(?i)[a-z]:[\\\\/]Users[\\\\/][^\\\\/\\s]+')), ('absolute Unix home path', re.compile('/(?:home|Users)/[^/\\s]+')), ('GitHub credential', re.compile('gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,}')), ('API key shape', re.compile('\\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}')), ('private key', re.compile('-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'))]

def runtime_output(parts):
    return parts[:2] in (('build', 'checkpoints'), ('build', 'validation')) or (parts[0] == 'stages' and 'output' in parts)

def private_component(parts):
    return any((part == '__pycache__' or part.startswith('.env') for part in parts))

def private_path(name):
    if name.startswith(".tasker/"):
        return private_path(name[8:])
    if name in {'Output/README.txt', 'Input/Collection request.txt'}:
        return False
    path = PurePosixPath(name)
    parts = path.parts
    if not parts:
        return True
    return parts[0].casefold() in {'input', 'output', 'collections'} or parts[0] in RUNTIME or name == 'DECISIONS.md' or private_component(parts) or runtime_output(parts) or name.endswith(('.pyc', '.tmp', '.lock', '.zip', '.pdf', '.log')) or path.match('DBG-*.json')

def public_path(root, name):
    rel = PurePosixPath(name)
    if rel.is_absolute() or '..' in rel.parts or '\\' in name or (':' in name) or private_path(name):
        raise ValueError('Not a public source path: ' + name)
    return safe(root, name)

def public_files(root):
    manifest = 'scripts/PUBLIC_FILES.json' if (Path(root) / '.tasker').is_dir() else 'PUBLIC_FILES.json'
    data = json.loads((Path(root) / manifest).read_text(encoding='utf-8'))
    names = data['files']
    if not isinstance(names, list) or len(names) != len(set(names)) or manifest not in names:
        raise ValueError('Public allowlist must contain unique paths and itself')
    for name in names:
        public_path(root, name)
    return names

def source_findings(root, names):
    findings = []
    for name in names:
        path = public_path(root, name)
        if not path.is_file():
            findings.append({'path': name, 'reason': 'missing public file'})
            continue
        findings.extend(content_findings(path, name))
    return findings

def content_findings(path, name):
    try:
        content = path.read_text(encoding='utf-8-sig')
    except UnicodeError:
        return [{'path': name, 'reason': 'unreviewed binary file'}]
    findings = [{'path': name, 'reason': label} for label, pattern in PATTERNS if pattern.search(content)]
    if name == 'Input/Collection request.txt':
        for line in content.splitlines():
            key, separator, value = line.partition('=')
            if separator and key.strip().casefold() in {'channel url', 'last video title'} and value.strip():
                findings.append({'path': name, 'reason': 'filled personal collection request; ship a blank template'})
                break
    return findings

def index_findings(root, names):
    if not (root / '.git').exists():
        return []
    result = subprocess.run(['git', '-C', str(root), 'ls-files', '-z'], capture_output=True, text=True, encoding='utf-8')
    if result.returncode:
        raise ValueError('Cannot inspect the Git index')
    findings = []
    for name in filter(None, result.stdout.split('\x00')):
        if private_path(name) or name not in names:
            findings.append({'path': name, 'reason': 'Git index contains a file outside the public allowlist'})
    return findings

def tree_findings(root, names):
    findings = []
    for path in root.rglob('*'):
        relative = path.relative_to(root)
        if any((part in RUNTIME for part in relative.parts)):
            continue
        name = relative.as_posix()
        if path.is_file() and name not in names and (not private_path(name)):
            findings.append({'path': name, 'reason': 'unlisted source-tree file'})
    return findings

def scan(root, strict_tree=False):
    root = Path(root).resolve()
    names = public_files(root)
    findings = source_findings(root, names) + index_findings(root, names)
    if strict_tree:
        findings.extend(tree_findings(root, names))
    return {'ok': not findings, 'public_files': len(names), 'findings': findings, 'scope': 'Allowlisted files and Git index; optional clean-tree check. Pattern checks do not replace human review.'}
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--strict-tree', action='store_true')
    args = parser.parse_args()
    try:
        result = scan(args.root, args.strict_tree)
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as error:
        result = {'ok': False, 'error': str(error)}
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['ok'] else 1)
