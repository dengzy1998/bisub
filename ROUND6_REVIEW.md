# Adversarial review — round 6

Backlog item 78; 2026-11-28. Scope: fuzz and Unicode edge cases, API stability,
and large-input performance.

## Findings fixed

The timed-line matcher required two or more hour digits even though the public
timestamp parser accepts one-digit hours. SRT/WebVTT timed lines now accept an
optional one-to-six-digit hour field.

ASS parsing previously stripped each complete line and used `splitlines()`.
That removed leading/trailing dialogue payload whitespace and treated Unicode
line separators inside dialogue as record boundaries. The parser now normalizes
CRLF and CR as container newlines, splits only on LF, and keeps dialogue payload
whitespace and literal Unicode separators. Round-6 regression coverage includes
these cases alongside Unicode reading-unit boundaries.

## Validation and API stability

Round-5 baseline: **758**. Round-6 full suite: **1,079 passed** (**42.3%**
growth), using the shared `.venv-tools` pytest environment. Public callable
signatures were compared and remain unchanged. The wheel build and packaged
import/CLI help smoke checks passed. The worker-reported secret scan found no
findings.

## Performance evidence

Two successful benchmark batches are recorded in the session log. Each median
is from three unprofiled timings after warmup; cProfile and tracemalloc were run
separately. VM load caused substantial timing variation, so both batches are
shown. Python peaks are tracemalloc results, not total process memory.

| Workload | Input size | Batch A median (s) | Batch B median (s) | Python peak (MiB) |
| --- | ---: | ---: | ---: | ---: |
| SRT parse | 10,000 | 1.1981 | 0.3149 | 4.711 |
| sparse merge | 10,000 | 0.3056 | 0.4218 | 5.075 |
| SRT parse | 20,000 | 0.7315 | 1.3759 | 9.456 |
| sparse merge | 20,000 | 1.3139 | 2.2977 | 11.078 |
| long word wrap | 100,000 | 1.6291 | 1.1801 | 6.678 |
| long word wrap | 200,000 | 3.7138 | 2.8019 | 13.375 |

The captured log reports these medians and peaks but does not include
function-level cProfile summaries; no call-count or hotspot conclusion is
claimed here.
