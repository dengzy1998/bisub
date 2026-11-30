"""Tolerant subtitle readers and deterministic plain-text format writers."""

import re
from typing import Iterable

from .model import Cue, ParseResult
from .safeio import MAX_INPUT_BYTES

STAMP = r"(?:[0-9]{1,6}:)?[0-9]{2}:[0-9]{2}[,.][0-9]{3}"
TIMING = re.compile(r"^\s*(" + STAMP + r")\s*-->\s*(" + STAMP + r")(?:\s+.*)?$")
MAX_TIMESTAMP_MS = 1_000_000 * 3_600_000 - 1
ASS_FORMAT = "Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"


def timestamp_ms(value: str) -> int:
    """Parse a subtitle timestamp, rejecting out-of-range minutes/seconds."""
    if re.fullmatch(r"(?:[0-9]{1,6}:)?[0-9]{2}:[0-9]{2}[,.][0-9]{2,3}", value) is None:
        raise ValueError("invalid timestamp: " + value[:80])
    parts = value.replace(",", ".").split(":")
    if len(parts) == 2:
        parts.insert(0, "0")
    hours, minutes = int(parts[0]), int(parts[1])
    seconds, fraction = parts[2].split(".")
    if minutes >= 60 or int(seconds) >= 60:
        raise ValueError("invalid timestamp: " + value)
    return ((hours * 60 + minutes) * 60 + int(seconds)) * 1000 + int(fraction.ljust(3, "0"))


def format_timestamp(ms: int, ass: bool = False, vtt: bool = False) -> str:
    """Format a nonnegative time (ASS truncates to centiseconds)."""
    if ms > MAX_TIMESTAMP_MS:
        raise ValueError("timestamp exceeds supported six-digit hour range")
    hours, rest = divmod(max(0, ms), 3600000)
    minutes, rest = divmod(rest, 60000)
    seconds, millis = divmod(rest, 1000)
    if ass:
        return f"{hours}:{minutes:02}:{seconds:02}.{millis // 10:02}"
    return f"{hours:02}:{minutes:02}:{seconds:02}{'.' if vtt else ','}{millis:03}"


def _check_text_size(text: str) -> None:
    if len(text) > MAX_INPUT_BYTES or len(text.encode("utf-8")) > MAX_INPUT_BYTES:
        raise ValueError("subtitle input exceeds size limit")


def _blocks(text: str) -> list:
    _check_text_size(text)
    normalized = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    # Consume the whole run, including spaces/tabs on every blank line.
    # Leaving alternate blank lines behind can hide the next cue's timing.
    return [block for block in re.split(r"\n(?:[ \t]*\n)+", normalized.lstrip().rstrip("\n"))
            if block.strip()]


def _parse_timed(text: str, vtt: bool) -> ParseResult:
    result = ParseResult()
    for block_number, block in enumerate(_blocks(text)):
        # Container newlines are already normalized; other Unicode/control
        # separators belong to cue text and must not create extra text lines.
        lines = block.split("\n")
        if not lines:
            continue
        if vtt and block_number == 0 and re.fullmatch(r"WEBVTT(?:[ \t].*)?", lines[0]):
            continue
        if vtt and (re.match(r"^NOTE(?:[ \t]|$)", lines[0]) or lines[0] in ("STYLE", "REGION")):
            continue
        pos = 0 if "-->" in lines[0] else 1
        match = TIMING.match(lines[pos]) if pos < len(lines) else None
        if match is None:
            result.skipped_count += 1
            continue
        try:
            start, end = (timestamp_ms(value) for value in match.groups())
            if end < start:
                raise ValueError("end before start")
        except ValueError:
            result.skipped_count += 1
            continue
        index = int(lines[0]) if pos and re.fullmatch(r"[0-9]{1,9}", lines[0]) else len(result.cues) + 1
        result.cues.append(Cue(index, start, end, lines[pos + 1:]))
    return result


def parse_srt(text: str) -> ParseResult:
    """Read SRT, accepting optional indices, BOM, CRLF and dot decimals."""
    return _parse_timed(text, False)


