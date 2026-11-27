"""Text fidelity and a simple independent oracle for greedy overlap pairing."""
import random
import pytest
from bisub import Cue
from bisub.formats import parse_srt, parse_vtt, write_srt, write_vtt
from bisub.operations import merge


@pytest.mark.parametrize('reader,writer', [(parse_srt, write_srt), (parse_vtt, write_vtt)])
@pytest.mark.parametrize('padding', [' ', '  ', '\t', '\u3000', '\u00a0', ' \t '])
@pytest.mark.parametrize('text', ['中文', 'English', '😀 e\u0301'])
@pytest.mark.parametrize('newline', ['\n', '\r\n', '\r'])
def test_final_cue_preserves_text_whitespace(reader, writer, padding, text, newline):
    lines = [padding + text + padding]
    source = writer([Cue(1, 1000, 2000, lines)]).replace('\n', newline)
    result = reader(source)
    assert result.skipped_count == 0
    assert result.cues == [Cue(1, 1000, 2000, lines)]


@pytest.mark.parametrize('seed', range(70))
def test_merge_matches_brute_force_greedy_oracle(seed):
    rng = random.Random(seed)
    primary = [Cue(i, rng.randrange(100), 0, [f'p{i}']) for i in range(15)]
    secondary = [Cue(i, rng.randrange(100), 0, [f's{i}']) for i in range(20)]
    for cue in primary + secondary:
        cue.end_ms = cue.start_ms + rng.randrange(1, 90)
    swap, drop = bool(seed % 2), bool(seed % 3)
    available = sorted(enumerate(secondary), key=lambda item: (item[1].start_ms, item[0]))
    expected = []
    for cue in sorted(primary, key=lambda c: c.start_ms):
        best = max(available, key=lambda item: max(0, min(cue.end_ms, item[1].end_ms) - max(cue.start_ms, item[1].start_ms)), default=None)
        if best is not None and min(cue.end_ms, best[1].end_ms) > max(cue.start_ms, best[1].start_ms):
            available.remove(best)
            lines = best[1].lines + cue.lines if swap else cue.lines + best[1].lines
            expected.append((cue.start_ms, cue.end_ms, lines))
        elif not drop:
            expected.append((cue.start_ms, cue.end_ms, cue.lines))
    if not drop:
        expected.extend((c.start_ms, c.end_ms, c.lines) for _, c in available)
    expected.sort(key=lambda item: item[0])
    before = [(c.index, c.start_ms, c.end_ms, list(c.lines)) for c in primary + secondary]
    actual = merge(primary, secondary, swap=swap, drop_unmatched=drop)
    assert [(c.start_ms, c.end_ms, c.lines) for c in actual] == expected
    assert [c.index for c in actual] == list(range(1, len(actual) + 1))
    assert [(c.index, c.start_ms, c.end_ms, c.lines) for c in primary + secondary] == before


@pytest.mark.parametrize('prefix', ['  \n', '\t\r\n', '\u3000\n'])
def test_leading_container_whitespace_remains_tolerated(prefix):
    result = parse_srt(prefix + '1\n00:00:01,000 --> 00:00:02,000\ntext ')
    assert result.skipped_count == 0
    assert result.cues == [Cue(1, 1000, 2000, ['text '])]


@pytest.mark.parametrize('reader,writer', [(parse_srt, write_srt), (parse_vtt, write_vtt)])
@pytest.mark.parametrize('separator', ['\v', '\f', '\x1c', '\x1d', '\x1e', '\x85', '\u2028', '\u2029'])
def test_non_container_line_separators_remain_literal_text(reader, writer, separator):
    cues = [Cue(1, 1000, 2000, ['before' + separator + 'after', 'last' + separator])]
    result = reader(writer(cues))
    assert result.skipped_count == 0
    assert result.cues == cues
