"""Round 15: independent timing, Unicode, recovery and ownership contracts."""
from copy import deepcopy
import random

import pytest

from bisub.formats import (MAX_TIMESTAMP_MS, format_timestamp, parse_ass,
                           parse_srt, parse_vtt, timestamp_ms, write_ass,
                           write_srt, write_vtt)
from bisub.model import Cue
from bisub.operations import fix, renumber, shift, split, wrap_line
from bisub.qa import check, report
from bisub.units import reading_units


def scalar_text(rng, size):
    # Include noncharacters, private use, newer ideographs, bidi and joiners.
    alphabet = "中𠀀\U000323b0😀e\u0301\u200d\u2066\u2069\ue001\ufffe\u2028\u2029"
    return "".join(rng.choice(alphabet) for _ in range(size))


@pytest.mark.parametrize("seed", range(500))
def test_shift_matches_integer_oracle_and_does_not_alias_any_input(seed):
    rng = random.Random(0xB15001 + seed)
    cues = [Cue(rng.randrange(100), start, start + rng.randrange(0, 2000),
                [scalar_text(rng, 12), str(i)])
            for i, start in enumerate(rng.randrange(-3000, 3000) for _ in range(9))]
    offset = rng.randrange(-3000, 3000)
    saved = deepcopy(cues)
    expected = [(max(0, c.start_ms + offset), max(0, c.end_ms + offset), c.lines)
                for c in saved if c.end_ms + offset >= 0]
    result = shift(cues, offset)
    assert [(c.start_ms, c.end_ms, c.lines) for c in result] == expected
    assert [c.index for c in result] == list(range(1, len(result) + 1))
    for cue in result:
        cue.lines.append("new")
    assert cues == saved


@pytest.mark.parametrize("seed", range(500))
def test_fix_matches_stable_sort_adjacent_clamp_oracle_and_is_idempotent(seed):
    rng = random.Random(0xB15002 + seed)
    cues = [Cue(i + 20, start, start + rng.randrange(-4, 20),
                [scalar_text(rng, 8)] if i % 4 else [" \t\u2003", ""])
            for i, start in enumerate(rng.randrange(-5, 20) for _ in range(15))]
    before = deepcopy(cues)
    kept = sorted((c for c in before if any(s.strip() for s in c.lines)), key=lambda c: c.start_ms)
    expected = [Cue(i + 1, c.start_ms,
                    min(c.end_ms, kept[i + 1].start_ms) if i + 1 < len(kept) else c.end_ms,
                    c.lines[:]) for i, c in enumerate(kept)]
    result = fix(cues)
    assert result == expected
    assert fix(result) == result
    assert cues == before
    if result:
        result[0].lines.clear()
    assert cues == before


