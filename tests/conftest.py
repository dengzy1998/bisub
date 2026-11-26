"""Make the src layout importable without installing the project."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bisub.model import Cue


@pytest.fixture
def cues():
    return [Cue(1, 1000, 3000, ["你好世界", "Hello world"]),
            Cue(2, 4000, 6000, ["再见", "Goodbye"])]


@pytest.fixture
def srt_file(tmp_path):
    path = tmp_path / "input.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:03,000\n你好世界\n\n", encoding="utf-8")
    return path
