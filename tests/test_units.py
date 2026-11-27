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


@pytest.mark.parametrize("codepoint", [
    0xF900, 0xFAFF, 0x20000, 0x2A6DF, 0x2A700, 0x2B73F, 0x2B740,
    0x2B81F, 0x2B820, 0x2CEAF, 0x2CEB0, 0x2EBEF, 0x2EBF0, 0x2EE5F,
    0x2F800, 0x2FA1F, 0x30000, 0x3134F, 0x31350, 0x323AF,
])
def test_cjk_extensions_and_compatibility_ideographs_are_full_units(codepoint):
    assert character_units(chr(codepoint)) == 1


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
