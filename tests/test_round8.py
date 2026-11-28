"""Round-8 differential timing checks and Unicode 17 regressions."""

import copy
import random

import pytest

from bisub import Cue
from bisub.formats import parse_vtt
from bisub.operations import merge, split
from bisub.qa import check
from bisub.units import character_units, cps, line_limit, reading_units


@pytest.mark.parametrize("suffix", ["\u00a0", "\u1680", "\u2000", "\u2007", "\u2009", "\u2028", "\u2029", "\u202f", "\u205f", "\u3000"])
@pytest.mark.parametrize("number", range(5))
def test_note_unicode_identifier_is_not_a_comment(suffix, number):
    text = f"WEBVTT\n\nNOTE{suffix}{number}\n00:01.000 --> 00:02.000\n字{number}\n"
    result = parse_vtt(text)
    assert result.cues == [Cue(1, 1000, 2000, [f"字{number}"])]
    assert result.skipped_count == 0


@pytest.mark.parametrize("offset", [0, 0x10CF] + [i * 43 for i in range(1, 99)])
def test_extension_j_uses_cjk_reading_weight_everywhere(offset):
    char = chr(0x323B0 + offset)
    assert character_units(char) == 1
    assert reading_units(char * 19) == 19
    assert line_limit(char * 19) == 18
    assert cps([char * 19], 1000) == 19
    codes = {issue.code for issue in check([Cue(1, 0, 1000, [char * 19])], max_cps=18)}
    assert {"line_length", "cps"} <= codes


@pytest.mark.parametrize("seed", range(120))
def test_merge_matches_exhaustive_greedy_oracle(seed):
    rng = random.Random(0x8000 + seed)
    groups = [[Cue(i, start := rng.randrange(12), start + rng.randrange(1, 10), [f"{side}{i}"])
               for i in range(rng.randrange(1, 12))] for side in "ps"]
    primary, secondary = groups
    before = copy.deepcopy(groups)
    swap, drop = bool(seed % 2), bool(seed % 3)
    available = sorted(enumerate(secondary), key=lambda pair: (pair[1].start_ms, pair[0]))
    expected = []
    for cue in sorted(primary, key=lambda c: c.start_ms):
        candidates = [(min(cue.end_ms, other.end_ms) - max(cue.start_ms, other.start_ms), i, other)
                      for i, other in available]
        best = max(candidates, key=lambda row: row[0], default=(0, None, None))
        if best[0] > 0:
            _, i, other = best
            available = [(j, c) for j, c in available if j != i]
            expected.append((cue.start_ms, cue.end_ms, other.lines + cue.lines if swap else cue.lines + other.lines))
        elif not drop:
            expected.append((cue.start_ms, cue.end_ms, cue.lines))
    if not drop:
        expected.extend((c.start_ms, c.end_ms, c.lines) for _, c in available)
    expected.sort(key=lambda row: row[0])
    result = merge(primary, secondary, swap, drop)
    assert [(c.start_ms, c.end_ms, c.lines) for c in result] == expected
    assert [c.index for c in result] == list(range(1, len(result) + 1))
    assert groups == before


@pytest.mark.parametrize("seed", range(80))
def test_split_partitions_millisecond_span_without_losing_visible_text(seed):
    rng = random.Random(0x8100 + seed)
    text = "".join(rng.choice("中A😀\U000323b0 \t") for _ in range(100))
    cue = Cue(77, seed, seed + rng.randrange(1, 1000), [text])
    before = copy.deepcopy(cue)
    result = split([cue], max_cps=rng.choice([0.1, 1, 5]), max_line=4)
    assert result[0].start_ms == cue.start_ms and result[-1].end_ms == cue.end_ms
    assert all(a.end_ms == b.start_ms for a, b in zip(result, result[1:]))
    assert all(c.end_ms > c.start_ms for c in result)
    visible = lambda s: "".join(c for c in s if not c.isspace())
    assert visible("".join(line for c in result for line in c.lines)) == visible(text)
    assert all(reading_units(line) <= 4 for c in result for line in c.lines)
    assert cue == before


@pytest.mark.parametrize("seed", range(100))
def test_qa_overlap_codes_match_all_previous_intervals(seed):
    rng = random.Random(0x8200 + seed)
    cues = [Cue(i, start := rng.randrange(100), start + rng.randrange(1, 40), ["x"])
            for i in range(15)]
    ordered = sorted(cues, key=lambda c: c.start_ms)
    expected = {c.index for i, c in enumerate(ordered)
                if any(p.end_ms > c.start_ms for p in ordered[:i])}
    actual = {i.cue_index for i in check(cues) if i.code == "overlap"}
    assert actual == expected
