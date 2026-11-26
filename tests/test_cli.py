"""CLI integration, all commands, expected failures and real module execution."""

import builtins
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from bisub.cli import main, offset_ms
from bisub.formats import parse_srt, parse_vtt


def test_convert_end_to_end(srt_file, tmp_path):
    out = tmp_path / "out.vtt"
    assert main(["convert", str(srt_file), str(out)]) == 0
    assert parse_vtt(out.read_text(encoding="utf-8")).cues[0].lines == ["你好世界"]


def test_convert_stdin_stdout(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("00:00:01,234 --> 00:00:02,567\nHello\n"))
    assert main(["convert", "-", "-", "--from", "srt", "--to", "vtt"]) == 0
    output = capsys.readouterr()
    assert output.out.startswith("WEBVTT\n\n00:00:01.234 --> 00:00:02.567")
    assert output.err == ""


def test_convert_vtt_stream(monkeypatch, tmp_path):
    monkeypatch.setattr("sys.stdin", io.StringIO("WEBVTT\n\n00:01.000 --> 00:02.000\nHi\n"))
    out = tmp_path / "out.ass"
    assert main(["convert", "-", str(out), "--input-format", "vtt"]) == 0
    assert "Dialogue: 0,0:00:01.00,0:00:02.00" in out.read_text()


def test_transform_stdout_retains_input_format(tmp_path, capsys):
    source = tmp_path / "input.vtt"
    source.write_text("WEBVTT\n\n00:01.000 --> 00:02.000\nHello\n")
    assert main(["shift", str(source), "--by", "1s"]) == 0
    output = capsys.readouterr().out
    assert output.startswith("WEBVTT")
    assert parse_vtt(output).cues[0].start_ms == 2000


def test_missing_file(capsys):
    assert main(["convert", "missing.srt", "out.vtt"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("bisub: ")
    assert "Traceback" not in err


@pytest.mark.parametrize("which", ["input", "output"])
def test_unknown_extension(which, srt_file, tmp_path, capsys):
    args = ["convert", str(srt_file), str(tmp_path / "out.unknown")]
    if which == "input":
        args[1] = str(tmp_path / "in.unknown")
    assert main(args) == 1
    assert "unknown subtitle format" in capsys.readouterr().err


@pytest.mark.parametrize("command", ["convert", "shift", "split", "merge", "fix", "check", "zhconv"])
def test_command_help(command, capsys):
    with pytest.raises(SystemExit) as exc:
        main([command, "--help"])
    assert exc.value.code == 0
    assert "usage:" in capsys.readouterr().out


@pytest.mark.parametrize("args", [[], ["nonsense"], ["shift", "input.srt"],
                                  ["shift", "input.srt", "--by", "bad"],
                                  ["zhconv", "input.srt", "--to", "invalid"],
                                  ["split", "input.srt", "--max-cps", "nan"]])
def test_usage_errors(args, capsys):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    assert "usage:" in capsys.readouterr().err


@pytest.mark.parametrize("offset,expected", [("1.5s", 2500), ("-300ms", 700), ("-1.5s", 0)])
def test_shift_negative_option_handling(offset, expected, srt_file, capsys):
    assert main(["shift", str(srt_file), "--by", offset]) == 0
    assert parse_srt(capsys.readouterr().out).cues[0].start_ms == expected


@pytest.mark.parametrize("value,expected", [("1.5s", 1500), ("-300ms", -300), (".5", 500), ("+0.25s", 250)])
def test_offset_parser(value, expected):
    assert offset_ms(value) == expected


def test_split_cli(srt_file, capsys):
    assert main(["split", str(srt_file), "--max-line", "2"]) == 0
    assert parse_srt(capsys.readouterr().out).cues[0].lines == ["你好", "世界"]


def test_merge_cli_swap_drop(srt_file, tmp_path):
    en = tmp_path / "en.srt"
    en.write_text("1\n00:00:01,000 --> 00:00:03,000\nHello\n\n2\n00:00:05,000 --> 00:00:06,000\nBye\n")
    out = tmp_path / "merged.srt"
    assert main(["merge", str(srt_file), str(en), "--swap", "--drop-unmatched", "-o", str(out)]) == 0
    result = parse_srt(out.read_text(encoding="utf-8"))
    assert len(result.cues) == 1
    assert result.cues[0].lines == ["Hello", "你好世界"]


def test_merge_stdin_twice(capsys):
    assert main(["merge", "-", "-"]) == 1
    assert "both merge inputs" in capsys.readouterr().err


def test_fix_gb18030(tmp_path):
    source, output = tmp_path / "legacy.srt", tmp_path / "fixed.srt"
    source.write_bytes(("8\r\n00:00:02,000 --> 00:00:04,000\r\n简体字幕\r\n\r\n"
                        "9\r\n00:00:00,000 --> 00:00:03,000\r\n中文\r\n\r\n"
                        "10\r\n00:00:05,000 --> 00:00:06,000\r\n\r\n").encode("gb18030"))
    assert main(["fix", str(source), "-o", str(output)]) == 0
    raw = output.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw
    cues = parse_srt(raw.decode("utf-8")).cues
    assert [c.lines for c in cues] == [["中文"], ["简体字幕"]]
    assert cues[0].end_ms == 2000
    assert [c.index for c in cues] == [1, 2]


def test_check_clean(srt_file, capsys):
    assert main(["check", str(srt_file)]) == 0
    assert "0 error(s), 0 warning(s)" in capsys.readouterr().out


@pytest.mark.parametrize("strict,expected", [(False, 0), (True, 1)])
def test_check_warnings(tmp_path, capsys, strict, expected):
    path = tmp_path / "warn.srt"
    path.write_text("1\n00:00:00,000 --> 00:00:00,100\nx\n")
    assert main(["check", str(path)] + (["--strict"] if strict else [])) == expected
    assert "WARNING" in capsys.readouterr().out


def test_check_errors_and_json(tmp_path, capsys):
    path = tmp_path / "bad.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\n\n")
    assert main(["check", str(path), "--json"]) == 1
    value = json.loads(capsys.readouterr().out)
    assert value["errors"] == 1
    assert value["issues"][0]["code"] == "empty"


def test_zhconv_cli(srt_file, capsys):
    srt_file.write_text("1\n00:00:01,234 --> 00:00:02,567\n汉语简体\n", encoding="utf-8")
    assert main(["zhconv", str(srt_file), "--to", "tw"]) == 0
    result = capsys.readouterr().out
    assert "漢語簡體" in result
    assert "00:00:01,234 --> 00:00:02,567" in result


def test_zhconv_missing_friendly(srt_file, monkeypatch, capsys):
    original_import = builtins.__import__
    def missing(name, *args, **kwargs):
        if name == "opencc":
            raise ImportError("not installed")
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", missing)
    assert main(["zhconv", str(srt_file), "--to", "tw"]) == 1
    assert "pip install" in capsys.readouterr().err


def test_module_subprocess(srt_file, tmp_path):
    environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    out = tmp_path / "out.vtt"
    result = subprocess.run([sys.executable, "-m", "bisub", "convert", str(srt_file), str(out)],
                            capture_output=True, text=True, env=environment)
    assert result.returncode == 0, result.stderr
    assert out.read_text(encoding="utf-8").startswith("WEBVTT")


def test_bad_format_friendly(tmp_path, capsys):
    path = tmp_path / "bad.srt"
    path.write_text("garbage")
    assert main(["fix", str(path)]) == 1
    assert "no valid SRT cues" in capsys.readouterr().err


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "bisub 0.1.0" in capsys.readouterr().out
