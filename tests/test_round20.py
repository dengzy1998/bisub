"""Round 20: independent timing/pairing oracles and malformed Unicode inputs."""
import random
import pytest
from bisub.formats import parse_srt, parse_vtt, parse_ass, write_ass
from bisub.io import decode_bytes
from bisub.model import Cue
from bisub.operations import merge, shift, split, wrap_line
from bisub.units import reading_units, line_limit


@pytest.mark.parametrize('seed', range(2200))
def test_merge_matches_exhaustive_overlap_oracle_and_owns_output(seed):
    r = random.Random(0x200001 + seed)
    primary = [Cue(i, start := r.randrange(100), start + r.randrange(1, 80), [f'p{i}']) for i in range(r.randrange(1, 9))]
    secondary = [Cue(i, start := r.randrange(100), start + r.randrange(1, 80), [f's{i}']) for i in range(r.randrange(1, 9))]
    drop, swap = bool(seed & 1), bool(seed & 2)
    used, expected = set(), []
    for p in sorted(primary, key=lambda c: c.start_ms):
        choices = [(max(0, min(p.end_ms, s.end_ms) - max(p.start_ms, s.start_ms)), -s.start_ms, -i, i)
                   for i, s in enumerate(secondary) if i not in used]
        best = max(choices, default=(0, 0, 0, 0))
        if best[0] > 0:
            i = best[-1]; used.add(i)
            expected.append((p.start_ms, p.end_ms, secondary[i].lines + p.lines if swap else p.lines + secondary[i].lines))
        elif not drop:
            expected.append((p.start_ms, p.end_ms, p.lines[:]))
    if not drop:
        expected.extend((s.start_ms, s.end_ms, s.lines[:]) for i, s in sorted(enumerate(secondary), key=lambda item: (item[1].start_ms, item[0])) if i not in used)
    expected.sort(key=lambda item: item[0])
    result = merge(primary, secondary, swap=swap, drop_unmatched=drop)
    assert [(c.start_ms, c.end_ms, c.lines) for c in result] == expected
    assert [c.index for c in result] == list(range(1, len(result) + 1))
    for c in result:
        c.lines.append('mutated')
    assert all('mutated' not in c.lines for c in primary + secondary)


@pytest.mark.parametrize('seed', range(2200))
def test_shift_clamp_drop_and_input_ownership(seed):
    r = random.Random(0x200002 + seed)
    offset = r.randrange(-5000, 5000)
    cues = [Cue(i, start := r.randrange(5000), start + r.randrange(1000), [f'中𠀀{i}']) for i in range(r.randrange(1, 12))]
    before = [(c.start_ms, c.end_ms, c.lines[:]) for c in cues]
    expected = [(max(0, a + offset), max(0, b + offset), lines) for a, b, lines in before if b + offset >= 0]
    result = shift(cues, offset)
    assert [(c.start_ms, c.end_ms, c.lines) for c in result] == expected
    for c in result:
        c.lines.clear()
    assert [(c.start_ms, c.end_ms, c.lines) for c in cues] == before


@pytest.mark.parametrize('seed', range(2200))
def test_malformed_timestamp_blocks_recover_following_valid_cue(seed):
    r = random.Random(0x200003 + seed)
    invalid = r.choice(('00:60:00,000', '00:00:60,000', '１２:00:00,000', '00:00:00,0000', '-1:00:00,000', '1000000:00:00,000'))
    payload = ''.join(r.choice('中𠀀😀é\u200f\u2067\ufdd0') for _ in range(1 + seed % 80))
    bad = f'bad\n{invalid} --> 00:00:02,000\nno'
    good = f'good\n00:00:01,000 --> 00:00:02,000\n{payload}'
    for parser, header in ((parse_srt, ''), (parse_vtt, 'WEBVTT\n\n')):
        result = parser(header + bad + '\n \t\n\t\n' + good)
        assert result.skipped_count == 1
        assert [(c.start_ms, c.end_ms, c.lines) for c in result.cues] == [(1000, 2000, [payload])]


@pytest.mark.parametrize('seed', range(2000))
def test_ass_shuffled_schema_and_precision_match_reference(seed):
    r = random.Random(0x200004 + seed)
    start = r.randrange(10**9); end = start + r.randrange(10000)
    text = ''.join(r.choice('中𠀀😀é ,abc\u2028\u2067') for _ in range(1 + seed % 70))
    fields = ['Start', 'End', 'Style', 'Text']; r.shuffle(fields)
    # ASS permits commas in its final Text column; use that grammar explicitly.
    fields.remove('Text'); fields.append('Text')
    from bisub.formats import format_timestamp
    values = {'Start': format_timestamp(start, ass=True), 'End': format_timestamp(end, ass=True), 'Style': 'Default', 'Text': text}
    source = '[Events]\nFormat: ' + ', '.join(fields) + '\nDialogue: ' + ','.join(values[f] for f in fields)
    result = parse_ass(source)
    assert [(c.start_ms, c.end_ms, c.lines) for c in result.cues] == [(start // 10 * 10, end // 10 * 10, [text])]
    assert parse_ass(write_ass(result.cues)).cues == result.cues


@pytest.mark.parametrize('seed', range(1800))
def test_random_bytes_decode_strictly_or_fail_without_loss(seed):
    r = random.Random(0x200005 + seed)
    data = r.randbytes(1 + seed % 180)
    try:
        decoded = decode_bytes(data)
    except (ValueError, UnicodeError):
        return
    assert isinstance(decoded, str)
    assert '\ufffd' not in decoded


@pytest.mark.parametrize('seed', range(2139))
def test_unicode_explicit_breaks_tiny_cps_and_wrap_limits(seed):
    r = random.Random(0x200006 + seed)
    segments = [''.join(r.choice('中𠀀😀éＡ\u200d\u2067abc') for _ in range(r.randrange(1, 45))) for _ in range(r.randrange(1, 5))]
    source = r.choice(('\u2028', '\u2029')).join(segments)
    limit = 1 + seed % 30
    result = wrap_line(source, limit)
    assert ''.join(result) == ''.join(segments)
    assert all(reading_units(line) <= line_limit(line, limit) for line in result)
    cue = Cue(7, 123, 123 + 1 + seed % 100, [''.join(segments)])
    parts = split([cue], max_cps=r.choice((5e-324, 1e-200, .1, 100.0)), max_line=limit)
    assert ''.join(line for c in parts for line in c.lines) == ''.join(segments)
    assert parts[0].start_ms == cue.start_ms and parts[-1].end_ms == cue.end_ms
    assert all(c.end_ms > c.start_ms for c in parts)
    assert all(a.end_ms == b.start_ms for a, b in zip(parts, parts[1:]))
