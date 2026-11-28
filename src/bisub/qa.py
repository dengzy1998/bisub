"""Delivery QA with stable machine-readable issue codes and severities."""

import math
from dataclasses import asdict, dataclass
from typing import Any, Dict, List

from .model import Cue
from .units import (DEFAULT_CHECK_CPS, DEFAULT_MAX_DURATION_MS, DEFAULT_MAX_LINE_UNITS,
                    DEFAULT_MIN_DURATION_MS, cps, line_limit, reading_units)


@dataclass
class Issue:
    """One cue-specific QA finding."""

    cue_index: int
    code: str
    severity: str
    message: str


def check(cues: List[Cue], max_cps: float = DEFAULT_CHECK_CPS,
          max_line: float = DEFAULT_MAX_LINE_UNITS,
          min_duration_ms: int = DEFAULT_MIN_DURATION_MS,
          max_duration_ms: int = DEFAULT_MAX_DURATION_MS) -> List[Issue]:
    """Warn on readability/duration; flag empty cues and overlaps as errors."""
    if not math.isfinite(max_cps) or max_cps <= 0 or not math.isfinite(max_line) or max_line < 1:
        raise ValueError("max CPS must be positive and max line length at least 1 (both finite)")
    if (not math.isfinite(min_duration_ms) or not math.isfinite(max_duration_ms)
            or min_duration_ms < 0 or max_duration_ms < min_duration_ms):
        raise ValueError("duration limits must satisfy 0 <= minimum <= maximum")
    issues = []
    active_end = None
    for cue in sorted(cues, key=lambda c: c.start_ms):
        duration = cue.end_ms - cue.start_ms
        rules = [
            (not any(line.strip() for line in cue.lines), "empty", "error", "empty cue"),
            (active_end is not None and cue.start_ms < active_end, "overlap", "error", "overlaps a previous cue"),
            (cue.start_ms < 0 or duration <= 0, "invalid_timing", "error", "invalid cue timing"),
            (cps(cue.lines, duration) > max_cps, "cps", "warning", f"reading speed exceeds {max_cps:g} units/s"),
            (any(reading_units(line) > line_limit(line, max_line) for line in cue.lines),
             "line_length", "warning", "line exceeds reading-unit limit"),
            (duration < min_duration_ms, "duration_short", "warning", f"duration below {min_duration_ms} ms"),
            (duration > max_duration_ms, "duration_long", "warning", f"duration above {max_duration_ms} ms"),
        ]
        issues.extend(Issue(cue.index, code, severity, message) for fires, code, severity, message in rules if fires)
        active_end = cue.end_ms if active_end is None else max(active_end, cue.end_ms)
    return issues


def report(issues: List[Issue]) -> Dict[str, Any]:
    """Build a JSON-safe report, never including Infinity/NaN."""
    return {"errors": sum(i.severity == "error" for i in issues),
            "warnings": sum(i.severity == "warning" for i in issues),
            "issues": [asdict(issue) for issue in issues]}
