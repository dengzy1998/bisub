"""Round 19 parser fuzzing and Unicode contract probes."""

import random
import pytest

from bisub.formats import (
    format_timestamp, parse_ass, parse_srt, parse_vtt, timestamp_ms,
    write_srt, write_vtt,
)
from bisub.io import decode_bytes
from bisub.model import Cue
from bisub.operations import split, wrap_line
from bisub.units import line_limit, reading_units


PARSERS = (parse_srt, parse_vtt, parse_ass)
FUZZ_CHARS = "abcXYZ0123,:.{}[]\\/<>\t\n\r\x00\x01\x7f\ufeff-->"
UNICODE_CHARS = "中文漢字かなカナ한글😀🧪𠀀éＡ\u200d\u200f\u2067\u2028\u2029\ufe0f\ufdd0\x00\x01"


@pytest.mark.parametrize("seed", range(1500))
def test_seeded_malformed_container_fuzz_keeps_reader_results_well_formed(seed):
    rng = random.Random(0x190001 + seed)
    source = "".join(rng.choice(FUZZ_CHARS) for _ in range(rng.randrange(300)))
    if seed % 4 == 0:
        source += f"\n{seed}\n{rng.choice(('00:00:01,000', '99:99:99.999', '1:02:03.04'))} --> 00:00:02,000\n" + source[:20]
    for parser in PARSERS:
        result = parser(source)
        assert result.skipped_count >= 0
        for cue in result.cues:
            assert 0 <= cue.start_ms <= cue.end_ms
            assert all(isinstance(line, str) for line in cue.lines)


@pytest.mark.parametrize("seed", range(1500))
def test_timestamp_decimal_and_range_fuzz_matches_integer_reference(seed):
    rng = random.Random(0x190002 + seed)
    hours, minutes, seconds, millis = rng.randrange(1_000_000), rng.randrange(60), rng.randrange(60), rng.randrange(1000)
    expected = ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis
    stamp = f"{hours}:{minutes:02}:{seconds:02},{millis:03}"
    assert timestamp_ms(stamp) == expected
    assert timestamp_ms(format_timestamp(expected)) == expected
    assert timestamp_ms(format_timestamp(expected, vtt=True)) == expected
    assert timestamp_ms(format_timestamp(expected, ass=True)) == expected // 10 * 10
    for invalid in (f"{hours}:60:{seconds:02},000", f"{hours}:{minutes:02}:60,000", f"{hours}:{minutes:02}:{seconds:02},1234"):
        with pytest.raises(ValueError):
            timestamp_ms(invalid)


@pytest.mark.parametrize("seed", range(1500))
def test_srt_and_vtt_preserve_unicode_format_controls_and_separators(seed):
    rng = random.Random(0x190003 + seed)
    text = "payload:" + "".join(rng.choice(UNICODE_CHARS) for _ in range(1 + seed % 70))
    start = rng.randrange(0, 3_000_000_000)
    cue = Cue(seed + 7, start, start + 1_234, [text, "tail " + text])
    assert parse_srt(write_srt([cue])).cues[0].lines == cue.lines
    assert parse_vtt(write_vtt([cue])).cues[0].lines == cue.lines


@pytest.mark.parametrize("seed", range(1500))
def test_unicode_word_wrapping_never_splits_or_loses_nonspace_scalars(seed):
    rng = random.Random(0x190004 + seed)
    alphabet = "中文かな한😀𠀀éＡ\u200d\u2067\u2028\u2029x"
    text = "".join(rng.choice(alphabet) for _ in range(1 + seed % 160))
    limit = float(1 + seed % 30)
    lines = wrap_line(text, limit)
    assert "".join(lines) == text.replace("\u2028", "").replace("\u2029", "")
    assert len(lines) - 1 >= text.count("\u2028") + text.count("\u2029")
    assert all(reading_units(line) <= line_limit(line, limit) for line in lines)


@pytest.mark.parametrize("seed", range(1500))
def test_utf8_bom_and_multibyte_decode_round_trip(seed):
    rng = random.Random(0x190005 + seed)
    text = "字幕:" + "".join(rng.choice(UNICODE_CHARS) for _ in range(1 + seed % 100))
    encoded = text.encode("utf-8")
    assert decode_bytes(encoded) == text
    assert decode_bytes(b"\xef\xbb\xbf" + encoded) == text


@pytest.mark.parametrize("seed", range(1500))
def test_duplicate_and_malformed_ass_format_headers_skip_dialogue(seed):
    fields = "Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    duplicate = fields.replace("Style", "Start", 1)
    valid = f"[Events]\nFormat: {fields}\nDialogue: 0,0:00:01.00,0:00:02.00,D,,0,0,0,,字{seed}"
    invalid = f"[Events]\nFormat: {duplicate}\nDialogue: 0,0:00:01.00,0:00:02.00,D,,0,0,0,,字{seed}"
    assert len(parse_ass(valid).cues) == 1
    assert parse_ass(invalid).cues == []
    assert parse_ass(invalid).skipped_count == 1


@pytest.mark.parametrize("seed", range(645))
def test_split_fuzz_preserves_unicode_payload_and_full_time_span(seed):
    rng = random.Random(0x190007 + seed)
    text = "".join(rng.choice("中文😀𠀀é\u200dＡxyz") for _ in range(1 + seed % 220))
    start = rng.randrange(100_000)
    duration = 1 + rng.randrange(1, 30_000)
    result = split([Cue(9, start, start + duration, [text])], max_cps=1 + rng.randrange(25))
    assert "".join(line for cue in result for line in cue.lines) == text
    assert result[0].start_ms == start
    assert result[-1].end_ms == start + duration
    assert all(left.end_ms == right.start_ms for left, right in zip(result, result[1:]))