@pytest.mark.parametrize("seed", range(500))
def test_format_conversion_chain_preserves_scalar_text_and_ass_precision(seed):
    rng = random.Random(0xB15003 + seed)
    cues = [Cue(i + 1, start, start + rng.randrange(0, 8000), [scalar_text(rng, 25), f"line,{i}"])
            for i, start in enumerate(rng.randrange(0, 10**10) for _ in range(4))]
    before = deepcopy(cues)
    ass = parse_ass(write_ass(cues))
    expected = [Cue(c.index, c.start_ms // 10 * 10, c.end_ms // 10 * 10, c.lines[:]) for c in cues]
    assert ass.skipped_count == 0 and ass.cues == expected
    srt = parse_srt(write_srt(ass.cues))
    vtt = parse_vtt(write_vtt(srt.cues))
    assert srt.skipped_count == vtt.skipped_count == 0
    assert vtt.cues == expected
    assert cues == before


@pytest.mark.parametrize("seed", range(500))
def test_random_malformed_blocks_are_counted_and_recovery_is_local(seed):
    rng = random.Random(0xB15004 + seed)
    chunks, expected, bad = [], [], 0
    for i in range(12):
        if rng.randrange(3):
            start = rng.randrange(0, MAX_TIMESTAMP_MS - 5000)
            text = scalar_text(rng, 14)
            chunks.append(f"{i+1}\n{format_timestamp(start)} --> {format_timestamp(start+5000)}\n{text}")
            expected.append(Cue(i + 1, start, start + 5000, [text]))
        else:
            # Every branch is invalid independently of the parser's regex.
            malformed = rng.choice(["not a timestamp", "00:99:00,000 --> 00:00:00,000",
                                    "00:00:03,000 --> 00:00:01,000", "00:00:01,000 --> nope"])
            chunks.append(f"{i+1}\n{malformed}\nignored-{i}")
            bad += 1
    separator = rng.choice(["\n\n", "\n \n\t\n", "\n\t \n \n\n"])
    source = separator.join(chunks) + "\n\n"
    newline = ("\n", "\r\n", "\r")[seed % 3]
    for parser in (parse_srt, parse_vtt):
        result = parser(source.replace("\n", newline))
        assert result.cues == expected
        assert result.skipped_count == bad


@pytest.mark.parametrize("seed", range(500))
def test_wrapping_and_segmentation_preserve_nonspace_scalar_sequence(seed):
    rng = random.Random(0xB15005 + seed)
    text = "  " + " \t\u2003".join(scalar_text(rng, rng.randrange(1, 12)) for _ in range(12)) + "  "
    limit = rng.choice([1, 1.5, 2, 3.5, 8, 18, 21])
    duration = rng.randrange(1, 200)
    cue = Cue(90, 123, 123 + duration, [text])
    before = deepcopy(cue)
    output = split([cue], max_cps=rng.choice([0.01, 5, 100]), max_line=limit)
    flattened = "".join(s for c in output for s in c.lines)
    assert "".join(c for c in flattened if not c.isspace()) == "".join(c for c in text if not c.isspace())
    assert all(reading_units(line) <= limit for c in output for line in c.lines)
    assert output[0].start_ms == 123 and output[-1].end_ms == 123 + duration
    assert all(a.end_ms == b.start_ms for a, b in zip(output, output[1:]))
    assert all(c.end_ms > c.start_ms for c in output)
    assert cue == before
    assert wrap_line("", limit) == [""]


@pytest.mark.parametrize("seed", range(500))
def test_qa_threshold_equality_and_report_accounting_are_independent(seed):
    rng = random.Random(0xB15006 + seed)
    units = rng.randrange(1, 80)
    duration = rng.randrange(1, 20) * 1000
    # ASCII is one half unit and CJK is one unit, independently of the API.
    text = "A" * (units * 2) if seed % 2 else "中" * units
    cue = Cue(seed + 1, 1000, 1000 + duration, [text])
    kwargs = dict(max_cps=units * 1000 / duration, max_line=units,
                  min_duration_ms=duration, max_duration_ms=duration)
    # At the default 21-unit limit, CJK-heavy lines deliberately use 18.
    expected_equal = {"line_length"} if units == 21 and seed % 2 == 0 else set()
    assert {i.code for i in check([cue], **kwargs)} == expected_equal
    violations = check([cue], max_cps=kwargs['max_cps'] / 2,
                       max_line=max(1, units / 2), min_duration_ms=0, max_duration_ms=duration - 1)
    codes = {i.code for i in violations}
    assert codes == ({"cps", "duration_long", "line_length"} if units > 1 else {"cps", "duration_long"})
    summary = report(violations)
    assert summary['errors'] == 0 and summary['warnings'] == len(codes)
    assert all(i['cue_index'] == seed + 1 and i['severity'] == 'warning' for i in summary['issues'])


@pytest.mark.parametrize("seed", range(400))
def test_timestamp_boundaries_and_copy_ownership_under_extreme_hours(seed):
    rng = random.Random(0xB15007 + seed)
    value = MAX_TIMESTAMP_MS - rng.randrange(0, 10**7)
    h, remainder = divmod(value, 3600000)
    m, remainder = divmod(remainder, 60000)
    s, ms = divmod(remainder, 1000)
    assert format_timestamp(value) == f"{h:02}:{m:02}:{s:02},{ms:03}"
    assert timestamp_ms(format_timestamp(value)) == value
    assert timestamp_ms(format_timestamp(value, ass=True)) == value // 10 * 10
    with pytest.raises(ValueError, match="six-digit"):
        format_timestamp(MAX_TIMESTAMP_MS + seed + 1)
    source = [Cue(90, value, value, [scalar_text(rng, 10)])]
    copied = renumber(source)
    assert copied[0].index == 1 and copied[0].lines == source[0].lines
    copied[0].lines.clear()
    assert source[0].lines
