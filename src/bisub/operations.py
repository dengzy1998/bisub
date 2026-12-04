"""Pure subtitle transformations; inputs are never mutated."""

import math
from dataclasses import replace
from typing import List

from .model import Cue
from .units import DEFAULT_MAX_LINE_UNITS, DEFAULT_SPLIT_CPS, cps, line_limit, reading_units


def renumber(cues: List[Cue]) -> List[Cue]:
    """Copy cues with consecutive indices and independent text lists."""
    return [replace(cue, index=i, lines=list(cue.lines)) for i, cue in enumerate(cues, 1)]


def shift(cues: List[Cue], offset_ms: int) -> List[Cue]:
    """Shift timings, clamp to zero, and drop cues ending before zero."""
    return renumber([replace(c, start_ms=max(0, c.start_ms + offset_ms), end_ms=max(0, c.end_ms + offset_ms))
                     for c in cues if c.end_ms + offset_ms >= 0])


def wrap_line(text: str, max_line: float = DEFAULT_MAX_LINE_UNITS) -> List[str]:
    """Wrap at word boundaries when possible, breaking oversized words."""
    if not math.isfinite(max_line) or max_line < 1:
        raise ValueError("max line length must be finite and at least 1 unit")
    # Unicode line and paragraph separators are explicit breaks, not spaces to
    # discard when an automatic wrap happens nearby. Return them as physical
    # line boundaries just like the caller's existing line list represents LF.
    if "\u2028" in text or "\u2029" in text:
        return [wrapped for segment in text.replace("\u2029", "\u2028").split("\u2028")
                for wrapped in wrap_line(segment, max_line)]
    limit = line_limit(text, max_line)
    if reading_units(text) <= limit:
        return [text]
    output, start = [], 0
    while start < len(text):
        units, end, boundary = 0.0, start, start
        for index in range(start, len(text)):
            char = text[index]
            weight = reading_units(char)
            if units + weight > limit:
                break
            units += weight
            end = index + 1
            if char.isspace() and units > 0:
                boundary = index
        if end == len(text):
            output.append(text[start:])
            break
        cut = boundary if boundary > start else end
        output.append(text[start:cut].rstrip())
        start = cut
        while start < len(text) and text[start].isspace():
            start += 1
    if limit != DEFAULT_MAX_LINE_UNITS:
        return output
    # A mixed input may use 21 units, but a fragment can become CJK-heavy
    # and acquire the smaller default. Rewrap only those fragments. Each
    # such pass uses 18 units, so it cannot produce another oversized line.
    return [wrapped for line in output
            for wrapped in (wrap_line(line, max_line)
                            if reading_units(line) > line_limit(line, max_line) else [line])]


def _text_parts(lines: List[str], count: int) -> List[str]:
    text = "\n".join(lines)
    target = reading_units(text) / count
    parts, start, units = [], 0, 0.0
    for index, char in enumerate(text):
        units += reading_units(char)
        if units >= target and len(parts) < count - 1:
            parts.append(text[start:index + 1])
            start, units = index + 1, 0.0
    if start < len(text):
        parts.append(text[start:])
    # Move whitespace-only tails back to the previous segment.
    if len(parts) > 1 and not parts[-1].strip():
        tail = parts.pop()
        parts[-1] += tail
    return parts


def split(cues: List[Cue], max_cps: float = DEFAULT_SPLIT_CPS,
          max_line: float = DEFAULT_MAX_LINE_UNITS) -> List[Cue]:
    """Wrap lines and segment fast cues with proportional integer durations.

    Segmentation preserves the full original span. It cannot lower aggregate
    CPS without extending duration or removing text; max_cps is a trigger.
    """
    if not math.isfinite(max_cps) or max_cps <= 0:
        raise ValueError("max CPS must be finite and positive")
    if not math.isfinite(max_line) or max_line < 1:
        raise ValueError("max line length must be finite and at least 1 unit")
    output = []
    for cue in cues:
        duration = cue.end_ms - cue.start_ms
        speed = cps(cue.lines, duration)
        visible = sum(not c.isspace() for c in "".join(cue.lines))
        count = math.ceil(min(speed / max_cps, duration, visible)) if duration > 0 else 1
        count = max(1, count)
        parts = _text_parts(cue.lines, count) if count > 1 else ["\n".join(cue.lines)]
        total, used, start = reading_units("".join(parts)), 0.0, cue.start_ms
        for i, part in enumerate(parts):
            used += reading_units(part)
            end = cue.end_ms if i == len(parts) - 1 else cue.start_ms + round(duration * used / total)
            if duration > 0:
                end = max(start + 1, min(end, cue.end_ms - (len(parts) - i - 1)))
            lines = [wrapped for line in part.split("\n") for wrapped in wrap_line(line, max_line)]
            output.append(Cue(0, start, end, lines))
            start = end
    return renumber(output)


def merge(primary: List[Cue], secondary: List[Cue], swap: bool = False,
          drop_unmatched: bool = False) -> List[Cue]:
    """Greedily pair each chronological primary cue to its best unused overlap.

    Ties favor earlier secondary cues. Paired output retains primary timing;
    unpaired cues from either input are retained unless drop_unmatched is set.
    """
    import heapq

    ordered = sorted(enumerate(secondary), key=lambda item: (item[1].start_ms, item[0]))
    active, expiry, used = {}, [], set()
    output, position, work = [], 0, 0
    for cue in sorted(primary, key=lambda c: c.start_ms):
        while expiry and expiry[0][0] <= cue.start_ms:
            _, index = heapq.heappop(expiry)
            active.pop(index, None)
        while position < len(ordered) and ordered[position][1].start_ms < cue.end_ms:
            index, other = ordered[position]
            position += 1
            if other.end_ms > cue.start_ms:
                active[index] = other
                heapq.heappush(expiry, (other.end_ms, index))
        best, selected = 0, None
        for index, other in active.items():
            work += 1
            if work > 2_000_000:
                raise ValueError("merge overlap work limit exceeded; split the input files")
            overlap = max(0, min(cue.end_ms, other.end_ms) - max(cue.start_ms, other.start_ms))
            if overlap > best:
                best, selected = overlap, index
        if selected is not None:
            other = active.pop(selected)
            used.add(selected)
            lines = other.lines + cue.lines if swap else cue.lines + other.lines
            output.append(replace(cue, lines=lines))
        elif not drop_unmatched:
            output.append(cue)
    if not drop_unmatched:
        output.extend(other for index, other in ordered if index not in used)
    return renumber(sorted(output, key=lambda c: c.start_ms))


def fix(cues: List[Cue]) -> List[Cue]:
    """Drop empty cues, sort chronologically and clamp adjacent overlaps."""
    ordered = renumber(sorted((c for c in cues if any(line.strip() for line in c.lines)),
                              key=lambda c: c.start_ms))
    for previous, following in zip(ordered, ordered[1:]):
        previous.end_ms = min(previous.end_ms, following.start_ms)
    return ordered


def zhconv(cues: List[Cue], target: str) -> List[Cue]:
    """Convert cue text with optional OpenCC, leaving indices/timings intact."""
    configurations = {"tw": "s2tw", "hk": "s2hk", "cn": "t2s", "t": "s2t", "s": "t2s"}
    if target not in configurations:
        raise ValueError("conversion target must be tw, hk, cn, t, or s")
    try:
        from opencc import OpenCC
    except ImportError as exc:
        raise ValueError("Chinese conversion needs OpenCC; install with: pip install 'bisub[zhconv]'") from exc
    converter = OpenCC(configurations[target])
    return [replace(cue, lines=[converter.convert(line) for line in cue.lines]) for cue in cues]
