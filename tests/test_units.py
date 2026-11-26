"""Reading-unit rules and shared thresholds."""

import pytest

from bisub.units import (DEFAULT_CHECK_CPS, DEFAULT_SPLIT_CPS, character_units,
                         cps, line_limit, reading_units)


@pytest.mark.parametrize("text,expected", [
    ("", 0), ("   \t\n", 0), ("中文", 2), ("hello", 2.5),
    ("Hello 世界", 4.5), ("!?.,", 2), ("，。！？", 4),
    ("あいう", 3), ("カナ", 2), ("한글", 2), ("ᄀ", 1),
    ("㐀䶿", 2), ("一鿿", 2), ("ＡＢ", 2), ("「」", 2),
    ("1234", 2), ("A\u3000中", 1.5), ("é", .5),
])
def test_reading_units(text, expected):
    assert reading_units(text) == expected


@pytest.mark.parametrize("char,expected", [("a", .5), ("中", 1), (" ", 0), ("\t", 0)])
def test_character_units(char, expected):
    assert character_units(char) == expected


def test_thresholds():
    assert DEFAULT_SPLIT_CPS == 20
    assert DEFAULT_CHECK_CPS == 25
    assert line_limit("中文") == 18
    assert line_limit("English") == 21
    assert line_limit("中文", 30) == 30


@pytest.mark.parametrize("lines,duration,expected", [(["中a"], 1000, 1.5), (["a", "b"], 500, 2),
                                                    ([], 0, 0), (["a"], 0, float("inf"))])
def test_cps(lines, duration, expected):
    assert cps(lines, duration) == expected
