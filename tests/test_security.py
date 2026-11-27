"""Adversarial parser, complexity, encoding and filesystem regressions."""
import io
import os
import random
from pathlib import Path

import pytest

from bisub.cli import main
from bisub.formats import parse_ass, parse_srt, parse_vtt, timestamp_ms
from bisub.io import read_text, write_text
from bisub.model import Cue
from bisub.operations import merge, wrap_line
from bisub.safeio import MAX_INPUT_BYTES, atomic_write, read_bytes, read_stream


@pytest.mark.parametrize('value', [
    '-1:00:00.00', '0:-1:00.00', '0:00:-1.00', '0:00:00.-1',
    '0:60:00.00', '0:00:60.00', '0:0:0.00', '0:00:00.0',
    '0:00:00.0000', '0:00:00', '', '::', 'nan', 'inf',
    '9999999:00:00.000', '９９:00:00.000', '00:٠٠:00.000',
    '+1:00:00.00', '0:00:00. 1', '0:00:00.1e',
])
def test_malformed_timestamps_are_rejected(value):
    with pytest.raises(ValueError, match='invalid timestamp'):
        timestamp_ms(value)


@pytest.mark.parametrize('label', ['²', '①', '١٢', '９９', '9' * 5000, '0' * 5000, '-1', 'label', 'Ⅻ', '𝟚'])
@pytest.mark.parametrize('reader', [parse_srt, parse_vtt])
def test_hostile_cue_identifiers_do_not_abort_later_cues(label, reader):
    result = reader(label + '\n00:00:00,000 --> 00:00:01,000\nfirst\n\n2\n00:00:01,000 --> 00:00:02,000\nnext')
    assert [c.lines for c in result.cues] == [['first'], ['next']]
    assert result.cues[0].index == 1


@pytest.mark.parametrize('stamp', ['-1:00:00.00', '0:00:-1.00', '0:00:00.-1', '9999999:00:00.00', '0:60:00.00'])
def test_ass_bad_timestamp_skipped_without_losing_next_dialogue(stamp):
    result = parse_ass('[Events]\nDialogue: 0,' + stamp + ',1:00:00.00,Default,,0,0,0,,bad\nDialogue: 0,0:00:00.00,0:00:01.00,Default,,0,0,0,,good')
    assert result.skipped_count == 1
    assert [c.lines for c in result.cues] == [['good']]


@pytest.mark.parametrize('suffix', ['srt', 'vtt', 'ass'])
def test_large_file_is_rejected_before_decoding(tmp_path, suffix):
    path = tmp_path / ('large.' + suffix)
    with path.open('wb') as stream:
        stream.truncate(MAX_INPUT_BYTES + 1)
    with pytest.raises(ValueError, match='size limit'):
        read_text(str(path))


@pytest.mark.parametrize('data', [b'abcd', 'abcd', '中文'])
def test_stream_limit_checks_bytes_and_characters(data):
    stream = io.BytesIO(data) if isinstance(data, bytes) else io.StringIO(data)
    with pytest.raises(ValueError, match='size limit'):
        read_stream(stream, limit=3)


@pytest.mark.parametrize('data', [b'abc', 'abc', '中'])
def test_stream_exact_limit_is_allowed(data):
    stream = io.BytesIO(data) if isinstance(data, bytes) else io.StringIO(data)
    assert read_stream(stream, limit=3) == data


@pytest.mark.parametrize('dangling', [False, True])
def test_output_symlink_never_modifies_referent(tmp_path, dangling):
    target, link = tmp_path / 'victim', tmp_path / 'out'
    if not dangling:
        target.write_bytes(b'original')
    link.symlink_to(target)
    with pytest.raises(ValueError, match='symlink'):
        write_text(str(link), 'replacement')
    assert link.is_symlink()
    assert not target.exists() if dangling else target.read_bytes() == b'original'


def test_output_hardlink_does_not_modify_other_name(tmp_path):
    target, output = tmp_path / 'victim', tmp_path / 'out'
    target.write_text('original')
    os.link(target, output)
    write_text(str(output), 'replacement')
    assert target.read_text() == 'original'
    assert output.read_text() == 'replacement'


def test_replace_failure_preserves_output_and_cleans_temporary_file(tmp_path, monkeypatch):
    output = tmp_path / 'out'
    output.write_text('original')
    def fail(*args):
        raise OSError('replace failure')
    monkeypatch.setattr('bisub.safeio.os.replace', fail)
    with pytest.raises(OSError, match='replace failure'):
        atomic_write(output, 'new')
    assert output.read_text() == 'original'
    assert list(tmp_path.iterdir()) == [output]


def test_encoding_failure_does_not_truncate_existing_output(tmp_path):
    output = tmp_path / 'out'
    output.write_text('original')
    with pytest.raises(UnicodeError):
        atomic_write(output, '\ud800')
    assert output.read_text() == 'original'


@pytest.mark.parametrize('direction', ['input', 'output'])
def test_named_pipe_rejected_without_blocking(tmp_path, direction):
    path = tmp_path / 'pipe'
    os.mkfifo(path)
    with pytest.raises(ValueError, match='regular file'):
        (read_bytes(path) if direction == 'input' else atomic_write(path, 'text'))


