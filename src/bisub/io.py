"""Centralized UTF-8 output and BOM/Chinese-encoding-aware subtitle input."""

import re
import sys
from pathlib import Path
from typing import Optional

from .formats import READERS, WRITERS
from .model import Cue, ParseResult
from .safeio import atomic_write, read_bytes, read_stream

# Both legacy encodings can decode some of the same bytes. Common subtitle
# characters break ties; a tie prefers GB18030. No detector is infallible.
COMMON = set("的一是在不了有和人这中大为上个国我以要他时来用们生到作地于出就分对成会可主发年动同工也能下过子说产种面而方后多定行学法所民得经之进着等部度家里如水化高自二理起小物现加量都两体制机当使点从业本去把性好应开它合还因由其些然前外天日那社事平相全表间样与关各重新内数正心明看原利比或但质气第向道命此变条只没结解问意建月公无系军很情者最立代想已通并提直题程展果料象员位入常文总次品式活设及管特件长求老头基资边流路级少图山统接知较将组见计手角期根论运指区强放决西被干做必战先回则任取据处队南给色光门即保治北造百规热领海口东导器压志世金增争济阶油思术极交受联什认六共权收证改清美再采转更单风切打白教速花带安场身车例真务具万每目至达走积示议声报完类离华名确才科张信马节话米整空元况今集温传土许步群广石记需段研界拉林律叫且究观越织装影算低持音众书布复容儿须际商非验连断深难近矿千周委素技备半办青省列习响约支般史感劳便团往酸历市克何除消构府太准精值号率族维划选标写存候毛亲快效斯院查江型眼王按格养易置派层片始却专状育厂京识适属圆包火住调满县局照参红细引听该铁价严龙飞简繁體國學愛說話這個轉換字幕測試繁體中文香港臺灣台灣測試你好世界谢谢謝謝欢迎歡迎观看觀看")


def decode_bytes(data: bytes) -> str:
    """Decode UTF-8 first, then choose GB18030/Big5 by common-text evidence."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    candidates = []
    for encoding in ("gb18030", "big5"):
        try:
            value = data.decode(encoding)
            score = sum(char in COMMON for char in value)
            score -= 5 * len(re.findall(r"[\ue000-\uf8ff]", value))
            candidates.append((score, value))
        except UnicodeDecodeError:
            continue
    if not candidates:
        raise ValueError("cannot decode input as UTF-8, GB18030, or Big5")
    return max(candidates, key=lambda item: item[0])[1]


def read_text(path: str) -> str:
    """Read a path or stdin, including test/embedded text-only streams."""
    if path != "-":
        return decode_bytes(read_bytes(path))
    buffer = getattr(sys.stdin, "buffer", None)
    return decode_bytes(read_stream(buffer)) if buffer is not None else read_stream(sys.stdin)


def write_text(path: str, text: str) -> None:
    """Write UTF-8 without BOM, always using LF, to a path or stdout."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if path != "-":
        atomic_write(path, text)
    else:
        buffer = getattr(sys.stdout, "buffer", None)
        if buffer is not None:
            buffer.write(text.encode("utf-8"))
            buffer.flush()
        else:
            sys.stdout.write(text)


def infer_format(path: str, explicit: Optional[str] = None, default: Optional[str] = None) -> str:
    """Infer format by extension, requiring a format/default for streams."""
    fmt = explicit or (default if path == "-" else Path(path).suffix.lstrip(".").lower())
    if fmt not in READERS:
        raise ValueError(f"unknown subtitle format for {path!r}; use .srt, .vtt, or .ass or an explicit format")
    return fmt


def read_subtitles(path: str, fmt: Optional[str] = None) -> ParseResult:
    """Read cues, rejecting nonempty files with no recognizable subtitles."""
    selected = infer_format(path, fmt, "srt")
    text = read_text(path)
    result = READERS[selected](text)
    if not result.cues:
        # Match the readers' structural markers, not arbitrary mentions of an
        # Events section inside comments or metadata. Normalize as readers do.
        normalized = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
        first_line = normalized.lstrip().split("\n", 1)[0]
        empty_container = ((selected == "vtt" and re.fullmatch(r"WEBVTT(?:[ \t].*)?", first_line))
                           or (selected == "ass" and any(line.strip().lower() == "[events]"
                                                         for line in normalized.split("\n"))))
        if normalized.strip() and (result.skipped_count or not empty_container):
            raise ValueError(f"no valid {selected.upper()} cues found in {path!r}")
    if result.skipped_count:
        print(f"bisub: skipped {result.skipped_count} malformed block(s) in {path!r}", file=sys.stderr)
    return result


def write_subtitles(path: str, cues: list[Cue], fmt: Optional[str] = None) -> None:
    """Serialize cues to the inferred or specified format."""
    write_text(path, WRITERS[infer_format(path, fmt, "srt")](cues))
