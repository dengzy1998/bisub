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

Fresh AST comparisons against round 7 found no public function/method signature
or annotated model field changes (33 public functions/methods, 10 fields).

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

## Final checks — resume 3 (2026-11-28 UTC)

Verified the existing round-8 commit and clean working tree before making this
documentation follow-up. A fresh full suite passed: **1,887 passed in
48.39s**, with no failures, errors or skips. The existing round-8 commit contains the
test expansion reported above.

Fresh-lens checks of the generated fuzz cases, Unicode boundaries, public API
contracts and saved performance profiles found no further correctness fix.
Dependency versions still match the audit above; `pip check` passed. The saved
round-8 profiles were inspected rather than rerun; the advisory review above
was not a new online vulnerability scan during this resumption.

Verification used an explicit `--basetemp` on the workspace disk, never the
system `/tmp`. The preferred `~/workspace/xingchi-burn/tmp` is outside this
session's writable sandbox, so the permitted sibling workspace path was used:

```sh
../.venv-tools/bin/python -m pytest -q \
  --basetemp=/home/hatch/workspace/opensource-prebuild/build-notes/round8-resume3-tmp/bisub
```

The parent directory must exist before pytest starts. Initial fixture setup
errors from a missing parent were corrected before the successful full run.

A fresh wheel built offline using host setuptools 68.1.2 and wheel 0.42.0;
packaged imports and `python -m bisub --help` passed outside the source tree.
The shared test environment has no setuptools, so the build exposed the host
build packages without downloading dependencies. Offline credential-pattern
and entropy scans cover candidate source files and reachable local Git blobs;
no candidates were found. This is a scoped offline scan, not a guarantee that
all possible secrets or vulnerabilities are detectable.

The shared workspace `build-notes/oss-round8-resume3-summary.json` records
final commit hashes, scan evidence, and exact publication outcomes. Publication
is gated on green suites and a clean final scan; a failed push leaves the local
commits intact and receives no further retry in this resumption.