@pytest.mark.parametrize('flag', ['--min-duration', '--max-duration'])
def test_duration_scale_overflow_is_friendly(tmp_path, capsys, flag):
    path = tmp_path / 'in.srt'
    path.write_text('1\n00:00:00,000 --> 00:00:01,000\nx')
    assert main(['check', str(path), flag, '1e308']) == 1
    assert 'Traceback' not in capsys.readouterr().err


@pytest.mark.parametrize('text,limit', [('x' * 100000, 21), ('中文' * 15000, 18), ('word ' * 10000, 10), ('  x  ' * 5000, 5)])
def test_long_lines_wrap_without_losing_visible_text(text, limit):
    result = wrap_line(text, limit)
    assert ''.join(''.join(result).split()) == ''.join(text.split())
    assert len(result) > 100


@pytest.mark.parametrize('seed', range(16))
def test_sweep_merge_matches_reference_greedy_semantics(seed):
    rng = random.Random(seed)
    def cues():
        return [Cue(i, start, start + rng.randrange(0, 30), [str(i)]) for i, start in enumerate(rng.choices(range(100), k=30))]
    primary, secondary = cues(), cues()
    remaining = sorted(enumerate(secondary), key=lambda x: (x[1].start_ms, x[0]))
    expected = []
    for cue in sorted(primary, key=lambda c: c.start_ms):
        overlaps = [max(0, min(cue.end_ms, c.end_ms) - max(cue.start_ms, c.start_ms)) for _, c in remaining]
        if max(overlaps, default=0):
            other = remaining.pop(overlaps.index(max(overlaps)))[1]
            expected.append((cue.start_ms, cue.end_ms, cue.lines + other.lines))
        else:
            expected.append((cue.start_ms, cue.end_ms, cue.lines))
    expected.extend((c.start_ms, c.end_ms, c.lines) for _, c in remaining)
    expected.sort(key=lambda c: c[0])
    assert [(c.start_ms, c.end_ms, c.lines) for c in merge(primary, secondary)] == expected


def test_large_disjoint_merge_keeps_every_cue():
    a = [Cue(i, i * 20, i * 20 + 5, ['a']) for i in range(10000)]
    b = [Cue(i, i * 20 + 10, i * 20 + 15, ['b']) for i in range(10000)]
    assert len(merge(a, b)) == 20000


def test_adversarial_overlap_budget_fails_explicitly():
    cues = [Cue(i, 0, 100, ['x']) for i in range(2100)]
    with pytest.raises(ValueError, match='work limit'):
        merge(cues, cues)


@pytest.mark.parametrize('text', ['{' * 100000, '{a}' * 20000, 'before{\\b1}after{unclosed'])
def test_ass_override_scanning_is_linear_and_preserves_unclosed_text(text):
    result = parse_ass('[Events]\nDialogue: 0,0:00:00.00,0:00:01.00,Default,,0,0,0,,' + text)
    assert len(result.cues) == 1
    if text.startswith('before'):
        assert result.cues[0].lines == ['beforeafter{unclosed']
    elif text.endswith('}'):
        assert result.cues[0].lines == ['']
    else:
        assert result.cues[0].lines == [text]


@pytest.mark.parametrize('reader', [parse_srt, parse_vtt, parse_ass])
def test_api_readers_apply_size_limit_before_parsing(monkeypatch, reader):
    monkeypatch.setattr('bisub.formats.MAX_INPUT_BYTES', 10)
    with pytest.raises(ValueError, match='size limit'):
        reader('中' * 4)


@pytest.mark.parametrize('seed', range(71))
def test_seeded_malformed_subtitle_inputs_never_escape_parser_boundary(seed):
    from bisub.formats import parse_ass
    rng = random.Random(seed)
    alphabet = '0123456789:,.-<>[]{}\\Nn\t\r\n中あ한😀\u0301\u200d'
    text = ''.join(rng.choice(alphabet) for _ in range(rng.randrange(0, 500)))
    for reader in (parse_srt, parse_vtt, parse_ass):
        result = reader(text)
        assert result.skipped_count >= 0
        assert all(cue.start_ms >= 0 and cue.end_ms >= cue.start_ms for cue in result.cues)


@pytest.mark.parametrize('ass,vtt', [(False, False), (True, False), (False, True)])
def test_timestamp_writers_enforce_reader_range(ass, vtt):
    from bisub.formats import MAX_TIMESTAMP_MS, format_timestamp
    assert format_timestamp(MAX_TIMESTAMP_MS, ass=ass, vtt=vtt).startswith('999999:59:59')
    with pytest.raises(ValueError, match='six-digit hour'):
        format_timestamp(MAX_TIMESTAMP_MS + 1, ass=ass, vtt=vtt)


def test_huge_shift_does_not_overwrite_existing_output(tmp_path):
    source, output = tmp_path / 'in.srt', tmp_path / 'out.srt'
    source.write_text('1\n00:00:00,000 --> 00:00:01,000\nx')
    output.write_text('original')
    assert main(['shift', str(source), '--by', '9' * 100 + 's', '-o', str(output)]) == 1
    assert output.read_text() == 'original'
