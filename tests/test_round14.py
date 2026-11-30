"""Round 14: separator recovery, independent operation and QA oracles."""

from copy import deepcopy
import random

import pytest

from bisub.formats import parse_ass, parse_srt, parse_vtt, write_srt, write_vtt
from bisub.model import Cue
from bisub.operations import merge, split
from bisub.qa import check
from bisub.safeio import read_bytes
from bisub.units import reading_units


@pytest.mark.parametrize("parser,writer", [(parse_srt, write_srt), (parse_vtt, write_vtt)])
@pytest.mark.parametrize("seed", range(300))
def test_whitespace_only_separator_runs_never_consume_the_next_cue(seed, parser, writer):
    rng = random.Random(0xB140 + seed)
    cues = [Cue(i + 1, i * 2000, i * 2000 + 1000,
                [f"  字😀e\u0301\u2028 {seed}:{i}  "]) for i in range(3)]
    source = writer(cues)
    # Every blank container line may contain horizontal whitespace. In
    # particular, two such lines must not turn into a bogus cue identifier.
    separator = "\n" + "\n".join(
        "".join(rng.choice(" \t") for _ in range(rng.randrange(1, 12)))
        for _ in range(rng.randrange(2, 8))) + "\n"
    source = source.replace("\n\n", separator)
    newline = ("\n", "\r\n", "\r")[seed % 3]
    result = parser(source.replace("\n", newline))
    assert result.skipped_count == 0
    assert result.cues == cues


def _merge_oracle(primary, secondary, swap, drop):
    remaining = set(range(len(secondary)))
    ordered = sorted(remaining, key=lambda i: (secondary[i].start_ms, i))
    output = []
    for cue in sorted(primary, key=lambda c: c.start_ms):
        candidates = [(min(cue.end_ms, secondary[i].end_ms) -
                       max(cue.start_ms, secondary[i].start_ms), -rank, i)
                      for rank, i in enumerate(ordered) if i in remaining]
        best = max(candidates, default=(0, 0, None))
        if best[0] > 0:
            other = secondary[best[2]]
            remaining.remove(best[2])
            lines = other.lines + cue.lines if swap else cue.lines + other.lines
            output.append(Cue(0, cue.start_ms, cue.end_ms, lines))
        elif not drop:
            output.append(deepcopy(cue))
    if not drop:
        output.extend(deepcopy(secondary[i]) for i in ordered if i in remaining)
    output.sort(key=lambda c: c.start_ms)
    for index, cue in enumerate(output, 1):
        cue.index = index
    return output


@pytest.mark.parametrize("seed", range(600))
def test_merge_matches_exhaustive_oracle_with_nested_and_unsorted_intervals(seed):
    rng = random.Random(0xB240 + seed)
    def track(prefix):
        return [Cue(i + 10, start, start + rng.randrange(0, 15), [f"{prefix}{i}字😀"])
                for i, start in enumerate(rng.randrange(0, 20) for _ in range(rng.randrange(0, 12)))]
    primary, secondary = track("p"), track("s")
    before = deepcopy((primary, secondary))
    swap, drop = bool(seed & 1), bool(seed & 2)
    result = merge(primary, secondary, swap=swap, drop_unmatched=drop)
    assert result == _merge_oracle(primary, secondary, swap, drop)
    assert (primary, secondary) == before
    if result:
        result[0].lines.append("mutated")
        assert (primary, secondary) == before


@pytest.mark.parametrize("seed", range(400))
def test_split_keeps_weighted_text_order_and_contiguous_positive_spans(seed):
    rng = random.Random(0xB340 + seed)
    text = "".join(rng.choice("中𠀀A😀e\u0301\u200d") for _ in range(rng.randrange(1, 150)))
    start, duration = rng.randrange(1000), rng.randrange(1, 150)
    cue = Cue(91, start, start + duration, [text])
    output = split([cue], max_cps=(0.01, 3, 20, 1000)[seed % 4], max_line=3)
    assert "".join(line for c in output for line in c.lines) == text
    assert output[0].start_ms == start and output[-1].end_ms == start + duration
    assert all(a.end_ms == b.start_ms for a, b in zip(output, output[1:]))
    assert all(c.start_ms < c.end_ms for c in output)
    assert all(reading_units(line) <= 3 for c in output for line in c.lines)
    assert [c.index for c in output] == list(range(1, len(output) + 1))
    assert cue == Cue(91, start, start + duration, [text])


@pytest.mark.parametrize("seed", range(400))
def test_ass_custom_last_text_schemas_preserve_commas_and_unicode(seed):
    rng = random.Random(0xB440 + seed)
    fields = ["Layer", "Start", "End", "Style", "Name"]
    rng.shuffle(fields)
    fields.append("Text")
    text = f"  字😀,{seed},e\u0301\u2028" + r"\Nsecond\hline  "
    values = {"Layer": "0", "Start": "0:00:01.23", "End": "0:00:03.45",
              "Style": "Default", "Name": "", "Text": text}
    source = "[Events]\nFormat: " + ", ".join(fields) + "\nDialogue: " + ",".join(values[f] for f in fields)
    result = parse_ass(source)
    assert result.skipped_count == 0
    assert result.cues == [Cue(1, 1230, 3450, [f"  字😀,{seed},e\u0301\u2028", "second line  "])]


@pytest.mark.parametrize("seed", range(300))
def test_qa_overlap_and_invalid_timing_match_all_previous_intervals(seed):
    rng = random.Random(0xB540 + seed)
    cues = [Cue(i + 1, start, start + rng.randrange(-3, 18), ["中A"])
            for i, start in enumerate(rng.randrange(-3, 20) for _ in range(12))]
    ordered = sorted(cues, key=lambda c: c.start_ms)
    expected = {c.index for i, c in enumerate(ordered)
                if any(previous.end_ms > c.start_ms for previous in ordered[:i])}
    issues = check(cues)
    assert {i.cue_index for i in issues if i.code == "overlap"} == expected
    assert {i.cue_index for i in issues if i.code == "invalid_timing"} == {
        c.index for c in cues if c.start_ms < 0 or c.end_ms <= c.start_ms}


@pytest.mark.parametrize("seed", range(300))
def test_regular_file_growth_after_stat_is_still_bounded(seed, tmp_path, monkeypatch):
    path = tmp_path / "growing.srt"
    initial = b"x" * (seed % 11)
    path.write_bytes(initial)
    import bisub.safeio as safeio
    original = safeio.os.fstat
    limit = len(initial) + 1 + seed % 23
    def grow(fd):
        info = original(fd)
        path.write_bytes(initial + b"y" * (limit + 1))
        return info
    monkeypatch.setattr(safeio.os, "fstat", grow)
    with pytest.raises(ValueError, match="size limit"):
        read_bytes(path, limit=limit)
