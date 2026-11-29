"""Run trusted README usage examples offline against the installed bisub package.

Install the checkout first; the current Python environment must include OpenCC
and expose the bisub console script on PATH. All scratch files stay below the
project-local --workdir. Installation/network and pytest commands are excluded.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from bisub import Cue
from bisub.formats import READERS, WRITERS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, default=Path(".pytest-tmp-readme"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text(encoding="utf-8")
    commands = [line for block in re.findall(r"```sh\n(.*?)```", readme, re.S)
                for line in block.splitlines()
                if line.startswith(("bisub ", "python -m bisub "))]
    assert commands, "no README usage commands found"
    args.workdir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
    with tempfile.TemporaryDirectory(dir=args.workdir.resolve()) as scratch:
        cwd = Path(scratch)
        cues = [Cue(1, 1000, 3000, ["你好世界", "Hello world"])]
        for fmt in READERS:
            (cwd / ("input." + fmt)).write_text(WRITERS[fmt](cues), encoding="utf-8")
        for name, lines in (("zh.srt", ["你好世界"]), ("en.srt", ["Hello world"])):
            (cwd / name).write_text(WRITERS["srt"]([Cue(1, 1000, 3000, lines)]), encoding="utf-8")
        (cwd / "legacy.srt").write_bytes(WRITERS["srt"](cues).replace("\n", "\r\n").encode("gb18030"))
        for command in commands:
            run = subprocess.run(["sh", "-eu", "-c", command], cwd=cwd, env=env,
                                 capture_output=True, text=True, timeout=20)
            assert run.returncode == 0, (command, run.returncode, run.stderr)
            assert not run.stderr, (command, run.stderr)
            if "--json" in command:
                assert json.loads(run.stdout) == {"errors": 0, "warnings": 0, "issues": []}
        snippets = re.findall(r"```python\n(.*?)```", readme, re.S)
        assert snippets, "no README Python examples found"
        for snippet in snippets:
            run = subprocess.run([sys.executable, "-c", snippet +
                                  '\nassert "你好" in output\nassert "00:00:01.250" in output\n'],
                                 cwd=cwd, env=env, capture_output=True, text=True, timeout=20)
            assert run.returncode == 0, run.stderr
        for name in ("convert", "shift", "split", "merge", "fix", "check", "zhconv"):
            subprocess.run([sys.executable, "-m", "bisub", name, "--help"],
                           cwd=cwd, env=env, capture_output=True, check=True, timeout=20)
        outputs = {}
        for path in sorted(cwd.iterdir()):
            data = path.read_bytes()
            if path.name == "legacy.srt":
                continue
            assert b"\r" not in data and not data.startswith(b"\xef\xbb\xbf"), path.name
            parsed = READERS[path.suffix[1:]](data.decode("utf-8"))
            assert len(parsed.cues) == 1 and parsed.skipped_count == 0, path.name
            outputs[path.name] = hashlib.sha256(data).hexdigest()
        assert READERS["srt"]((cwd / "delayed.srt").read_text()).cues[0].start_ms == 2500
        assert READERS["srt"]((cwd / "earlier.srt").read_text()).cues[0].start_ms == 700
        assert READERS["srt"]((cwd / "english-first.srt").read_text()).cues[0].lines == ["Hello world", "你好世界"]
        assert (cwd / "fixed.srt").read_bytes() == (cwd / "input.srt").read_bytes()
    print(json.dumps({"shell_usage_examples": len(commands), "python_examples": len(snippets),
                      "command_help_checks": 7, "output_sha256": outputs,
                      "scope": "offline installed checkout; installation/network and pytest blocks excluded"},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
