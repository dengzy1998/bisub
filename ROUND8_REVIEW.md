# Adversarial review — round 8

Scope: seeded merge and split differential checks, Unicode reading-unit
boundaries, WebVTT parsing, API stability, performance, and dependency review.

## Findings fixed

WebVTT comment detection used Unicode-aware `\s` after `NOTE`. That consumed
valid cue identifiers such as `NOTE identifier` (NBSP), although the WebVTT
comment delimiter is an ASCII space or tab. Comment detection now recognizes
only those delimiters. Regression tests cover ten Unicode whitespace
characters across five generated identifiers.

The reading-unit table covered CJK through Extension I. Unicode 17 added
Extension J at U+323B0–U+3347F, and those ideographs were incorrectly counted
as half units. They now count as full CJK units in CPS, wrapping, and QA.

## Coverage and compatibility

Starting suite: **1,437 passed**. Added **450** tests (31.3% growth); final suite:
**1,887 passed**. The generated merge oracle checks best-overlap pairing,
stable tie order, unmatched cues, swap/drop behavior and input preservation.
Split tests check text order, line budgets and exact span partitioning.

AST comparisons against round 7 found no public function/method signature or
annotated model field changes (43 functions, 10 fields).

## Dependency review

Installed pytest 9.2.0, OpenCC 0.1.7, fontTools 4.69.1, Brotli 1.2.1, and
Python-Markdown 3.11.4 satisfy declared requirements; `pip check` is clean.
Release and advisory pages were reviewed on 2026-11-28. bisub has no required
runtime dependency and OpenCC remains optional. No dependency change was
indicated.

## Performance

`tools/round8-benchmark.json` records three timings after warmup, separate
cProfile summaries and tracemalloc peaks. Results are descriptive and host
load varies; Python allocation peaks exclude process/native memory.

| Workload | Size | Median seconds | Python peak MiB |
| --- | ---: | ---: | ---: |
| SRT parse | 10,000 cues | 0.8970 | 4.711 |
| sparse merge | 10,000 cues | 0.6926 | 5.075 |
| SRT parse | 20,000 cues | 3.4923 | 9.456 |
| sparse merge | 20,000 cues | 0.3709 | 11.078 |
| long word wrap | 100,000 chars | 0.7212 | 6.678 |
| long word wrap | 200,000 chars | 2.7703 | 13.375 |

Timestamp validation and regular-expression matching remain the largest parse
costs. Long-word wrapping remains dominated by character weighting. Samples
vary substantially with host load; no optimization was justified.

## Final checks

The complete suite, API comparison, offline credential scan, packaging smoke
checks and final working-tree verification are recorded by the round-8 build
session. Publication status is reported separately and is not implied here.
