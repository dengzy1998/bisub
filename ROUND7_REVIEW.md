# Adversarial review — round 7

Scope: fresh seeded fuzzing, Unicode boundaries, public API stability,
performance profiling, and a dependency update audit.

## Checkpoint

Starting suite: **1,079 passed** using the shared `.venv-tools` pytest.

## Coverage and API stability

Added 358 generated tests for Unicode SRT/VTT/ASS round trips, randomized merge
ordering and input preservation, wrapped-text order and width, and hour-field
boundaries. The full suite passes: **1,437 passed**, a **33.2%** increase over
round 6. Public function and method argument signatures were compared against
the round-6 tree: all **43** definitions match.

## Dependency review

bisub has no required runtime dependencies. The optional OpenCC installation
is 0.1.7 and satisfies the declared `>=0.1.7` minimum; pytest 9.2.0 passes the
suite and `pip check` reports no broken requirements. No dependency update was
needed. The current PyPI release pages were checked on 2026-11-28 for
[fontTools](https://pypi.org/project/fonttools/),
[Brotli](https://pypi.org/project/brotli/),
[Python-Markdown](https://pypi.org/project/Markdown/), and
[OpenCC Python reimplementation](https://pypi.org/project/opencc-python-reimplemented/).
Their installed versions are recorded in the cnfont/md2gzh review files.

## Performance profile

`tools/round7-benchmark.json` records three unprofiled timings after warmup,
separate cProfile output and a separate tracemalloc peak on Python 3.12.3.
These samples are descriptive and VM load varies. Peak values are Python
allocations, not process memory.

| Workload | Input size | Median seconds | Python peak MiB |
| --- | ---: | ---: | ---: |
| SRT parse | 10,000 cues | 0.2193 | 4.711 |
| sparse merge | 10,000 cues | 0.1375 | 5.075 |
| SRT parse | 20,000 cues | 0.6904 | 9.456 |
| sparse merge | 20,000 cues | 0.3811 | 11.078 |
| long word wrap | 100,000 chars | 0.5830 | 6.678 |
| long word wrap | 200,000 chars | 1.4864 | 13.375 |

Profiling attributes most parse time to timestamp validation and regular
expression matching; sparse merge spends most time copying cue dataclasses.
For long-line wrapping, repeated reading-unit calculation and character
weighting dominate. The measured workloads show near-linear scaling; no
additional optimization was justified in this review.

## Final checks

The scanner covered the working trees and all locally stored Git objects for
the three projects with no candidates. The complete suite was rerun after the
code, tests and documentation changes. A wheel built with the installed host
setuptools 68.1.2 installed into an isolated target and passed packaged import
and CLI-help smoke checks. The shared pytest environment has no setuptools, so
wheel builds used the host Python without downloading dependencies.

`pip check` passed in the shared `.venv-tools` environment. All three projects
passed the final suites, offline secret scan, wheel build, and packaged CLI
smoke check before the push retry.