def parse_vtt(text: str) -> ParseResult:
    """Read WebVTT cues, ignoring identifiers, NOTE blocks and settings."""
    return _parse_timed(text, True)


def _strip_ass_tags(text: str) -> str:
    """Strip brace overrides in one pass, retaining unmatched literal braces."""
    parts, position = [], 0
    while True:
        start = text.find("{", position)
        end = text.find("}", start + 1) if start >= 0 else -1
        if end < 0:
            parts.append(text[position:])
            return "".join(parts)
        parts.append(text[position:start])
        position = end + 1


def parse_ass(text: str) -> ParseResult:
    """Read basic ASS Events; discard styles and override tags."""
    _check_text_size(text)
    result = ParseResult()
    events = False
    fields = [part.strip().lower() for part in ASS_FORMAT.split(",")]
    valid_fields = True
    normalized = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    for raw_line in normalized.split("\n"):
        # Trim only structural whitespace.  Dialogue payloads after the final
        # comma can legitimately begin or end with spaces or Unicode
        # separators, and ASS uses \N for intentional line breaks.
        line = raw_line.lstrip()
        if line.startswith("["):
            events = line.strip().lower() == "[events]"
        elif events and line.lower().startswith("format:"):
            fields = [part.strip().lower() for part in line.split(":", 1)[1].split(",")]
            # Duplicate names would silently overwrite earlier values in the
            # Dialogue dictionary, losing text or changing cue timestamps.
            valid_fields = (all(fields) and len(fields) == len(set(fields))
                            and {"start", "end", "text"}.issubset(fields))
        elif events and line.lower().startswith("dialogue:"):
            try:
                if not valid_fields:
                    raise ValueError("invalid Events Format")
                values = line.split(":", 1)[1].split(",", len(fields) - 1)
                entry = dict(zip(fields, values))
                start, end = timestamp_ms(entry["start"].strip()), timestamp_ms(entry["end"].strip())
                if len(values) != len(fields) or end < start:
                    raise ValueError("invalid Dialogue")
                content = _strip_ass_tags(entry["text"])
                content = content.replace(r"\N", "\n").replace(r"\n", "\n").replace(r"\h", " ")
                result.cues.append(Cue(len(result.cues) + 1, start, end, content.split("\n")))
            except (ValueError, KeyError, IndexError):
                result.skipped_count += 1
    return result


def write_srt(cues: Iterable[Cue]) -> str:
    """Serialize SRT with sequential numbering and comma milliseconds."""
    blocks = [f"{i}\n{format_timestamp(c.start_ms)} --> {format_timestamp(c.end_ms)}\n" + "\n".join(c.lines)
              for i, c in enumerate(cues, 1)]
    return "\n\n".join(blocks) + ("\n\n" if blocks else "")


def write_vtt(cues: Iterable[Cue]) -> str:
    """Serialize WebVTT with a header and dot milliseconds."""
    blocks = [f"{format_timestamp(c.start_ms, vtt=True)} --> {format_timestamp(c.end_ms, vtt=True)}\n" + "\n".join(c.lines)
              for c in cues]
    return "WEBVTT\n\n" + "\n\n".join(blocks) + ("\n\n" if blocks else "")


def write_ass(cues: Iterable[Cue]) -> str:
    """Serialize a minimal valid ASS file with one Default style."""
    header = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\n\n"
              "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
              "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, "
              "Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
              "Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,"
              "0,0,0,0,100,100,0,0,1,2,0,2,20,20,20,1\n\n[Events]\nFormat: " + ASS_FORMAT + "\n")
    rows = [f"Dialogue: 0,{format_timestamp(c.start_ms, ass=True)},{format_timestamp(c.end_ms, ass=True)},"
            + "Default,,0,0,0,," + r"\N".join(c.lines) for c in cues]
    return header + "\n".join(rows) + ("\n" if rows else "")


READERS = {"srt": parse_srt, "vtt": parse_vtt, "ass": parse_ass}
WRITERS = {"srt": write_srt, "vtt": write_vtt, "ass": write_ass}
