"""Transformation behavior, immutable inputs, and timing guarantees."""

import builtins
from copy import deepcopy

import pytest

from bisub.model import Cue
from bisub.operations import fix, merge, shift, split, wrap_line, zhconv
from bisub.units import reading_units


@pytest.mark.parametrize("offset,expected", [(1500, (2500, 4500)), (-1500, (0, 1500)), (-3000, (0, 0))])
def test_shift(offset, expected, cues):
    result = shift(cues[:1], offset)
    assert (result[0].start_ms, result[0].end_ms) == expected
    assert cues[0].start_ms == 1000


def test_shift_drop_and_renumber(cues):
    result = shift(cues, -3500)
    assert result == [Cue(1, 500, 2500, ["再见", "Goodbye"])]


@pytest.mark.parametrize("text,limit", [("中" * 50, 18), ("longword" * 20, 6), ("a word and another word here", 5),
                                        ("你好世界hello你好世界", 5)])
def test_wrap_units(text, limit):
    result = wrap_line(text, limit)
    assert all(reading_units(line) <= limit for line in result)
    assert "".join("".join(result).split()) == "".join(text.split())


def test_wrap_default_cjk_limit():
    assert wrap_line("中" * 19) == ["中" * 18, "中"]


def test_wrap_word_boundary():
    assert wrap_line("hello world again", 6) == ["hello world", "again"]


@pytest.mark.parametrize("limit", [0, .5, float("nan"), float("inf")])
def test_wrap_invalid_limit(limit):
    with pytest.raises(ValueError):
        wrap_line("x", limit)


def test_split_proportional():
    original = Cue(12, 1000, 2003, ["中" * 53])
    result = split([original])
    assert len(result) == 3
    assert result[0].start_ms == original.start_ms
    assert result[-1].end_ms == original.end_ms
    assert sum(c.end_ms - c.start_ms for c in result) == 1003
    assert all(a.end_ms == b.start_ms for a, b in zip(result, result[1:]))
    for cue in result:
        ideal = 1003 * reading_units("".join(cue.lines)) / 53
        assert abs(cue.end_ms - cue.start_ms - ideal) <= 1
    assert "".join("".join(c.lines) for c in result) == "中" * 53


def test_split_unchanged(cues):
    assert split(cues) == cues


def test_split_trailing_whitespace_after_weighted_rounding():
    result = split([Cue(1, 0, 50, ["中中中a "])], max_cps=25)
    assert result[-1].end_ms == 50
    assert "".join("".join(c.lines) for c in result) == "中中中a "
    assert all(any(line.strip() for line in cue.lines) for cue in result)


def test_split_preserves_empty_lines():
    assert split([Cue(1, 0, 2000, ["", "Hi", ""])])[0].lines == ["", "Hi", ""]


@pytest.mark.parametrize("duration", [0, 1, 2, 3])
def test_split_tiny_duration(duration):
    result = split([Cue(1, 0, duration, ["中" * 100])])
    assert result[-1].end_ms == duration
    assert all(c.end_ms >= c.start_ms for c in result)


def test_split_weighted_millisecond_rounding_stays_positive():
    result = split([Cue(1, 0, 3, ["中中中中a"])])
    assert all(c.end_ms > c.start_ms for c in result)
    assert sum(c.end_ms - c.start_ms for c in result) == 3


def test_split_tiny_finite_cps_does_not_overflow():
    result = split([Cue(1, 0, 1000, ["hello"])], max_cps=1e-320)
    assert result[-1].end_ms == 1000


@pytest.mark.parametrize("max_cps", [0, -1, float("inf"), float("nan")])
def test_split_invalid_cps(cues, max_cps):
    with pytest.raises(ValueError):
        split(cues, max_cps=max_cps)


def test_merge_perfect_and_order():
    a = [Cue(1, 0, 2000, ["中文", "第二行"])]
    b = [Cue(1, 0, 2000, ["English", "Second line"])]
    assert merge(a, b)[0].lines == ["中文", "第二行", "English", "Second line"]
    assert merge(a, b, swap=True)[0].lines == ["English", "Second line", "中文", "第二行"]


def test_merge_maximum_overlap_and_primary_timing():
    a = [Cue(1, 1000, 4000, ["中文"])]
    b = [Cue(1, 0, 1500, ["small"]), Cue(2, 2000, 4500, ["large"])]
    result = merge(a, b)
    assert result[1] == Cue(2, 1000, 4000, ["中文", "large"])
    assert result[0].lines == ["small"]


@pytest.mark.parametrize("drop,expected", [(False, 3), (True, 1)])
def test_merge_unmatched_both_sides(drop, expected):
    a = [Cue(1, 0, 1000, ["A"]), Cue(2, 2000, 3000, ["B"])]
    b = [Cue(1, 0, 1000, ["C"]), Cue(2, 4000, 5000, ["D"])]
    result = merge(a, b, drop_unmatched=drop)
    assert len(result) == expected
    assert result[0].lines == ["A", "C"]


def test_merge_one_to_one_and_ties():
    a = [Cue(1, 0, 1000, ["A"]), Cue(2, 0, 1000, ["B"])]
    b = [Cue(1, 0, 1000, ["C"]), Cue(2, 0, 1000, ["D"])]
    assert [c.lines for c in merge(a, b)] == [["A", "C"], ["B", "D"]]


def test_merge_touching_is_unmatched():
    assert merge([Cue(1, 0, 1000, ["A"])], [Cue(1, 1000, 2000, ["B"])], drop_unmatched=True) == []


def test_merge_empty():
    assert merge([], []) == []
    assert merge([], [Cue(8, 0, 1000, ["B"])]) == [Cue(1, 0, 1000, ["B"])]


def test_fix_sort_clamp_empty():
    cues = [Cue(9, 2000, 4000, ["B"]), Cue(4, 0, 3000, ["A"]), Cue(3, 1000, 1500, [" ", ""])]
    assert fix(cues) == [Cue(1, 0, 2000, ["A"]), Cue(2, 2000, 4000, ["B"])]


def test_fix_equal_start():
    assert fix([Cue(1, 0, 1000, ["A"]), Cue(2, 0, 2000, ["B"])])[0].end_ms == 0


@pytest.mark.parametrize("operation", [fix, split, lambda cues: shift(cues, 100), lambda cues: merge(cues, cues)])
def test_inputs_immutable(operation, cues):
    before = deepcopy(cues)
    result = operation(cues)
    assert cues == before
    result[0].lines.append("changed")
    assert cues == before


@pytest.mark.parametrize("target,source,expected", [("tw", "汉语简体字幕", "漢語簡體字幕"),
                                                   ("t", "汉语", "漢語"), ("hk", "汉语", "漢語"),
                                                   ("cn", "漢語", "汉语"), ("s", "漢語", "汉语")])
def test_zhconv_actual_opencc(target, source, expected):
    original = Cue(7, 1234, 5678, [source])
    assert zhconv([original], target) == [Cue(7, 1234, 5678, [expected])]
    assert original.lines == [source]


def test_zhconv_missing_opencc(monkeypatch, cues):
    original_import = builtins.__import__
    def missing(name, *args, **kwargs):
        if name == "opencc":
            raise ImportError("not installed")
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", missing)
    with pytest.raises(ValueError, match="pip install"):
        zhconv(cues, "tw")


def test_zhconv_invalid_target(cues):
    with pytest.raises(ValueError):
        zhconv(cues, "invalid")
