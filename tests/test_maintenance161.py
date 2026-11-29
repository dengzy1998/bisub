"""Focused multilingual and release compatibility regressions (backlog 161)."""

import codecs
import copy
import os
from pathlib import Path
import subprocess
import sys

import pytest

from bisub import Cue
from bisub.cli import main
from bisub.formats import READERS, WRITERS, parse_ass, parse_vtt
from bisub.io import decode_bytes, read_subtitles, write_subtitles
from bisub.operations import fix, merge
from bisub.qa import check

FIXTURES = Path(__file__).parent / "fixtures" / "maintenance161"
CHINESE = [Cue(1, 1000, 3000, ["你好世界", "字幕測試繁體中文"])]
TEXTS = ["العربية ـ مرحباً", "עברית שלום\u200f", "हिन्दी नमस्ते", "ไทย สวัสดี",
         "日本語 カタカナ", "한국어 안녕하세요", "e\u0301 cafe\u0301 😀\u200d🌈", "𠀀𰀀 中文"]


@pytest.mark.parametrize("encoding", ["utf8", "utf8-bom", "gb18030", "big5"])
@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"])
def test_encoding_fixtures_normalize_to_identical_utf8(encoding, newline, tmp_path):
    path = tmp_path / "source.srt"
    path.write_bytes((FIXTURES / f"chinese-{encoding}.srt").read_bytes().replace(b"\n", newline))
    parsed = read_subtitles(str(path))
    assert parsed.cues == CHINESE
    assert parsed.skipped_count == 0
    out = tmp_path / "out.srt"
    write_subtitles(str(out), parsed.cues)
    assert out.read_bytes() == (FIXTURES / "chinese-utf8.srt").read_bytes()
    assert not out.read_bytes().startswith(codecs.BOM_UTF8)


@pytest.mark.parametrize("text", TEXTS)
@pytest.mark.parametrize("fmt", ["srt", "vtt", "ass"])
def test_non_latin_text_round_trip_is_exact_and_deterministic(text, fmt):
    cues = [Cue(1, 10, 1230, ["  " + text + "  ", text])]
    original = copy.deepcopy(cues)
    output = WRITERS[fmt](cues)
    parsed = READERS[fmt](output)
    assert parsed.cues == original
    assert parsed.skipped_count == 0
    assert WRITERS[fmt](parsed.cues) == output
    assert cues == original


@pytest.mark.parametrize("fmt", ["srt", "vtt"])
@pytest.mark.parametrize("empty_lines", [[], [" "], ["\t"]])
def test_empty_segments_stay_visible_to_qa_until_fix(fmt, empty_lines):
    cues = [Cue(1, 0, 0, empty_lines), Cue(2, 1000, 3000, ["العربية"])]
    parsed = READERS[fmt](WRITERS[fmt](cues))
    assert len(parsed.cues) == 2
    assert any(issue.code == "empty" for issue in check(parsed.cues))
    assert fix(parsed.cues) == [Cue(1, 1000, 3000, ["العربية"])]


@pytest.mark.parametrize("fmt", ["srt", "vtt"])
@pytest.mark.parametrize("stamp,expected", [
    ("0:00:00.000", 0), ("00:00.001", 1), ("000001:02:03.456", 3723456),
    ("999999:59:59.999", 3599999999999), ("00:60.000", None),
    ("1000000:00:00.000", None), ("٠٠:٠١.٠٠٠", None), ("00:01.0000", None),
])
def test_unusual_timestamps_have_explicit_parse_outcomes(fmt, stamp, expected):
    # Equal endpoints deliberately exercise zero-duration cues at both bounds.
    prefix = "WEBVTT\n\n" if fmt == "vtt" else "1\n"
    result = READERS[fmt](prefix + f"{stamp} --> {stamp}\n日本語\n\n")
    assert result.skipped_count == int(expected is None)
    assert result.cues == ([] if expected is None else [Cue(1, expected, expected, ["日本語"])])


def test_mixed_malformed_vtt_fixture_preserves_empty_and_overlapping_cues():
    parsed = parse_vtt((FIXTURES / "malformed-and-empty.vtt").read_text(encoding="utf-8"))
    assert parsed.skipped_count == 1
    assert parsed.cues == [Cue(1, 0, 0, []), Cue(2, 1000, 3000, ["日本語", "한국어"]),
                            Cue(3, 2000, 4000, ["العربية"])]
    codes = [issue.code for issue in check(parsed.cues)]
    assert "empty" in codes and "overlap" in codes
    assert fix(parsed.cues) == [Cue(1, 1000, 2000, ["日本語", "한국어"]),
                                Cue(2, 2000, 4000, ["العربية"])]


