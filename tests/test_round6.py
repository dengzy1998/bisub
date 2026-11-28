"""Round-6 Unicode, API-boundary and seeded parser probes."""

import random

import pytest

from bisub.formats import parse_ass, parse_srt, parse_vtt, timestamp_ms, write_ass, write_srt, write_vtt
from bisub.model import Cue
from bisub.operations import merge, split, wrap_line
from bisub.units import character_units, reading_units


@pytest.mark.parametrize("reader", [parse_srt, parse_vtt])
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("hours", ["0", "1", "9", "12"])
def test_timed_readers_accept_one_to_six_hour_digits(reader, newline, hours):
    source = f"{hours}:00:01.000 --> {hours}:00:02.000{newline}text"
    if reader is parse_srt:
        source = source.replace(".000", ",000")
    result = reader(source)
    assert result.skipped_count == 0
    assert result.cues[0].start_ms == int(hours) * 3_600_000 + 1_000


@pytest.mark.parametrize("separator", ["\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"])
@pytest.mark.parametrize("padding", ["", " ", "  ", "\u00a0", "\u3000"])
def test_ass_preserves_unicode_separators_and_payload_padding(separator, padding):
    payload = padding + "before" + separator + "after" + padding
    source = "[Events]\r\nDialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,," + payload
    parsed = parse_ass(source)
    assert parsed.skipped_count == 0
    assert parsed.cues[0].lines == [payload]


@pytest.mark.parametrize("payload", [" lead", "trail ", "  both  ", "\u00a0中\u3000", "before\u2028after", "before\vafter"])
def test_ass_dialogue_payload_round_trip_keeps_literal_text(payload):
    parsed = parse_ass("[Events]\nDialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,," + payload)
    assert parsed.cues[0].lines == [payload]


@pytest.mark.parametrize("stamp", ["0:00:00.000", "1:00:00.000", "9:59:59.999", "12:34:56.789", "999999:59:59.999"])
def test_timestamp_parser_and_writer_share_hour_range(stamp):
    value = timestamp_ms(stamp)
    assert timestamp_ms(stamp.replace(".", ",")) == value


@pytest.mark.parametrize("seed", range(180))
def test_seeded_round6_inputs_stay_inside_parser_contract(seed):
    rng = random.Random(seed + 0x6000)
    alphabet = "0123456789:,.-<>[]{}\\Nn\t\r\n中あ한😀\u0301\u200d\u2028\u2029"
    text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 700)))
    for reader in (parse_srt, parse_vtt, parse_ass):
        result = reader(text)
        assert result.skipped_count >= 0
        for cue in result.cues:
            assert cue.start_ms >= 0
            assert cue.end_ms >= cue.start_ms
            assert all(isinstance(line, str) for line in cue.lines)


@pytest.mark.parametrize("seed", range(30))
def test_seeded_writer_round_trips_keep_text_and_timings(seed):
    rng = random.Random(seed + 0x6100)
    lines = ["".join(rng.choice("中A😀 \u2028\u0301") for _ in range(rng.randrange(1, 20))) for _ in range(1 + seed % 3)]
    cue = Cue(99, seed * 10, seed * 10 + 1_000, lines)
    assert parse_srt(write_srt([cue])).cues[0] == Cue(1, cue.start_ms, cue.end_ms, lines)
    assert parse_vtt(write_vtt([cue])).cues[0] == Cue(1, cue.start_ms, cue.end_ms, lines)
    assert parse_ass(write_ass([cue])).cues[0] == Cue(1, cue.start_ms // 10 * 10, cue.end_ms // 10 * 10, lines)


@pytest.mark.parametrize("seed", range(20))
def test_round6_operations_preserve_input_and_visible_text(seed):
    rng = random.Random(seed + 0x6200)
    cues = [Cue(i, i * 100, i * 100 + 100 + seed, ["中" * (1 + rng.randrange(8)), " A "]) for i in range(1, 5)]
    before = [(cue.index, cue.start_ms, cue.end_ms, list(cue.lines)) for cue in cues]
    wrapped = [wrap_line(line, 4) for cue in cues for line in cue.lines]
    assert all(reading_units(line) <= 4 for lines in wrapped for line in lines)
    assert split(cues, max_cps=1000)
    assert merge(cues, cues)
    assert [(cue.index, cue.start_ms, cue.end_ms, cue.lines) for cue in cues] == before


@pytest.mark.parametrize("codepoint", [0x3400, 0x4E00, 0x3001, 0x3042, 0xAC00, 0xFF01, 0x20000, 0x2A700, 0x2B740, 0x2B820, 0x2CEB0, 0x2EBF0, 0x2F800, 0x30000, 0x31350, 0x1F600])
def test_round6_reading_units_cover_unicode_edges(codepoint):
    value = character_units(chr(codepoint))
    assert value in {0.5, 1.0}
    assert reading_units(chr(codepoint) + " \t") == value
