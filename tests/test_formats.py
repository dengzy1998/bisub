"""Tolerant parsing, deterministic writing, and supported round trips."""

import pytest

from bisub.formats import (format_timestamp, parse_ass, parse_srt, parse_vtt,
                           timestamp_ms, write_ass, write_srt, write_vtt)
from bisub.model import Cue

BASE = "1\n01:02:03,456 --> 01:02:05,678\n你好\nHello\n\n"


@pytest.mark.parametrize("text", [BASE, "\ufeff" + BASE, BASE.replace("\n", "\r\n"),
                                 BASE.replace(",", "."), BASE[2:], "\n\n" + BASE + "\n\n"])
def test_srt_tolerant(text):
    result = parse_srt(text)
    assert result.cues == [Cue(1, 3723456, 3725678, ["你好", "Hello"])]
    assert result.skipped_count == 0


@pytest.mark.parametrize("bad", ["garbage", "2\nnot a time\nx", "00:61:00,000 --> 00:62:00,000\nx",
                                "2\n00:00:05,000 --> 00:00:01,000\nx"])
def test_srt_malformed_count(bad):
    result = parse_srt(BASE + bad + "\n\n")
    assert len(result.cues) == 1
    assert result.skipped_count == 1


def test_srt_empty_cue_is_not_dropped_by_parser():
    assert parse_srt("1\n00:00:01,000 --> 00:00:02,000\n\n").cues[0].lines == []


def test_srt_index_preserved():
    assert parse_srt(BASE.replace("1\n", "92\n", 1)).cues[0].index == 92


@pytest.mark.parametrize("text", ["", "\ufeff", "\r\n\n"])
def test_empty_srt(text):
    assert parse_srt(text).cues == []
    assert parse_srt(text).skipped_count == 0


@pytest.mark.parametrize("header", ["WEBVTT", "WEBVTT - example", "\ufeffWEBVTT", "WEBVTT\nKind: captions\nLanguage: en"])
def test_vtt_headers(header):
    result = parse_vtt(header + "\n\n00:01.000 --> 00:03.000\nHi\n\n")
    assert result.cues == [Cue(1, 1000, 3000, ["Hi"])]
    assert result.skipped_count == 0


@pytest.mark.parametrize("identifier", ["", "cue-name\n", "12\n"])
def test_vtt_identifier_and_settings(identifier):
    result = parse_vtt("WEBVTT\n\n" + identifier + "00:00:01.000 --> 00:00:02.000 align:start position:20%\nHi\n")
    assert result.cues[0].start_ms == 1000
    assert result.cues[0].end_ms == 2000
    assert result.cues[0].lines == ["Hi"]


@pytest.mark.parametrize("note", ["NOTE\nignore this", "NOTE side note\nignore", "STYLE\n::cue {color: red}", "REGION\nid:r1"])
def test_vtt_noncue_blocks_skipped(note):
    result = parse_vtt("WEBVTT\n\n" + note + "\n\n00:00:01.000 --> 00:00:02.000\nHi\n")
    assert len(result.cues) == 1
    assert result.skipped_count == 0


def test_vtt_note_prefix_is_valid_identifier():
    assert len(parse_vtt("WEBVTT\n\nNOTEbook\n00:01.000 --> 00:02.000\nHi").cues) == 1


@pytest.mark.parametrize("content,expected", [
    ("hello, world, again", ["hello, world, again"]),
    (r"{\an8}{\i1}Hello{\i0}", ["Hello"]),
    (r"你好\NHello", ["你好", "Hello"]),
    (r"a\nb\hc", ["a", "b c"]),
])
def test_ass_text(content, expected):
    text = "[Events]\nDialogue: 0,0:00:01.23,0:00:02.45,Default,,0,0,0,," + content
    result = parse_ass(text)
    assert result.cues == [Cue(1, 1230, 2450, expected)]


def test_ass_custom_format():
    result = parse_ass("[Events]\nFormat: Start, End, Text\nDialogue: 0:00:01.00,0:00:02.00,Hi, there")
    assert result.cues[0].lines == ["Hi, there"]


def test_ass_ignores_non_events():
    assert parse_ass("[Script Info]\nDialogue: invalid\n").cues == []


@pytest.mark.parametrize("bad", ["Dialogue: bad", "Dialogue: 0,0:00:02.00,0:00:01.00,Default,,0,0,0,,x"])
def test_ass_bad_dialogue(bad):
    assert parse_ass("[Events]\n" + bad).skipped_count == 1


def test_writers_round_trip(cues):
    assert parse_srt(write_srt(parse_vtt(write_vtt(cues)).cues)).cues == cues
    assert parse_ass(write_ass(cues)).cues == cues
    assert parse_srt(write_srt(cues)).cues == cues


@pytest.mark.parametrize("writer,parser", [(write_srt, parse_srt), (write_vtt, parse_vtt), (write_ass, parse_ass)])
def test_writer_empty(writer, parser):
    assert parser(writer([])).cues == []


def test_writer_syntax_and_renumber(cues):
    cues[0].index = 99
    srt = write_srt(cues)
    assert srt.startswith("1\n00:00:01,000 --> 00:00:03,000\n")
    assert write_vtt(cues).startswith("WEBVTT\n\n00:00:01.000")
    assert "[V4+ Styles]" in write_ass(cues)
    assert "Style: Default," in write_ass(cues)
    assert "\r" not in srt


def test_ass_centisecond_precision():
    result = parse_ass(write_ass([Cue(1, 1234, 5678, ["x"])]))
    assert (result.cues[0].start_ms, result.cues[0].end_ms) == (1230, 5670)


@pytest.mark.parametrize("value,expected", [("01:02:03,456", 3723456), ("00:01.234", 1234), ("0:00:01.23", 1230)])
def test_timestamp(value, expected):
    assert timestamp_ms(value) == expected


def test_format_timestamp():
    assert format_timestamp(3723456) == "01:02:03,456"
    assert format_timestamp(-1) == "00:00:00,000"


@pytest.mark.parametrize("millis", range(120))
def test_millisecond_precision_round_trips_across_fraction_boundary(millis):
    value = format_timestamp(3_600_000 + millis)
    assert timestamp_ms(value) == 3_600_000 + millis


@pytest.mark.parametrize("identifier", ["WEBVTTcue", "WEBVTT-1", "WEBVTT_1", "WEBVTT中文"])
def test_vtt_header_prefix_is_a_valid_cue_identifier(identifier):
    parsed = parse_vtt(f"WEBVTT\n\n{identifier}\n00:01.000 --> 00:02.000\nhello")
    assert parsed.cues == [Cue(1, 1000, 2000, ["hello"])]


def test_vtt_header_word_is_identifier_after_header():
    assert len(parse_vtt("WEBVTT\n\nWEBVTT\n00:01.000 --> 00:02.000\nhello").cues) == 1


@pytest.mark.parametrize("millis", [0, 1, 9, 10, 99, 999, 1000, 59999, 60000, 3599999, 3600000, 3599999999999])
@pytest.mark.parametrize("writer,parser,precision", [(write_srt, parse_srt, 1), (write_vtt, parse_vtt, 1), (write_ass, parse_ass, 10)])
def test_writer_timestamp_boundaries(millis, writer, parser, precision):
    end = min(millis + 99, 3599999999999)
    result = parser(writer([Cue(7, millis, end, ["中 English"])]))
    assert result.skipped_count == 0
    assert len(result.cues) == 1
    assert (result.cues[0].start_ms, result.cues[0].end_ms) == (millis // precision * precision, end // precision * precision)
    assert result.cues[0].lines == ["中 English"]
