"""Reading units: CJK/kana/hangul/full-width punctuation = 1, others = .5.

All whitespace counts zero. Line lengths and CPS share this model, rather
than using bytes, codepoint counts, or terminal display widths.
"""

DEFAULT_SPLIT_CPS = 20.0
DEFAULT_CHECK_CPS = 25.0
DEFAULT_MAX_LINE_UNITS = 21.0
DEFAULT_CJK_MAX_LINE_UNITS = 18.0
DEFAULT_MIN_DURATION_MS = 500
DEFAULT_MAX_DURATION_MS = 7000


def character_units(char: str) -> float:
    """Return the reading weight of one Unicode character."""
    if char.isspace():
        return 0.0
    code = ord(char)
    ranges = ((0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0x3000, 0x303F),
              (0x3040, 0x30FF), (0x31F0, 0x31FF), (0x1100, 0x11FF),
              (0x3130, 0x318F), (0xA960, 0xA97F), (0xAC00, 0xD7AF),
              (0xD7B0, 0xD7FF), (0xFE10, 0xFE1F), (0xFE30, 0xFE4F),
              (0xF900, 0xFAFF), (0xFF01, 0xFF60), (0xFFE0, 0xFFE6),
              (0x20000, 0x2A6DF), (0x2A700, 0x2B73F), (0x2B740, 0x2B81F),
              (0x2B820, 0x2CEAF), (0x2CEB0, 0x2EBEF), (0x2EBF0, 0x2EE5F),
              (0x2F800, 0x2FA1F), (0x30000, 0x3134F), (0x31350, 0x323AF),
              (0x323B0, 0x3347F))
    return 1.0 if any(lo <= code <= hi for lo, hi in ranges) else 0.5


def reading_units(text: str) -> float:
    """Count weighted non-whitespace reading units."""
    return sum(character_units(char) for char in text)


def line_limit(text: str, max_line: float = DEFAULT_MAX_LINE_UNITS) -> float:
    """Use 18 units for CJK-heavy lines at the default 21-unit setting.

    CJK-heavy means a majority of non-space characters have weight one.
    Explicit nondefault limits apply equally to all languages.
    """
    visible = [char for char in text if not char.isspace()]
    heavy = sum(character_units(char) == 1 for char in visible)
    if max_line == DEFAULT_MAX_LINE_UNITS and heavy > len(visible) / 2:
        return DEFAULT_CJK_MAX_LINE_UNITS
    return max_line


def cps(lines: list[str], duration_ms: int) -> float:
    """Return units per second; nonempty nonpositive spans have infinite CPS."""
    units = reading_units("\n".join(lines))
    return units * 1000 / duration_ms if duration_ms > 0 else (float("inf") if units else 0.0)
