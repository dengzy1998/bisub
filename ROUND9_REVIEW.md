# Adversarial review — round 9 (item 126)

Reviewed 2026-11-28 UTC. This advances fuzzing to round 6, Unicode edge-case
review to round 5, API-stability review to round 5, performance profiling to
round 5, and dependency-update auditing to round 4.

## Findings

Two reproduced defects were fixed. Bounded stdin used one read and silently
truncated legal short reads. It now reads through EOF in at most 64 KiB chunks,
charging cumulative UTF-8 bytes before accepting more data. Empty binary/text
streams retain their respective return types. QA used -1 as a sentinel for
previous cue end time, causing false overlap issues before any earlier cue
existed for negative timestamps. An explicit empty state fixes that while
retaining invalid-timing errors and genuine overlaps.

## Test expansion

Starting suite: **1,887 passed**. Added **600** collected tests
(**31.80%** growth). Final full suite: **2,487 passed in
29.30s**, with no failures, errors or skips.

600 deterministic cases cover short binary/text streams and cumulative byte
limits, negative-time QA with an independent overlap expectation, ASS override
and escape processing, an exhaustive merge oracle with nonmonotone endpoints,
and SRT/VTT/ASS round trips over minute/hour boundaries.

All pytest runs explicitly used an absolute workspace-local basetemp inside
this project; the read-only xingchi-burn temporary mount and the system default
were never used. Reproduce from the project root:

```sh
../.venv-tools/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp-round9/full"
```

## API stability

AST comparisons against the round-8 commit found **43 unchanged public
function/method signatures and annotated fields**, including defaults and
return annotations. No required dependency or public signature was changed.
The shared workspace evidence is `build-notes/oss-round9-api-dependency-audit.json`.

## Dependency-update audit

Installed fontTools 4.69.1, Brotli 1.2.1, Markdown 3.11.4, OpenCC 0.1.7 and
pytest 9.2.0 remain compatible with the declared floors. `pip check` passed.
Existing minimum-version decisions and prior advisory findings were inspected.
Fresh official PyPI release/vulnerability and GitHub upstream-advisory API
requests were attempted but blocked by the sandbox (`Operation not permitted`).
No update was justified by available local evidence. **Current release and
advisory status could not be independently refreshed**; this is not a new
successful online vulnerability audit.

## Performance profiling

Fresh results are recorded in [tools/round9-benchmark.json](tools/round9-benchmark.json).
Each workload has a warmup, three unprofiled timings, a separate cProfile
summary and a separate tracemalloc run. Python peaks exclude native memory.
Timing varies with shared host load; no wall-time assertions are imposed.

| Workload | Size | Median seconds | Python peak MiB |
| --- | ---: | ---: | ---: |
| SRT parse | 10,000 | 0.4050 | 4.711 |
| sparse merge | 10,000 | 0.5992 | 5.075 |
| SRT parse | 20,000 | 1.8035 | 9.456 |
| sparse merge | 20,000 | 1.0183 | 11.078 |
| long word wrap | 100,000 | 2.4074 | 6.678 |
| long word wrap | 200,000 | 3.8089 | 13.375 |

Timestamp parsing and character weighting remain major costs. Sparse merge and wrapping retain bounded work. Allocation peaks roughly double with workload size; timing noise does not establish a scaling regression.

## Packaging and publication gates

Fresh offline wheels and out-of-source packaged imports/module CLI help were
checked. Offline credential-pattern and entropy scanning covers candidate files
and all reachable local Git blobs, including commits waiting for publication.
A clean scoped scan is required alongside all three green suites before a push.

Only the exact existing `dengzy1998/bisub` origin on main is eligible. These
are the already-public repositories identified by the task; the sandbox also
blocked independent GitHub visibility refresh. No repository creation or
visibility change is part of this review. One push attempt per project is
reserved and recorded before execution; failure leaves commits local with no
retry. Exact output and final hashes are retained in the shared workspace's
`build-notes/oss-round9-summary.json` and per-project push records.
