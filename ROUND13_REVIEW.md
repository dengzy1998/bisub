# Adversarial review — round 13

Reviewed 2026-11-30 from the round-12 checkout. The fresh pass concentrated on
bounded file reads, subtitle parser round trips, invalid timing isolation,
Unicode payloads and public API compatibility.

## Finding and fix

`read_bytes` passed the full 16 MiB allowance to `read()` even when the source
was tiny. This can reserve a large temporary buffer for small inputs. It now
reads in chunks no larger than 64 KiB, preserving the input-size check if a
file grows after the initial metadata check. The returned bytes and accepted
input limit are unchanged.

The regression probe wraps real file handles and checks both exact content and
every requested read size across 600 generated files. Another 1,800 generated
checks cover SRT/VTT round trips, malformed timestamp isolation, timestamp
formatting and text-stream UTF-8 byte limits.

## Tests and compatibility

Round-12 baseline: **5,941 passed**. Round 13 adds **2,400 cases**; final suite
passed: **8,341 tests (+40.40%)**, with no failures, errors or skips.

```sh
mkdir -p "$PWD/.pytest-tmp-round13/full"
.venv/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp-round13/full"
```

The AST compatibility check against `31d174f` found all **43** public
signatures and annotated fields unchanged. `pip check` passed in the project
venv. Installed versions match the observed current PyPI releases. The audit
also checked current advisories for pytest, fontTools, Brotli and Markdown;
the installed versions meet the fixed-version boundaries. The OpenCC
maintainer page lists no published advisories. Evidence and the direct PyPI
API network limitation are recorded in
[tools/round13-audit.json](tools/round13-audit.json).

## Performance and local gates

Fresh profiles and descriptive timings are saved in
[tools/round13-benchmark.json](tools/round13-benchmark.json). Timings have no
machine-specific pass threshold; Python peaks exclude native allocations.

| Workload | Size | Median seconds | Python peak MiB |
| --- | ---: | ---: | ---: |
| SRT parse | 10,000 | 0.5142 | 4.711 |
| sparse merge | 10,000 | 0.2984 | 5.075 |
| SRT parse | 20,000 | 1.1163 | 9.456 |
| sparse merge | 20,000 | 0.4091 | 11.078 |
| long word wrap | 100,000 | 1.0657 | 6.678 |
| long word wrap | 200,000 | 2.5801 | 13.375 |

Full suite, `git diff --check`, and offline secret scans of candidates and
reachable history passed. No push, publication, deployment or submission was
performed.
