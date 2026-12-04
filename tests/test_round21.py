"""Round 21 seeded subtitle round trips, timestamp edges, and malformed ASS."""
import random
import re

import pytest

from bisub.formats import (
    MAX_TIMESTAMP_MS,
    _strip_ass_tags,
    format_timestamp,
    parse_srt,
    parse_vtt,
    timestamp_ms,
    write_srt,
    write_vtt,
)
from bisub.io import decode_bytes
from bisub.model import Cue


UNICODE = "中𠀀😀ééＡ\u00a0\u200d\u2067\u2028\u2029\ufdd0\U000e0100"


@pytest.mark.parametrize("seed", range(6000))
def test_srt_vtt_writer_round_trip_seeded_unicode_payload(seed):
    rng = random.Random(0x210001 + seed)
    text = "".join(rng.choice(UNICODE) for _ in range(1 + seed % 80))
    start = rng.randrange(MAX_TIMESTAMP_MS)
    end = min(MAX_TIMESTAMP_MS, start + rng.randrange(1, 100_000))
    cue = Cue(1, start, end, [text])
    assert parse_srt(write_srt([cue])).cues == [cue]
    assert parse_vtt(write_vtt([cue])).cues == [cue]


@pytest.mark.parametrize("seed", range(4500))
def test_timestamp_format_parse_is_exact_at_random_and_range_edges(seed):
    rng = random.Random(0x210002 + seed)
    value = rng.choice((0, 1, 999, 1000, MAX_TIMESTAMP_MS - 1,
                        MAX_TIMESTAMP_MS, rng.randrange(MAX_TIMESTAMP_MS + 1)))
    for style in ({}, {"ass": True}, {"vtt": True}):
        if style.get("ass"):
            # ASS stores centiseconds, so assert the specified truncation.
            assert timestamp_ms(format_timestamp(value, **style)) == value // 10 * 10
        else:
            assert timestamp_ms(format_timestamp(value, **style)) == value


@pytest.mark.parametrize("seed", range(3000))
def test_ass_brace_override_removal_matches_non_regex_reference(seed):
    rng = random.Random(0x210003 + seed)
    tokens = ("literal", "{\\b1}", "{font,逗号}", "{", "}", "{{nested}", "é", "𠀀")
    source = "".join(rng.choice(tokens) for _ in range(1 + seed % 40))
    # The reader drops each opening brace through the next closing brace and
    # retains unmatched opening braces as literal text.
    expected, cursor = [], 0
    while True:
        left = source.find("{", cursor)
        if left < 0:
            expected.append(source[cursor:])
            break
        right = source.find("}", left + 1)
        if right < 0:
            expected.append(source[cursor:])
            break
        expected.extend((source[cursor:left], ""))
        cursor = right + 1
    assert _strip_ass_tags(source) == "".join(expected)


@pytest.mark.parametrize("seed", range(2801))
def test_utf8_bom_decode_preserves_random_valid_unicode_scalars(seed):
    rng = random.Random(0x210004 + seed)
    chars = []
    while len(chars) < 1 + seed % 70:
        codepoint = rng.randrange(0x110000)
        if not 0xD800 <= codepoint <= 0xDFFF:
            chars.append(chr(codepoint))
    original = "".join(chars)
    assert decode_bytes(b"\xef\xbb\xbf" + original.encode("utf-8")) == original
