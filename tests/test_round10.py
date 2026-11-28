"""Round 10: exact decimal offsets and independent operation/parser probes."""
import copy
import random
from decimal import Decimal, localcontext
import pytest
from bisub import Cue
from bisub.cli import offset_ms
from bisub.formats import parse_srt, parse_vtt
from bisub.operations import shift, split
from bisub.units import reading_units


@pytest.mark.parametrize('seed', range(200))
def test_large_decimal_offsets_retain_each_millisecond(seed):
    millis = 2**53 + seed * 7919 + 1
    sign = '-' if seed % 2 else '+'
    value = f'{sign}{millis // 1000}.{millis % 1000:03}s'
    assert offset_ms(value) == (-millis if seed % 2 else millis)
    assert offset_ms(f'{sign}{millis}ms') == (-millis if seed % 2 else millis)


@pytest.mark.parametrize('seed', range(160))
def test_fractional_offsets_use_exact_half_even_rounding(seed):
    with localcontext() as context:
        context.prec = 80
        value = Decimal(seed + 1) / 1000 + Decimal('0.0005')
        value += Decimal('1e-40') * (1 if seed % 2 else -1)
        if seed % 3:
            value = -value
        assert offset_ms(f'{value:f}s') == round(value * 1000)
        assert offset_ms(f'{value * 1000:f}ms') == round(value * 1000)


@pytest.mark.parametrize('seed', range(160))
def test_unicode_multiline_split_preserves_span_and_visible_order(seed):
    rng = random.Random(0xA100 + seed)
    alphabet = '中A😀\u0301\u200d\u2028\u00a0\U000323b0 \t'
    cue = Cue(99, seed - 80, seed + rng.randrange(2, 600),
              [''.join(rng.choice(alphabet) for _ in range(80)) for _ in range(3)])
    before = copy.deepcopy(cue)
    result = split([cue], max_cps=rng.choice([0.01, 1, 7]), max_line=3)
    assert result[0].start_ms == cue.start_ms
    assert result[-1].end_ms == cue.end_ms
    assert all(a.end_ms == b.start_ms for a, b in zip(result, result[1:]))
    assert all(c.end_ms > c.start_ms for c in result)
    visible = lambda lines: ''.join(ch for line in lines for ch in line if not ch.isspace())
    assert visible([line for c in result for line in c.lines]) == visible(cue.lines)
    assert all(reading_units(line) <= 3 for c in result for line in c.lines)
    assert cue == before


@pytest.mark.parametrize('seed', range(120))
def test_shift_composition_without_clamping_matches_integer_oracle(seed):
    rng = random.Random(0xA200 + seed)
    cues = [Cue(i, start := rng.randrange(10000, 50000), start + rng.randrange(2000), ['中', str(i)])
            for i in range(12)]
    before = copy.deepcopy(cues)
    left, right = rng.randrange(-2000, 2000), rng.randrange(-2000, 2000)
    expected = [Cue(i, c.start_ms + left + right, c.end_ms + left + right, list(c.lines))
                for i, c in enumerate(cues, 1)]
    result = shift(shift(cues, left), right)
    assert result == expected
    result[0].lines.append('changed')
    assert cues == before


@pytest.mark.parametrize('seed', range(120))
def test_malformed_timestamp_blocks_do_not_hide_following_unicode_cue(seed):
    rng = random.Random(0xA300 + seed)
    stamp = rng.choice(['00:60:00,000', '00:00:60,000', '０0:00:01,000',
                        '1000000:00:00,000', '00:00:01,000x', '-01:00:00,000'])
    payload = '中😀\u0301\u200d\u2028' + str(seed)
    source = f'bad\n{stamp} --> 00:00:02,000\nbroken\n\n42\n00:00:01,000 --> 00:00:02,000\n{payload}\n\n'
    for parse in (parse_srt, parse_vtt):
        parsed = parse(source)
        assert parsed.skipped_count == 1
        assert parsed.cues == [Cue(42, 1000, 2000, [payload])]


@pytest.mark.parametrize('value,delta', [('0.0005000000000000000000001s', 1),
                                       ('-0.0005000000000000000000001s', -1),
                                       ('0.0014999999999999999999999s', 1),
                                       ('-0.0014999999999999999999999s', -1)])
def test_exact_offset_reaches_cli_output(value, delta, tmp_path):
    from bisub.cli import main
    source, destination = tmp_path / 'source.srt', tmp_path / 'out.srt'
    source.write_text('1\n00:00:01,000 --> 00:00:02,000\n中😀\n\n', encoding='utf-8')
    assert main(['shift', str(source), '--by=' + value, '-o', str(destination)]) == 0
    assert parse_srt(destination.read_text(encoding='utf-8')).cues == [
        Cue(1, 1000 + delta, 2000 + delta, ['中😀'])]
