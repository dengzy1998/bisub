"""Round-12 filesystem metadata contracts."""

import os
import stat

import pytest

from bisub.cli import main
from bisub.safeio import atomic_write


PAYLOADS = (
    "atomic output\n",
    "字幕 — 中文 — 🧭\n",
    "quotes: ' \" & < >; final line",
)
RWX_MODES = range(0o1000) if os.name == "posix" else (0o600, 0o640, 0o644, 0o700)


@pytest.mark.parametrize("mode", RWX_MODES, ids=lambda mode: f"mode-{mode:03o}")
@pytest.mark.parametrize("text", PAYLOADS, ids=("ascii", "unicode", "punctuation"))
def test_atomic_replacement_preserves_every_rwx_mode(tmp_path, mode, text):
    destination = tmp_path / "article.srt"
    destination.write_text("previous output", encoding="utf-8")
    destination.chmod(mode)

    atomic_write(destination, text)

    assert stat.S_IMODE(destination.stat().st_mode) == mode
    destination.chmod(0o600)
    assert destination.read_text(encoding="utf-8") == text
    assert sorted(path.name for path in tmp_path.iterdir()) == ["article.srt"]


@pytest.mark.parametrize("special", (0o1000, 0o2000, 0o4000))
def test_atomic_replacement_drops_special_permission_bits(tmp_path, special):
    destination = tmp_path / "article.srt"
    destination.write_text("previous output", encoding="utf-8")
    destination.chmod(0o640 | special)

    atomic_write(destination, "new output")

    assert stat.S_IMODE(destination.stat().st_mode) == 0o640


def test_cli_conversion_retains_existing_output_permissions(tmp_path):
    source = tmp_path / "input.srt"
    source.write_text("1\n00:00:01,000 --> 00:00:02,000\nhello\n", encoding="utf-8")
    destination = tmp_path / "output.vtt"
    destination.write_text("old", encoding="utf-8")
    destination.chmod(0o640)

    assert main(["convert", str(source), str(destination), "--to", "vtt"]) == 0

    assert stat.S_IMODE(destination.stat().st_mode) == 0o640
    assert destination.read_text(encoding="utf-8").startswith("WEBVTT\n")
