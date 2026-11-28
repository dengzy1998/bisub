"""Round-7 generated Unicode and operation invariants."""

import random

import pytest

from bisub.formats import parse_ass, parse_srt, parse_vtt, write_ass, write_srt, write_vtt
from bisub.model import Cue
from bisub.operations import merge, wrap_line
from bisub.units import reading_units


TEXT_ALPHABET = "abcXYZ0123 中日かな한😀𠀀\t\u00a0\u2028\u0301!?.,"


@pytest.mark.parametrize("seed", range(120))
def test_generated_unicode_cues_round_trip_all_formats(seed):
    rng = random.Random(seed + 0x7000)
    lines = []
    for _ in range(1 + seed % 4):
        line = "".join(rng.choice(TEXT_ALPHABET) for _ in range(rng.randrange(1, 30)))
        lines.append(line if any(not char.isspace() for char in line) else line + "x")
    cue = Cue(91, seed * 17, seed * 17 + 2_000, lines)
    expected = Cue(1, cue.start_ms, cue.end_ms, lines)
    assert parse_srt(write_srt([cue])).cues == [expected]
    assert parse_vtt(write_vtt([cue])).cues == [expected]
    ass_expected = Cue(1, cue.start_ms // 10 * 10, cue.end_ms // 10 * 10, lines)
    assert parse_ass(write_ass([cue])).cues == [ass_expected]


@pytest.mark.parametrize("seed", range(100))
def test_generated_merges_are_one_to_one_and_leave_inputs_unchanged(seed):
    rng = random.Random(seed + 0x7100)
    primary = [Cue(i, start := rng.randrange(0, 8_000), start + rng.randrange(1, 1_500), [f"p{i}"])
               for i in range(1, 1 + rng.randrange(1, 12))]
    secondary = [Cue(i, start := rng.randrange(0, 8_000), start + rng.randrange(1, 1_500), [f"s{i}"])
                 for i in range(1, 1 + rng.randrange(1, 12))]
    before = [[(c.index, c.start_ms, c.end_ms, list(c.lines)) for c in group]
              for group in (primary, secondary)]
    result = merge(primary, secondary)
    dropped = merge(primary, secondary, drop_unmatched=True)
    assert [cue.index for cue in result] == list(range(1, len(result) + 1))
    assert len(dropped) <= min(len(primary), len(secondary))
    for cue in result:
        source = primary if any(line.startswith("p") for line in cue.lines) else secondary
        assert any(cue.start_ms == original.start_ms and cue.end_ms == original.end_ms
                   for original in source)
    assert [[(c.index, c.start_ms, c.end_ms, c.lines) for c in group]
            for group in (primary, secondary)] == before


@pytest.mark.parametrize("seed", range(120))
def test_generated_wrapping_preserves_visible_order_and_line_budget(seed):
    rng = random.Random(seed + 0x7200)
    source = "".join(rng.choice(TEXT_ALPHABET) for _ in range(rng.randrange(1, 180)))
    limit = rng.choice((2, 3, 4, 5, 6, 7.5))
    wrapped = wrap_line(source, limit)
    visible = lambda value: "".join(char for char in value if not char.isspace())
    assert visible("".join(wrapped)) == visible(source)
    assert all(reading_units(line) <= limit for line in wrapped)


@pytest.mark.parametrize("reader", [parse_srt, parse_vtt, parse_ass])
@pytest.mark.parametrize("hours", ["0", "00", "1", "09", "123", "999999"])
def test_timestamp_hour_width_edges_parse_consistently(reader, hours):
    separator = "," if reader is parse_srt else "."
    fraction = "00" if reader is parse_ass else "000"
    stamp = f"{hours}:00:00{separator}{fraction}"
    if reader is parse_ass:
        source = f"[Events]\nDialogue: 0,{stamp},{hours}:00:01.00,Default,,0,0,0,,x"
    else:
        source = f"{stamp} --> {hours}:00:01{separator}{fraction}\nx"
    parsed = reader(source)
    assert parsed.skipped_count == 0
    assert len(parsed.cues) == 1

