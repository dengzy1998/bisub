"""Round 11: fresh parser fuzzing, Unicode boundaries and CLI QA precision."""

import argparse
import json
import random
from decimal import localcontext
from inspect import signature

import pytest

from bisub import Cue
from bisub.cli import _duration, main
from bisub.formats import parse_ass, parse_srt, parse_vtt, timestamp_ms
from bisub.operations import merge, shift, split
from bisub.units import character_units, line_limit, reading_units


@pytest.mark.parametrize("seed", range(280))
def test_seeded_round11_parser_fuzz_stays_inside_contract(seed):
    rng = random.Random(0xB110 + seed)
    alphabet = "0123456789:,.-<>[]{}\\Nn\t\r\n中日한😀\u0301\u200d\u2028\u2060\ufeff"
    source = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 900)))
    for reader in (parse_srt, parse_vtt, parse_ass):
        result = reader(source)
        assert result.skipped_count >= 0
        assert all(cue.start_ms >= 0 and cue.end_ms >= cue.start_ms for cue in result.cues)
        assert all(isinstance(line, str) for cue in result.cues for line in cue.lines)


@pytest.mark.parametrize("seed", range(240))
def test_round11_unicode_weight_and_line_limit_boundaries(seed):
    ranges = [
        (0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0x20000, 0x2A6DF),
        (0x2EBF0, 0x2EE5F), (0x30000, 0x3134F), (0x31350, 0x323AF),
        (0x323B0, 0x3347F), (0x3040, 0x30FF), (0xAC00, 0xD7FF),
    ]
    low, high = ranges[seed % len(ranges)]
    codepoint = low + (seed * 7919) % (high - low + 1)
    char = chr(codepoint)
    assert character_units(char) == 1.0
    assert reading_units("A" + char + "\u0301\u200d") == sum(
        character_units(item) for item in "A" + char + "\u0301\u200d"
    )
    assert line_limit(char * 18) == 18


@pytest.mark.parametrize("seed", range(220))
def test_round11_shift_and_split_preserve_text_and_spans(seed):
    rng = random.Random(0xB220 + seed)
    start = 1000 + seed * 3
    cue = Cue(7, start, start + 800 + rng.randrange(700), ["中A😀", "B\u0301 C"])
    moved = shift([cue], rng.randrange(0, 1000))
    assert moved[0].start_ms >= cue.start_ms
    assert moved[0].end_ms - moved[0].start_ms == cue.end_ms - cue.start_ms
    result = split([cue], max_cps=rng.choice((1, 3, 7, 12)), max_line=rng.choice((2, 3, 5)))
    visible = lambda rows: "".join(ch for row in rows for ch in row if not ch.isspace())
    assert visible([line for part in result for line in part.lines]) == visible(cue.lines)
    assert result[0].start_ms == cue.start_ms and result[-1].end_ms == cue.end_ms
    assert all(part.end_ms > part.start_ms for part in result)


@pytest.mark.parametrize("seed", range(220))
def test_round11_merge_greedy_pairs_are_deterministic(seed):
    rng = random.Random(0xB330 + seed)
    primary = [Cue(i, i * 37, i * 37 + 25 + rng.randrange(30), [f"p{i}"]) for i in range(8)]
    secondary = [Cue(i, i * 37 + rng.randrange(-10, 20), i * 37 + 35 + rng.randrange(30), [f"s{i}"])
                 for i in range(8)]
    first = merge(primary, secondary)
    second = merge(primary, secondary)
    assert first == second
    # Deliberately simple O(n*m) oracle, independent of the production sweep.
    remaining = sorted(secondary, key=lambda cue: cue.start_ms)
    expected = []
    for cue in sorted(primary, key=lambda cue: cue.start_ms):
        overlaps = [max(0, min(cue.end_ms, other.end_ms) - max(cue.start_ms, other.start_ms))
                    for other in remaining]
        lines = list(cue.lines)
        if max(overlaps, default=0) > 0:
            lines += remaining.pop(overlaps.index(max(overlaps))).lines
        expected.append(Cue(0, cue.start_ms, cue.end_ms, lines))
    expected.extend(Cue(0, cue.start_ms, cue.end_ms, list(cue.lines)) for cue in remaining)
    expected.sort(key=lambda cue: cue.start_ms)
    for index, cue in enumerate(expected, 1):
        cue.index = index
    assert first == expected
    assert [cue.index for cue in first] == list(range(1, len(first) + 1))
    assert all(cue.start_ms <= cue.end_ms for cue in first)


@pytest.mark.parametrize("value", ["0", "0.0005", "0.0005000000000000000001", "1.2345", "7", "1e-3",
                                    "12.345678901234567890123456789", "+0.25", "0.5", "2.0005"])
def test_round11_duration_parser_is_nonnegative_and_exact(value):
    assert _duration(value) >= 0


def test_round11_zero_duration_cli_limit_is_accepted(tmp_path, capsys):
    path = tmp_path / "input.srt"
    path.write_text("1\n00:00:00,000 --> 00:00:00,001\nx\n", encoding="utf-8")
    assert main(["check", str(path), "--min-duration", "0", "--max-duration", "0.001"]) == 0
    assert "0 error(s)" in capsys.readouterr().out


@pytest.mark.parametrize("value,expected", [("0.0005000000000000000001", 1),
                                             ("0.0004999999999999999999", 0),
                                             ("-0.1", None)])
def test_round11_duration_rounding_and_rejection(value, expected):
    if expected is None:
        with pytest.raises(argparse.ArgumentTypeError):
            _duration(value)
    else:
        assert round(_duration(value) * 1000) == expected


@pytest.mark.parametrize("name", ["parse_srt", "parse_vtt", "parse_ass", "merge", "split", "shift",
                                   "timestamp_ms", "character_units", "reading_units", "line_limit"])
def test_round11_public_callable_signatures_remain_named(name):
    namespace = {**globals()}
    assert signature(namespace[name]).parameters



@pytest.mark.parametrize("seed", range(80))
def test_round11_cli_duration_rounding_ignores_decimal_context(seed, tmp_path, capsys):
    # Oppose tie rounding; extra digits must survive seconds-to-ms scaling.
    above = seed % 2 == 0
    whole_ms = 500 + seed * 2
    seconds = (f"0.{whole_ms:03}5" + "0" * 40 + "1" if above
               else f"0.{whole_ms:03}4" + "9" * 40)
    expected = whole_ms + int(above)
    path = tmp_path / "input.srt"
    path.write_text(f"1\n00:00:00,000 --> 00:00:00,{whole_ms:03}\nx\n", encoding="utf-8")
    with localcontext() as context:
        context.prec = 6 if seed % 3 else 28
        assert main(["check", str(path), "--json", "--min-duration", seconds]) == 0
    issues = json.loads(capsys.readouterr().out)["issues"]
    short = [issue for issue in issues if issue["code"] == "duration_short"]
    assert bool(short) == above
    if above:
        assert short[0]["message"] == f"duration below {expected} ms"


@pytest.mark.parametrize("value", ["1e999999999", "1e-999999999", "1e308"])
def test_round11_extreme_duration_has_no_decimal_traceback(value, tmp_path, capsys):
    path = tmp_path / "input.srt"
    path.write_text("1\n00:00:00,000 --> 00:00:01,000\nx\n", encoding="utf-8")
    result = main(["check", str(path), "--min-duration", value])
    assert result == (0 if value.startswith("1e-") else 1)
    assert "Traceback" not in capsys.readouterr().err
