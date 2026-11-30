"""Round 13: bounded file reads and generated parser/stream invariants."""
import random

import pytest

from bisub.formats import format_timestamp, parse_srt, parse_vtt, write_srt, write_vtt
from bisub.model import Cue
from bisub.safeio import read_bytes, read_stream


class ReadProbe:
    def __init__(self, stream):
        self.stream = stream
        self.sizes = []

    def fileno(self):
        return self.stream.fileno()

    def read(self, size):
        self.sizes.append(size)
        return self.stream.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return self.stream.__exit__(*args)


@pytest.mark.parametrize("seed", range(600))
def test_regular_file_reads_are_chunk_bounded_and_byte_exact(seed, tmp_path, monkeypatch):
    rng = random.Random(0xD130 + seed)
    data = rng.randbytes(rng.randrange(0, 180_000))
    path = tmp_path / "source.bin"
    path.write_bytes(data)
    original_fdopen = __import__("os").fdopen
    probes = []

    def tracked(fd, mode):
        probe = ReadProbe(original_fdopen(fd, mode))
        probes.append(probe)
        return probe

    monkeypatch.setattr("bisub.safeio.os.fdopen", tracked)
    assert read_bytes(path, limit=200_000) == data
    assert probes and probes[0].sizes
    assert max(probes[0].sizes) <= 64 * 1024


@pytest.mark.parametrize("seed", range(600))
def test_srt_and_vtt_generated_cues_round_trip_exactly(seed):
    rng = random.Random(0xD230 + seed)
    alphabet = "中文A😀\u0301\u200d\u00a0!?"
    cues = []
    cursor = rng.randrange(0, 1000)
    for index in range(rng.randrange(1, 8)):
        start = cursor + rng.randrange(0, 1200)
        end = start + rng.randrange(0, 20_000)
        lines = ["".join(rng.choice(alphabet) for _ in range(rng.randrange(1, 30)))
                 for _ in range(rng.randrange(1, 4))]
        cues.append(Cue(index + 10, start, end, lines))
        cursor = end + rng.randrange(0, 1000)

    expected = [Cue(i + 1, cue.start_ms, cue.end_ms, cue.lines[:])
                for i, cue in enumerate(cues)]
    for source, parser in ((write_srt(cues), parse_srt), (write_vtt(cues), parse_vtt)):
        parsed = parser(source)
        assert parsed.skipped_count == 0
        assert parsed.cues == expected


@pytest.mark.parametrize("seed", range(600))
def test_invalid_timing_block_isolated_from_following_valid_cue(seed):
    rng = random.Random(0xD330 + seed)
    invalid = rng.choice([
        "00:60:00,000", "00:00:60,000", "-00:00:01,000",
        "00:00:01.0000", "００:00:01,000", "1000000:00:00,000",
        "00:00:01,00x", "00:00:01,000x",
    ])
    content = "字😀" + str(seed)
    valid = f"42\n00:00:01,000 --> 00:00:02,000\n{content}\n\n"
    malformed = f"bad\n{invalid} --> 00:00:03,000\nignored\n\n"
    for parse in (parse_srt, parse_vtt):
        result = parse(malformed + valid)
        assert result.skipped_count == 1
        assert result.cues == [Cue(42, 1000, 2000, [content])]


@pytest.mark.parametrize("seed", range(300))
def test_timestamp_formatting_and_parsing_match_integer_millisecond_oracle(seed):
    rng = random.Random(0xD430 + seed)
    value = rng.randrange(0, 999_999 * 3_600_000)
    formatted = format_timestamp(value)
    source = f"1\n{formatted} --> {format_timestamp(value + 1)}\nx\n\n"
    result = parse_srt(source)
    assert result.skipped_count == 0
    assert result.cues == [Cue(1, value, value + 1, ["x"])]
    assert parse_vtt("WEBVTT\n\n" + source.replace(",", ".").split("\n", 1)[1]).cues[0].start_ms == value


@pytest.mark.parametrize("seed", range(300))
def test_text_stream_respects_utf8_byte_limit_at_random_chunk_edges(seed):
    rng = random.Random(0xD530 + seed)
    text = "".join(rng.choice("中A😀\u0301") for _ in range(rng.randrange(1, 300)))
    raw = text.encode("utf-8")
    limit = len(raw)
    assert read_stream(_TinyTextStream(text, 1 + seed % 13), limit=limit) == text
    if limit:
        with pytest.raises(ValueError, match="size limit"):
            read_stream(_TinyTextStream(text, 1 + seed % 13), limit=limit - 1)


class _TinyTextStream:
    def __init__(self, text, chunk):
        self.text, self.chunk, self.position = text, chunk, 0

    def read(self, size):
        result = self.text[self.position:self.position + min(size, self.chunk)]
        self.position += len(result)
        return result
