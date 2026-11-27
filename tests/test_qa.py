"""Every delivery rule, severity, nesting, thresholds and JSON-safe reports."""

import json

import pytest

from bisub.model import Cue
from bisub.qa import check, report


@pytest.mark.parametrize("cue,code,severity", [
    (Cue(1, 0, 1000, ["中" * 26]), "cps", "warning"),
    (Cue(1, 0, 5000, ["a" * 43]), "line_length", "warning"),
    (Cue(1, 0, 5000, ["中" * 19]), "line_length", "warning"),
    (Cue(1, 0, 499, ["a"]), "duration_short", "warning"),
    (Cue(1, 0, 7001, ["a"]), "duration_long", "warning"),
    (Cue(1, 0, 1000, [" "]), "empty", "error"),
    (Cue(1, 0, 0, ["a"]), "invalid_timing", "error"),
    (Cue(1, -1, 1000, ["a"]), "invalid_timing", "error"),
])
def test_each_qa_rule(cue, code, severity):
    assert any(issue.code == code and issue.severity == severity for issue in check([cue]))


def test_overlap():
    cues = [Cue(1, 0, 2000, ["a"]), Cue(2, 1000, 3000, ["b"])]
    assert [(issue.cue_index, issue.code) for issue in check(cues)] == [(2, "overlap")]


def test_nested_overlap():
    cues = [Cue(1, 0, 6000, ["a"]), Cue(2, 1000, 2000, ["b"]), Cue(3, 3000, 4000, ["c"])]
    assert sum(issue.code == "overlap" for issue in check(cues)) == 2


def test_clean_and_threshold_boundaries():
    assert check([Cue(1, 0, 500, ["a"]), Cue(2, 500, 7500, ["中" * 18])]) == []
    assert check([]) == []


def test_cps_exact_threshold():
    assert not any(i.code == "cps" for i in check([Cue(1, 0, 1000, ["中" * 25])]))


def test_report_json():
    value = report(check([Cue(8, 0, 100, [])]))
    assert value["errors"] == 1
    assert value["warnings"] == 1
    assert value["issues"][0]["cue_index"] == 8
    assert json.loads(json.dumps(value, allow_nan=False)) == value


@pytest.mark.parametrize("kwargs", [{"max_cps": 0}, {"max_line": .5}, {"max_cps": float("nan")},
                                    {"max_line": float("inf")}, {"min_duration_ms": -1},
                                    {"min_duration_ms": 9000}])
def test_qa_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        check([], **kwargs)


@pytest.mark.parametrize("name", ["min_duration_ms", "max_duration_ms"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_duration_thresholds_rejected(name, value):
    with pytest.raises(ValueError):
        check([], **{name: value})
