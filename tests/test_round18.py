"""Round 18: CLI compositions and transactional failure boundaries.

Generated inputs vary payloads, timings, formats and filesystem states; expected
results come from the command's externally documented contract.
"""
from copy import deepcopy
import json
import os
import random

import pytest

from bisub.cli import main
from bisub.formats import READERS, WRITERS
from bisub.model import Cue
from bisub.operations import merge, shift
from bisub.safeio import atomic_write, read_stream


def payload(seed):
    rng = random.Random(0x180001 + seed)
    return "text" + "".join(rng.choice("字中😀e\u0301\u2067\u2028Ａxyz") for _ in range(1 + seed % 60))


@pytest.mark.parametrize("seed", range(1500))
def test_cli_convert_multiformat_chain_and_inplace_write(seed, tmp_path, capsys):
    formats = ("srt", "vtt", "ass")
    src_fmt, dst_fmt = formats[seed % 3], formats[(seed // 3) % 3]
    start = (seed * 739) % 10000000 // 10 * 10
    text = payload(seed)
    cues = [Cue(19, start, start + 1230, [text, "tail"])]
    source = tmp_path / ("input." + src_fmt)
    source.write_text(WRITERS[src_fmt](cues), encoding="utf-8")
    # Exercise explicit overrides as well as inference, including in-place IO.
    target = source if seed & 1 else tmp_path / ("out." + dst_fmt)
    assert main(["convert", str(source), str(target), "--to", dst_fmt]) == 0
    result = READERS[dst_fmt](target.read_text(encoding="utf-8"))
    assert result.skipped_count == 0
    assert [(c.start_ms, c.end_ms, c.lines) for c in result.cues] == [(start, start + 1230, [text, "tail"])]
    assert not capsys.readouterr().err
    assert not list(tmp_path.glob(".bisub-*"))


@pytest.mark.parametrize("seed", range(1500))
def test_cli_check_json_thresholds_and_strict_status(seed, tmp_path, capsys):
    units = 1 + seed % 60
    duration = 1000 + seed % 3000
    limit = units + (seed % 3 - 1)
    limit = max(1, limit)
    source = tmp_path / "input.srt"
    source.write_text(WRITERS["srt"]([Cue(1, seed, seed + duration, ["中" * units])]), encoding="utf-8")
    args = ["check", str(source), "--json", "--max-line", str(limit),
            "--max-cps", "1000", "--min-duration", "0", "--max-duration", "10"]
    strict = bool(seed & 1)
    if strict:
        args.append("--strict")
    expected_warning = units > (18 if limit == 21 else limit)
    assert main(args) == int(strict and expected_warning)
    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert result["errors"] == 0
    assert result["warnings"] == int(expected_warning)
    assert [i["code"] for i in result["issues"]] == (["line_length"] if expected_warning else [])
    assert not captured.err


@pytest.mark.parametrize("seed", range(1500))
def test_short_read_streams_enforce_utf8_budget_at_every_boundary(seed):
    text = payload(seed)
    size = len(text.encode("utf-8"))
    width = 1 + seed % 13
    class ShortStream:
        def __init__(self, value):
            self.value, self.position = value, 0
        def read(self, count):
            assert 0 < count <= 65536
            part = self.value[self.position:self.position + min(width, count)]
            self.position += len(part)
            return part
    for value in (text, text.encode("utf-8")):
        assert read_stream(ShortStream(value), size) == value
        with pytest.raises(ValueError, match="size limit"):
            read_stream(ShortStream(value), size - 1)
        assert read_stream(ShortStream(value[:0]), 0) == value[:0]


@pytest.mark.parametrize("seed", range(1500))
def test_atomic_output_faults_keep_original_inode_and_remove_staging(seed, tmp_path, monkeypatch):
    import bisub.safeio as module
    real_chmod = os.chmod
    target, alias = tmp_path / "out.srt", tmp_path / "alias.srt"
    original = payload(seed).encode("utf-8")
    exists = seed % 3 != 0
    if exists:
        target.write_bytes(original)
        target.chmod(seed % 512)
        os.link(target, alias)
    def fail(*args, **kwargs):
        raise OSError("injected publication fault")
    # Chmod applies only to existing outputs; replacement also tests new paths.
    monkeypatch.setattr(module.os, "chmod" if exists and seed & 1 else "replace", fail)
    with pytest.raises(OSError, match="injected"):
        atomic_write(target, "replacement " + payload(seed + 1))
    assert target.exists() == exists
    if exists:
        assert target.stat().st_mode & 0o777 == seed % 512
        # Inspect content after checking the retained mode, even for mode 000.
        real_chmod(target, 0o600)
        assert target.read_bytes() == alias.read_bytes() == original
        assert target.stat().st_ino == alias.stat().st_ino
    assert not list(tmp_path.glob(".bisub-*"))


@pytest.mark.parametrize("seed", range(1500))
def test_merge_then_shift_commutes_and_owns_every_result_line(seed):
    rng = random.Random(0x180005 + seed)
    primary, secondary = [], []
    for group, prefix in ((primary, "P"), (secondary, "S")):
        for i in range(1 + rng.randrange(9)):
            start = rng.randrange(16) * 10
            group.append(Cue(i, start, start + rng.randrange(1, 30) * 10, [prefix + str(i), payload(seed + i)]))
        rng.shuffle(group)
    before = deepcopy((primary, secondary))
    offset = 1 + seed * 7
    swap, drop = bool(seed & 1), bool(seed & 2)
    left = shift(merge(primary, secondary, swap=swap, drop_unmatched=drop), offset)
    right = merge(shift(primary, offset), shift(secondary, offset), swap=swap, drop_unmatched=drop)
    assert left == right
    assert (primary, secondary) == before
    for cue in left:
        cue.lines.append("mutation")
    assert (primary, secondary) == before
