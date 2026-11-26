"""Encoding detection and the single filesystem/stream boundary."""

import io

import pytest

from bisub.io import (decode_bytes, infer_format, read_subtitles, read_text,
                      write_subtitles, write_text)


@pytest.mark.parametrize("encoding,text", [
    ("utf-8", "你好世界"), ("utf-8-sig", "你好世界"), ("gb18030", "简体中文字幕测试"),
    ("big5", "繁體中文字幕測試"), ("utf-8", "Hello"),
])
def test_decode_encoding(encoding, text):
    assert decode_bytes(text.encode(encoding)) == text


def test_decode_bad_bytes():
    with pytest.raises(ValueError, match="cannot decode"):
        decode_bytes(b"\xff")


def test_read_text_path(tmp_path):
    path = tmp_path / "text"
    path.write_bytes("中文".encode("gb18030"))
    assert read_text(str(path)) == "中文"


def test_read_text_stdin(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("你好"))
    assert read_text("-") == "你好"


def test_read_binary_stdin(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO("字幕".encode("gb18030"))))
    assert read_text("-") == "字幕"


def test_write_binary_stdout(monkeypatch):
    buffer = io.BytesIO()
    monkeypatch.setattr("sys.stdout", io.TextIOWrapper(buffer, encoding="ascii"))
    write_text("-", "中文\r\n")
    assert buffer.getvalue() == "中文\n".encode("utf-8")


def test_write_text_stdout(monkeypatch):
    output = io.StringIO()
    monkeypatch.setattr("sys.stdout", output)
    write_text("-", "中文\r\n")
    assert output.getvalue() == "中文\n"


def test_write_always_utf8_lf(tmp_path):
    path = tmp_path / "out.txt"
    write_text(str(path), "中文\r\nhello\r")
    assert path.read_bytes() == "中文\nhello\n".encode("utf-8")


@pytest.mark.parametrize("path,explicit,default,expected", [("in.SRT", None, None, "srt"),
    ("file.vtt", None, None, "vtt"), ("-", "ass", None, "ass"), ("-", None, "srt", "srt"),
    ("file.txt", "vtt", None, "vtt")])
def test_infer_format(path, explicit, default, expected):
    assert infer_format(path, explicit, default) == expected


@pytest.mark.parametrize("path", ["file.txt", "file", "-"])
def test_unknown_format(path):
    with pytest.raises(ValueError, match="unknown subtitle format"):
        infer_format(path)


def test_read_reports_skipped(srt_file, capsys):
    with srt_file.open("a", encoding="utf-8") as stream:
        stream.write("bad\n\n")
    result = read_subtitles(str(srt_file))
    assert result.skipped_count == 1
    assert "skipped 1 malformed" in capsys.readouterr().err


def test_bad_subtitles(tmp_path):
    path = tmp_path / "bad.srt"
    path.write_text("not subtitles")
    with pytest.raises(ValueError, match="no valid"):
        read_subtitles(str(path))


def test_empty_input_allowed(tmp_path):
    path = tmp_path / "empty.srt"
    path.write_bytes(b"")
    assert read_subtitles(str(path)).cues == []


@pytest.mark.parametrize("extension", ["srt", "vtt", "ass"])
def test_garbage_rejected_in_all_formats(tmp_path, extension):
    path = tmp_path / ("bad." + extension)
    path.write_text("not subtitles")
    with pytest.raises(ValueError, match="no valid"):
        read_subtitles(str(path))


@pytest.mark.parametrize("extension,text", [("vtt", "WEBVTT\n\n"), ("ass", "[Script Info]\n[Events]\n")])
def test_valid_empty_containers(tmp_path, extension, text):
    path = tmp_path / ("empty." + extension)
    path.write_text(text)
    assert read_subtitles(str(path)).cues == []


def test_read_write_subtitles(tmp_path, cues):
    path = str(tmp_path / "out.srt")
    write_subtitles(path, cues)
    assert read_subtitles(path).cues == cues
