"""Round 9: short-read regressions and independent timing/format fuzzing."""
import copy
import random
import pytest
from bisub import Cue
from bisub.safeio import read_stream
from bisub.qa import check
from bisub.formats import parse_ass, parse_srt, parse_vtt, write_ass, write_srt, write_vtt
from bisub.operations import merge

class ShortStream:
    """A legal blocking stream whose reads stop before the requested length."""
    def __init__(self, value, chunk):
        self.value, self.chunk, self.position = value, chunk, 0
        self.requests = []

    def read(self, size):
        assert size > 0
        self.requests.append(size)
        result = self.value[self.position:self.position + min(size, self.chunk)]
        self.position += len(result)
        return result


@pytest.mark.parametrize("seed", range(120))
def test_short_stream_reads_to_eof_and_preserves_type(seed):
    rng = random.Random(0x9000 + seed)
    text = "".join(rng.choice("中A😀\t\n\u0301\u200d") for _ in range(20 + seed))
    value = text.encode("utf-8") if seed % 2 else text
    stream = ShortStream(value, 1 + seed % 13)
    assert read_stream(stream, len(text.encode("utf-8"))) == value
    assert stream.position == len(value)
    assert all(n <= 65536 for n in stream.requests)


@pytest.mark.parametrize("seed", range(120))
def test_short_stream_cannot_bypass_utf8_byte_budget(seed):
    text = ("中😀A" * (10 + seed))
    value = text if seed % 2 else text.encode("utf-8")
    stream = ShortStream(value, 1 + seed % 11)
    with pytest.raises(ValueError, match="size limit"):
        read_stream(stream, len(text.encode("utf-8")) - 1)


@pytest.mark.parametrize("seed", range(80))
def test_first_negative_cue_is_invalid_but_has_no_previous_overlap(seed):
    start = -1000 - seed * 17
    cues = [Cue(1, start, start + 50, ["中"]), Cue(2, start + 100, start + 150, ["A"])]
    issues = check(cues)
    assert {issue.cue_index for issue in issues if issue.code == "invalid_timing"} == {1, 2}
    assert not [issue for issue in issues if issue.code == "overlap"]
    cues.insert(1, Cue(3, start + 1, start + 20, ["overlap"]))
    assert {issue.cue_index for issue in check(cues) if issue.code == "overlap"} == {3}


@pytest.mark.parametrize("seed", range(80))
def test_ass_override_and_escape_pipeline(seed):
    rng = random.Random(0x9100 + seed)
    text = "".join(rng.choice("中A😀𠀀\u0301\u200d ") for _ in range(35))
    source = "[Events]\nFormat: Start, End, Text\n" + rf"Dialogue: 0:00:01.00,0:00:02.50,{{\b1}}{text}{{\b0}}\Ntail\h{seed}" + "\n"
    result = parse_ass(source)
    assert result.cues == [Cue(1, 1000, 2500, [text, f"tail {seed}"])]
    assert result.skipped_count == 0


@pytest.mark.parametrize("seed", range(100))
def test_merge_nonmonotone_endpoints_matches_exhaustive_oracle(seed):
    rng = random.Random(0x9200 + seed)
    groups = [[Cue(i, start := rng.randrange(-30, 30), start + rng.randrange(1, 90), [f"{side}{i}"])
               for i in range(15)] for side in "ps"]
    before = copy.deepcopy(groups)
    primary, secondary = groups
    available = sorted(enumerate(secondary), key=lambda row: (row[1].start_ms, row[0]))
    expected = []
    for cue in sorted(primary, key=lambda c: c.start_ms):
        best = max(available, key=lambda row: min(cue.end_ms, row[1].end_ms) - max(cue.start_ms, row[1].start_ms), default=None)
        if best and min(cue.end_ms, best[1].end_ms) > max(cue.start_ms, best[1].start_ms):
            available.remove(best)
            expected.append((cue.start_ms, cue.end_ms, cue.lines + best[1].lines))
        else:
            expected.append((cue.start_ms, cue.end_ms, cue.lines))
    expected.extend((c.start_ms, c.end_ms, c.lines) for _, c in available)
    expected.sort(key=lambda row: row[0])
    assert [(c.start_ms, c.end_ms, c.lines) for c in merge(primary, secondary)] == expected
    assert groups == before


@pytest.mark.parametrize("seed", range(100))
def test_generated_format_roundtrips_across_hour_boundaries(seed):
    rng = random.Random(0x9300 + seed)
    start = rng.choice([0, 59990, 3599990, 360000000, 359999999990]) + 10 * seed
    text = "中😀\u0301\u200d\u2028" + str(seed)
    cues = [Cue(1, start, start + 1010, [text, " tail "])]
    for write, parse in [(write_srt, parse_srt), (write_vtt, parse_vtt), (write_ass, parse_ass)]:
        assert parse(write(cues)).cues == cues