@pytest.mark.parametrize("fields,values", [
    ("Start, End, Text, Text", "0:00:01.00,0:00:02.00,你好,lost"),
    ("Start, Start, End, Text", "0:00:00.00,0:00:01.00,0:00:02.00,你好"),
    ("Start, End, End, Text", "0:00:01.00,0:00:02.00,0:00:03.00,你好"),
    ("Start, End, Text, TEXT", "0:00:01.00,0:00:02.00,你好,lost"),
    ("Start, End, , Text", "0:00:01.00,0:00:02.00,unused,你好"),
    ("Start, End, Style", "0:00:01.00,0:00:02.00,Default"),
])
def test_malformed_ass_schema_skips_dialogue_then_recovers(fields, values):
    source = (f"[Events]\nFormat: {fields}\nDialogue: {values}\n"
              "Format: Start, End, Text\nDialogue: 0:00:03.00,0:00:04.00,العربية,日本語\n")
    result = parse_ass(source)
    assert result.skipped_count == 1
    assert result.cues == [Cue(1, 3000, 4000, ["العربية,日本語"])]


def test_ass_duplicate_field_fixture_does_not_silently_lose_text():
    result = parse_ass((FIXTURES / "duplicate-fields.ass").read_text(encoding="utf-8"))
    assert result.skipped_count == 1
    assert result.cues == [Cue(1, 2000, 3000, ["日本語, العربية"])]


@pytest.mark.parametrize("text", ["; [Events]", "garbage [Events] garbage", "Title: [Events]",
                                 "[Events] suffix", "[Events extra]"])
def test_ass_section_mentions_are_not_empty_containers(text, tmp_path):
    path = tmp_path / "bad.ass"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="no valid ASS cues"):
        read_subtitles(str(path))


@pytest.mark.parametrize("text,fmt", [(" \nWEBVTT\n\n", "vtt"),
                                       ("\ufeff\ufeff", "srt"),
                                       ("  [EvEnTs]  \r\n", "ass")])
def test_empty_container_detection_agrees_with_parser(text, fmt, tmp_path):
    path = tmp_path / ("empty." + fmt)
    path.write_text(text, encoding="utf-8")
    assert read_subtitles(str(path)).cues == []


@pytest.mark.parametrize("data", [b"\xff", b"\x81", codecs.BOM_UTF16_LE + b"x\x00",
                                 codecs.BOM_UTF32_BE + b"\x00\x00\x00x"])
def test_unsupported_or_truncated_encoding_is_rejected(data):
    with pytest.raises(ValueError, match="cannot decode input"):
        decode_bytes(data)


def test_undecodable_input_preserves_existing_destination(tmp_path, capsys):
    source, output = tmp_path / "source.srt", tmp_path / "out.srt"
    source.write_bytes(b"\xff")
    output.write_bytes(b"existing destination\n")
    assert main(["convert", str(source), str(output)]) == 1
    assert output.read_bytes() == b"existing destination\n"
    assert "cannot decode input" in capsys.readouterr().err


def test_equal_overlap_multilingual_merge_ties_and_fix_are_stable():
    primary = [Cue(8, 1000, 4000, ["日本語"]), Cue(9, 1000, 4000, ["한국어"])]
    secondary = [Cue(7, 2000, 3000, ["العربية"]), Cue(6, 2000, 3000, ["עברית"])]
    before = copy.deepcopy((primary, secondary))
    assert merge(primary, secondary) == [Cue(1, 1000, 4000, ["日本語", "العربية"]),
                                         Cue(2, 1000, 4000, ["한국어", "עברית"])]
    repaired = fix(merge(primary, secondary))
    assert repaired[0].end_ms == 1000
    assert fix(repaired) == repaired
    assert (primary, secondary) == before


@pytest.mark.parametrize("fmt", ["srt", "vtt", "ass"])
def test_cli_output_bytes_do_not_depend_on_hash_seed(fmt, tmp_path):
    source = FIXTURES / "malformed-and-empty.vtt"
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    runs = []
    for seed in ("1", "42", "12345"):
        run = subprocess.run([sys.executable, "-m", "bisub", "fix", str(source),
                              "--output-format", fmt], capture_output=True,
                             env=dict(env, PYTHONHASHSEED=seed), check=True)
        runs.append((run.stdout, run.stderr))
    assert runs[0] == runs[1] == runs[2]
    assert b"skipped 1 malformed block(s)" in runs[0][1]
    assert not runs[0][0].startswith(codecs.BOM_UTF8)
    assert b"\r" not in runs[0][0]
    cues = READERS[fmt](runs[0][0].decode("utf-8")).cues
    assert [cue.lines for cue in cues] == [["日本語", "한국어"], ["العربية"]]
