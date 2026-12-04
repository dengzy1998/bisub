"""Round 16: mixed-language fragment limits and adversarial state boundaries."""
from copy import deepcopy
from decimal import localcontext
import random

import pytest

from bisub.cli import offset_ms
from bisub.formats import parse_ass
from bisub.model import Cue
from bisub.operations import merge, wrap_line
from bisub.qa import check, report


@pytest.mark.parametrize('seed', range(700))
def test_default_wrap_fragments_satisfy_their_own_language_limit(seed):
    rng = random.Random(0x160001 + seed)
    heavy = rng.choice(['中', '𠀀', '\U000323b0', 'カ', '한', '！'])
    light = rng.choice(['a', 'é', '😀', '\u0301', '\u200d'])
    text = heavy * rng.randrange(19, 22) + light * rng.randrange(50, 110)
    result = wrap_line(text)
    assert ''.join(result) == text
    # Independent weight and majority oracle, not line_limit/reading_units.
    for line in result:
        h = line.count(heavy)
        l = len(line) - h
        assert h + l / 2 <= (18 if h > l else 21)
    assert not any(i.code == 'line_length' for i in check(
        [Cue(1, 0, 100000, result)]))
    # A custom threshold is literal and keeps the former 21-unit first cut.
    explicit = wrap_line(text, 22)
    assert ''.join(explicit) == text
    assert sum(1 if c == heavy else .5 for c in explicit[0]) == 22


@pytest.mark.parametrize('seed', range(900))
def test_merge_ties_nested_intervals_and_translation_invariance(seed):
    rng = random.Random(0x160002 + seed)
    def track(prefix):
        return [Cue(90 + i, start, start + rng.randrange(1, 40), [f'{prefix}{i}'])
                for i, start in enumerate(rng.randrange(30) for _ in range(8))]
    primary, secondary = track('p'), track('s')
    before = deepcopy((primary, secondary))
    swap, drop = bool(seed & 1), bool(seed & 2)
    remaining = list(sorted(enumerate(secondary), key=lambda pair: pair[1].start_ms))
    expected = []
    for cue in sorted(primary, key=lambda c: c.start_ms):
        overlaps = [min(cue.end_ms, s.end_ms) - max(cue.start_ms, s.start_ms)
                    for _, s in remaining]
        best = max(overlaps, default=0)
        if best > 0:
            _, other = remaining.pop(overlaps.index(best))
            lines = other.lines + cue.lines if swap else cue.lines + other.lines
            expected.append(Cue(0, cue.start_ms, cue.end_ms, lines))
        elif not drop:
            expected.append(deepcopy(cue))
    if not drop:
        expected.extend(deepcopy(c) for _, c in remaining)
    expected.sort(key=lambda c: c.start_ms)
    for i, cue in enumerate(expected, 1):
        cue.index = i
    result = merge(primary, secondary, swap, drop)
    assert result == expected
    delta = rng.randrange(10**8, 10**10)
    moved = [[Cue(c.index, c.start_ms + delta, c.end_ms + delta, c.lines[:])
              for c in track] for track in (primary, secondary)]
    shifted = merge(*moved, swap=swap, drop_unmatched=drop)
    assert [(c.start_ms - delta, c.end_ms - delta, c.lines) for c in shifted] == [
        (c.start_ms, c.end_ms, c.lines) for c in result]
    for cue in result:
        cue.lines.clear()
    assert (primary, secondary) == before


@pytest.mark.parametrize('seed', range(900))
def test_ass_bad_schema_does_not_poison_later_valid_schema(seed):
    rng = random.Random(0x160003 + seed)
    malformed = rng.choice(['Start, End, Text, Text', 'Start, , End, Text',
                            'End, Text', 'Start, End, Style'])
    fields = ['Start', 'End', 'Name', 'Layer']
    rng.shuffle(fields)
    fields.append('Text')
    payload = f'  中😀e\u0301\u2028,{seed},' + r'{\b1}first\Nsecond\h  '
    mapping = dict(Start='0:01:02.34', End='0:01:04.56', Name='', Layer='0', Text=payload)
    bad_count = rng.randrange(1, 7)
    source = '[Events]\nFormat: ' + malformed + '\n'
    source += 'Dialogue: 0:00:01.00,0:00:02.00,ignored\n' * bad_count
    source += 'Format: ' + ', '.join(fields) + '\nDialogue: ' + ','.join(mapping[k] for k in fields)
    newline = ('\n', '\r\n', '\r')[seed % 3]
    parsed = parse_ass(source.replace('\n', newline))
    assert parsed.skipped_count == bad_count
    assert parsed.cues == [Cue(1, 62340, 64560, [f'  中😀e\u0301\u2028,{seed},first', 'second   '])]


@pytest.mark.parametrize('seed', range(910))
def test_offset_rounding_matches_integer_half_even_under_hostile_decimal_context(seed):
    rng = random.Random(0x160004 + seed)
    numerator = rng.randrange(10**16)
    places = rng.randrange(1, 20)
    unit = rng.choice(['s', 'ms', ''])
    sign = rng.choice([-1, 1])
    denominator = 10 ** places
    whole, fraction = divmod(numerator, denominator)
    source = ('-' if sign < 0 else '+') + f'{whole}.{fraction:0{places}d}' + unit
    scaled = numerator * (1 if unit == 'ms' else 1000)
    quotient, remainder = divmod(scaled, denominator)
    expected = quotient + (2 * remainder > denominator or
                           (2 * remainder == denominator and quotient % 2 == 1))
    with localcontext() as context:
        context.prec = rng.randrange(1, 5)
        context.Emax = 5
        context.Emin = -5
        assert offset_ms(source) == sign * expected


@pytest.mark.parametrize('seed', range(900))
def test_qa_overlap_matches_pairwise_oracle_across_nested_and_touching_cues(seed):
    rng = random.Random(0x160005 + seed)
    cues = [Cue(i, start, start + rng.randrange(1, 15), ['字😀'])
            for i, start in enumerate(rng.randrange(50) for _ in range(20))]
    saved = deepcopy(cues)
    ordered = sorted(cues, key=lambda c: c.start_ms)
    expected = {c.index for i, c in enumerate(ordered)
                if any(p.end_ms > c.start_ms for p in ordered[:i])}
    issues = check(cues, min_duration_ms=0, max_duration_ms=1000, max_cps=10000)
    assert {i.cue_index for i in issues if i.code == 'overlap'} == expected
    assert {i.code for i in issues} <= {'overlap'}
    assert report(issues)['errors'] == len(expected)
    assert cues == saved
