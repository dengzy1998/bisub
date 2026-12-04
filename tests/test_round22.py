"""Round 22 deterministic parser boundary and Unicode stress samples."""
import random

import pytest

from bisub.formats import parse_srt, parse_vtt, timestamp_ms, format_timestamp
from bisub.io import decode_bytes
from bisub.model import Cue


@pytest.mark.parametrize("seed", range(6000))
def test_random_timestamp_spellings_match_independent_integer_oracle(seed):
    rng = random.Random(0x220001 + seed)
    hours, minutes, seconds, millis = (rng.randrange(1_000_000), rng.randrange(60),
                                      rng.randrange(60), rng.randrange(1000))
    value = f"{hours}:{minutes:02}:{seconds:02}{rng.choice(',.')}{millis:03}"
    expected = ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis
    assert timestamp_ms(value) == expected
    for vtt in (False, True):
        assert timestamp_ms(format_timestamp(expected, vtt=vtt)) == expected


@pytest.mark.parametrize("seed", range(5500))
def test_random_separator_and_unicode_payload_survive_both_timed_parsers(seed):
    rng = random.Random(0x220002 + seed)
    payload = "".join(rng.choice("中𠀀😀é\u200d\u2067\u2028\u2029\ufdd0\t ")
                      for _ in range(1 + seed % 100))
    sep = rng.choice(("\n", "\r\n", "\r"))
    srt = sep.join(("1", "00:00:01,234 --> 00:00:02,345", payload))
    vtt = "WEBVTT" + sep + sep + sep.join(("cue-id", "00:00:01.234 --> 00:00:02.345", payload))
    expected = [Cue(1, 1234, 2345, [payload])]
    assert parse_srt(srt).cues == expected
    assert parse_vtt(vtt).cues == expected


@pytest.mark.parametrize("seed", range(5000))
def test_malformed_time_and_surrounding_blank_noise_never_eats_next_cue(seed):
    rng = random.Random(0x220003 + seed)
    bad = rng.choice(("00:60:00,000", "00:00:60.000", "1:2:03,000", "00:00:00,0000",
                      "１２:00:00,000", "-1:00:00,000", "9999999:00:00,000"))
    noise = rng.choice((" ", "\t", " \t \t", "\v", "\u00a0"))
    text = (f"00:00:01,000 --> 00:00:02,000\nfirst\n\n{noise}\n\n"
            f"00:00:00,000 --> {bad}\nignored\n\n"
            "00:00:03,000 --> 00:00:04,000\nlast")
    result = parse_srt(text)
    assert [(cue.start_ms, cue.end_ms, cue.lines) for cue in result.cues] == [
        (1000, 2000, ["first"]), (3000, 4000, ["last"])]
    assert result.skipped_count == 1


@pytest.mark.parametrize("seed", range(4691))
def test_random_utf8_and_legacy_payloads_are_lossless_or_rejected(seed):
    rng = random.Random(0x220004 + seed)
    text = "".join(chr(cp) for cp in (rng.choice((0x41, 0x4e2d, 0x20000, 0x1f600,
                                                   0x301, 0x2028, 0x2067))
                                             for _ in range(1 + seed % 90)))
    encoded = text.encode("utf-8")
    assert decode_bytes(encoded) == text
    assert decode_bytes(b"\xef\xbb\xbf" + encoded) == text
    invalid = rng.randbytes(1 + seed % 12)
    try:
        decoded = decode_bytes(invalid)
    except (ValueError, UnicodeError):
        return
    assert "\ufffd" not in decoded
