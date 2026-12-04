"""Round 17: malformed streams, Unicode scalars and independent oracles."""
from copy import deepcopy
import random

import pytest

from bisub.formats import parse_ass, parse_srt, parse_vtt, write_srt, write_vtt
from bisub.io import decode_bytes
from bisub.model import Cue
from bisub.operations import split, wrap_line
from bisub.qa import check
from bisub.units import character_units, line_limit, reading_units


SCALARS = "中𠀀\U000323b0カ한😀e\u0301\u200d\u2067\u2028\u2029\u3000Ａ！abc-_/"
MALFORMED = "<>[]{}\\,;:!?&\x00\x01\x02\x03\x7f\t\n\r"


@pytest.mark.parametrize("seed", range(1200))
def test_random_malformed_subtitle_containers_are_deterministic(seed):
    rng = random.Random(0x170001 + seed)
    source = "".join(rng.choice(SCALARS + MALFORMED) for _ in range(rng.randrange(0, 600)))
    for parser in (parse_srt, parse_vtt, parse_ass):
        first = parser(source)
        second = parser(source)
        assert first == second
        assert all(isinstance(cue.index, int) for cue in first.cues)
        assert all(cue.start_ms <= cue.end_ms for cue in first.cues)


@pytest.mark.parametrize("seed", range(1000))
def test_unicode_cue_text_survives_srt_and_vtt_serialization(seed):
    rng = random.Random(0x170002 + seed)
    lines = ["".join(rng.choice(SCALARS) for _ in range(rng.randrange(1, 36)))
             for _ in range(1 + seed % 3)]
    cue = Cue(seed + 1, seed % 1000, seed % 1000 + 1234, lines)
    srt = parse_srt(write_srt([cue]))
    vtt = parse_vtt(write_vtt([cue]))
    assert srt.cues[0].lines == lines
    assert vtt.cues[0].lines == lines
    assert srt.cues[0].start_ms == cue.start_ms
    assert vtt.cues[0].end_ms == cue.end_ms


@pytest.mark.parametrize("seed", range(1000))
def test_ass_unicode_payload_and_schema_recovery_are_independent(seed):
    rng = random.Random(0x170003 + seed)
    fields = ["Layer", "Start", "End", "Style", "Name", "MarginL", "MarginR", "MarginV", "Effect"]
    rng.shuffle(fields)
    fields.append("Text")
    payload = "".join(rng.choice(SCALARS) for _ in range(18)) + r"\Ntail\h"
    values = {"Layer": "0", "Start": "0:00:01.23", "End": "0:00:03.45", "Style": "Default",
              "Name": "", "MarginL": "0", "MarginR": "0", "MarginV": "0", "Effect": "", "Text": payload}
    source = "[Events]\nFormat: Start, End, Text, Text\nDialogue: bad\nFormat: " + ",".join(fields)
    source += "\nDialogue: " + ",".join(values[field] for field in fields)
    result = parse_ass(source)
    assert result.skipped_count == 1
    assert result.cues[0].start_ms == 1230 and result.cues[0].end_ms == 3450
    expected_payload = payload.replace(r"\N", "\n").replace(r"\h", " ")
    assert result.cues[0].lines == expected_payload.split("\n")


@pytest.mark.parametrize("seed", range(1000))
def test_utf8_decoder_preserves_random_unicode_scalars(seed):
    rng = random.Random(0x170004 + seed)
    value = "".join(rng.choice(SCALARS) for _ in range(1 + seed % 80))
    assert decode_bytes(value.encode("utf-8")) == value


@pytest.mark.parametrize("seed", range(1000))
def test_wrapping_and_split_preserve_unicode_nonspace_sequence(seed):
    rng = random.Random(0x170005 + seed)
    text = "".join(rng.choice(SCALARS + " \t") for _ in range(5 + seed % 90))
    limit = rng.choice([1, 1.5, 2, 3.5, 8, 18, 21])
    wrapped = wrap_line(text, limit)
    assert "".join(c for c in "".join(wrapped) if not c.isspace()) == "".join(c for c in text if not c.isspace())
    assert all(reading_units(line) <= limit for line in wrapped)
    cue = Cue(1, 100, 100 + 1000 + seed % 5000, [text])
    before = deepcopy(cue)
    result = split([cue], max_cps=20 + seed % 10, max_line=limit)
    assert cue == before
    assert result[0].start_ms == cue.start_ms and result[-1].end_ms == cue.end_ms
    assert "".join(c for c in "\n".join("\n".join(c.lines) for c in result) if not c.isspace()) == "".join(c for c in text if not c.isspace())


@pytest.mark.parametrize("seed", range(800))
def test_unicode_unit_and_qa_boundaries_use_the_same_scalar_oracle(seed):
    rng = random.Random(0x170006 + seed)
    text = "".join(rng.choice(SCALARS) for _ in range(1 + seed % 40))
    expected = sum(character_units(char) for char in text)
    assert reading_units(text) == expected
    limit = max(1, expected + 2)
    cue = Cue(seed + 1, 0, 10000, [text])
    issues = check([cue], max_cps=expected / 10 + 1, max_line=limit,
                   min_duration_ms=0, max_duration_ms=10000)
    assert "line_length" not in {issue.code for issue in issues}
