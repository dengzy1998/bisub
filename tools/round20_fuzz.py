"""Replay 20,000 deterministic malformed inputs; run with PYTHONPATH=src."""
import hashlib
import json
from pathlib import Path
import random
from bisub.formats import parse_srt, parse_vtt, parse_ass
READERS = (parse_srt, parse_vtt, parse_ass)

def main():
    rng = random.Random(20)
    tokens = ('<', '>', '<![', ']]>', '<!--', '-->', '&', ';', '[', ']', '\x00', '\ud800', '\u2028', '中', '\n', '"', "'", 'script', 'style', '/', '=', 'p')
    expected_errors = 0
    for index in range(20000):
        source = ''.join(rng.choice(tokens) for _ in range(rng.randrange(1, 60)))
        for reader in READERS:
            try:
                reader(source)
            except (ValueError, UnicodeError):
                expected_errors += 1
            except Exception as exc:
                # Report seed/index and exception class without echoing input.
                raise RuntimeError(f'fuzz input {index}: {reader.__name__}: {type(exc).__name__}') from exc
    print(json.dumps({'seed': 20, 'inputs': 20000,
        'readers': [reader.__module__ + '.' + reader.__name__ for reader in READERS],
        'expected_rejections': expected_errors, 'unexpected_exceptions': 0,
        'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=2))


if __name__ == '__main__':
    main()
