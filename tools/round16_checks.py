"""Offline round-16 API/dependency and candidate/history secret checks.

Run from the project root using its venv; no dependency installation or network.
Secret matches are reported only as rule names and file/blob identifiers.
"""
import argparse
import ast
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tomllib


def git(*args):
    return subprocess.check_output(['git', *args])


def api(source):
    result = {}
    def visit(nodes, prefix=''):
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith('_'):
                result[prefix + node.name] = ast.dump(node.args) + ':' + (
                    ast.dump(node.returns) if node.returns else '')
            elif isinstance(node, ast.ClassDef) and not node.name.startswith('_'):
                result[prefix + node.name] = [ast.dump(x) for x in node.bases]
                visit(node.body, prefix + node.name + '.')
            elif prefix and isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                result[prefix + node.target.id] = [ast.dump(node.annotation),
                    ast.dump(node.value) if node.value else None]
    visit(ast.parse(source).body)
    return result


def audit():
    before, after = {}, {}
    for name in git('ls-files').decode().splitlines():
        if name.startswith('src/') and name.endswith('.py'):
            before[name] = api(git('show', 'HEAD:' + name).decode())
            after[name] = api(Path(name).read_text())
    packages = {}
    for package in ['pytest', 'fonttools', 'Brotli', 'Markdown', 'opencc-python-reimplemented']:
        try:
            packages[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            packages[package] = None
    check = subprocess.run([sys.executable, '-m', 'pip', 'check'], capture_output=True, text=True)
    return dict(baseline_commit=git('rev-parse', 'HEAD').decode().strip(),
                python=platform.python_version(), api_before=before, api_after=after,
                signatures_and_dataclass_fields_unchanged=before == after,
                requirements=tomllib.loads(Path('pyproject.toml').read_text())['project'].get('dependencies', []),
                installed=packages, pip_check=dict(exit_code=check.returncode, output=check.stdout.strip()),
                scope='Offline installed environment only; no upstream release or advisory audit, minimum-version matrix, or isolated build.')


def scan():
    rules = json.loads(Path('tools/round15-secret-scan.json').read_text())['rules']
    compiled = {name: re.compile(pattern.encode()) for name, pattern in rules.items()}
    findings, digests = [], {}
    def inspect(identifier, content):
        for name, pattern in compiled.items():
            if pattern.search(content):
                findings.append(dict(location=identifier, rule=name))
    files = git('ls-files', '--cached', '--others', '--exclude-standard', '-z').decode().split('\0')
    for name in sorted(set(files) - {''}):
        path = Path(name)
        if not path.is_file():
            continue
        content = path.read_bytes()
        inspect(name, content)
        if name != 'tools/round16-secret-scan.json':
            digests[name] = hashlib.sha256(content).hexdigest()
    objects = b'\n'.join(line.split(b' ', 1)[0] for line in
                          git('rev-list', '--objects', '--all').splitlines()) + b'\n'
    checked = subprocess.run(['git', 'cat-file', '--batch-check=%(objectname) %(objecttype)'],
                             input=objects, capture_output=True, check=True).stdout
    blobs = [line.split()[0].decode() for line in checked.splitlines() if line.endswith(b' blob')]
    if not blobs:
        raise RuntimeError('History scan enumerated no blobs; refusing a clean receipt')
    for oid in blobs:
        inspect('git-blob:' + oid, git('cat-file', 'blob', oid))
    return dict(scope='All tracked/unignored candidate files and every reachable historical Git blob',
                scanner='Offline credential/key patterns inherited from round 15; redacted locations only',
                files_scanned=len(digests), history_blobs_scanned=len(blobs), candidate_sha256=digests,
                findings=findings, clean=not findings,
                limitation='Pattern scanning cannot prove absence of all secrets. Scan report excludes its own hash.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['audit', 'scan'])
    args = parser.parse_args()
    result = audit() if args.mode == 'audit' else scan()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.mode == 'scan' and not result['clean']:
        raise SystemExit(1)
