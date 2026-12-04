"""Run local README usage blocks, excluding installs, pytest and regeneration."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

root = Path.cwd()
project = root.name
scratch = root / '.round17-tmp/resume3/readme'
scratch.mkdir(parents=True, exist_ok=True)
bin_dir = scratch / 'bin'
bin_dir.mkdir(exist_ok=True)
wrapper = bin_dir / project
wrapper.write_text('#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' -m ' + project + ' "$@"\n')
wrapper.chmod(0o700)
env = dict(os.environ, PYTHONPATH=str(root / 'src'), PATH=str(bin_dir) + os.pathsep + os.environ['PATH'])
if project == 'bisub':
    result = subprocess.run([sys.executable, 'tools/verify_readme.py', '--workdir', str(scratch / 'usage')],
                            env=env, capture_output=True, text=True, check=True)
    receipt = json.loads(result.stdout)
    receipt['scope'] = 'README usage against source checkout via temporary python -m CLI wrapper; no installation or pytest rerun'
else:
    if project == 'cnfont':
        spec = importlib.util.spec_from_file_location('fixtures', root / 'tests/conftest.py')
        fixtures = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixtures)
        fixtures.build_font(scratch / 'font.ttf')
        shutil.copyfile(scratch / 'font.ttf', scratch / 'NotoSansSC.ttf')
        (scratch / 'src').mkdir(exist_ok=True)
        (scratch / 'src/a.txt').write_text('中国ABC', encoding='utf-8')
        (scratch / 'page.html').write_text('<p>中国ABC</p>', encoding='utf-8')
        (scratch / 'notes.txt').write_text('中国ABC', encoding='utf-8')
    else:
        (scratch / 'article.md').write_text('# 你好\n\n正文。\n\n~~~text\n\x02literal\x03\t\n~~~', encoding='utf-8')
        shutil.copytree(root / 'examples', scratch / 'examples', dirs_exist_ok=True)
        (scratch / 'theme.json').write_text('{"p":"color:red;"}', encoding='utf-8')
    readme = (root / 'README.md').read_text()
    commands = [line for block in re.findall(r'```sh\n(.*?)```', readme, re.S)
                for line in block.replace('\\\n', ' ').splitlines()
                if line.startswith((project + ' ', 'cat '))]
    for command in commands:
        run = subprocess.run(['sh', '-eu', '-c', command], cwd=scratch, env=env,
                             capture_output=True, text=True, timeout=30)
        assert run.returncode == 0, (command, run.returncode, run.stderr)
    snippets = re.findall(r'```python\n(.*?)```', readme, re.S)
    for snippet in snippets:
        run = subprocess.run([sys.executable, '-c', snippet], cwd=scratch, env=env,
                             capture_output=True, text=True, timeout=30)
        assert run.returncode == 0, run.stderr
    receipt = dict(shell_usage_examples=len(commands), python_examples=len(snippets),
                   scope='Offline source checkout, synthetic font and local text only; installs, pytest and preset regeneration excluded')
(root / 'tools/round17-readme.json').write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + '\n')
print(project, receipt.get('shell_usage_examples'), 'shell examples;', receipt.get('python_examples'), 'Python snippets passed')
