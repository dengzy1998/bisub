# Adversarial review — round 11 (backlog 150)

Reviewed 2026-11-28 UTC, resume #2. Fuzzing round 8, Unicode edge cases
round 7, API stability round 7, performance profiling round 7, dependency
updates audit round 6. Work and scratch writes were performed inside this project.

## Findings and review chains

The inherited session left a partial CLI duration change. Re-review confirmed the original
float parser rejected documented zero duration limits and lost precision beside
half-millisecond ties. The partial Decimal fix still multiplied in the ambient
Decimal context and could raise an uncaught decimal.Overflow on extreme
exponents. Fresh CLI JSON regressions reproduced **41 failures / 42 passes**
before correction. Conversion now shifts the Decimal tuple exactly, preserving
half-even rounding independently of caller precision. Tiny exponents safely
round to zero; huge finite exponents fail through the normal friendly error
boundary. No Decimal context settings are changed globally.

A first complete green run had 4,318 passes; the merge probes were then
strengthened from determinism-only checks to a separate simple O(n*m) greedy
oracle, and the complete suite was rerun. Parser/resource/output safety paths
were inspected with the existing security suite. No additional production
finding was reproduced. README duration semantics now match the CLI.

## Tests and reproduction

Round-10 baseline: **3,251 passed**. Final full suite: **4,318 passed in
40.39s**; **1,067 added (+32.82%)**, no failures,
errors or skips. The 1,067 new cases include 280 seeded malformed parser inputs, 240 Unicode
reading-unit boundaries, 220 split/shift invariants, 220 merge/reference comparisons,
10 named-callable checks, 10 duration inputs, zero-limit and rounding checks,
80 end-to-end near-tie CLI/context cases and three extreme-exponent cases.

```sh
mkdir -p "$PWD/.pytest-tmp-round11"
../.venv-tools/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp-round11/final"
```

The parent directory must exist. Full and focused logs, including reproduced
failures, are retained under the ignored project-local `.pytest-tmp-round11/`.
`tools/round11-validation.json` records counts and gates; tests use deterministic
seeds and structural/independent oracles rather than wall-time assertions.

## API stability and dependency audit

AST comparison against `c044ea4` confirmed
**43 unchanged public signatures and annotated fields**,
including defaults and return annotations. Existing public exports, fresh
wheel imports outside the source tree and CLI help passed. No required
dependency or public signature was changed. See `tools/round11-audit.json`
and `tools/round11-package.json`.

The installed shared environment has fontTools 4.69.1,
Brotli 1.2.1, Markdown 3.11.4,
OpenCC 0.1.7 and pytest 9.2.0.
`pip check` passed. Declared requirements/floors and the earlier local advisory
evidence were reviewed; no update was justified by available local evidence.
Fresh official PyPI release/vulnerability and GitHub advisory requests were
attempted and blocked (`Operation not permitted`). **Current upstream release
and advisory status remains unverified.** This is a local compatibility audit,
not a completed online vulnerability audit.

## Performance profiling

Fresh evidence: `tools/round11-benchmark.json`. Each workload has one warmup,
three unprofiled samples, a separate cProfile run and a separate tracemalloc run.
Python peaks exclude native allocations. Shared-host timings are descriptive.

| Workload | Size | Median seconds | Python peak MiB |
| --- | ---: | ---: | ---: |
| SRT parse | 10,000 | 0.3859 | 4.711 |
| sparse merge | 10,000 | 0.2030 | 5.075 |
| SRT parse | 20,000 | 0.6672 | 9.456 |
| sparse merge | 20,000 | 0.5880 | 11.078 |
| long word wrap | 100,000 | 1.0007 | 6.678 |
| long word wrap | 200,000 | 2.4039 | 13.375 |

Parsing, sparse matching and long Unicode word wrapping were measured at two
sizes. Profiles still concentrate in timestamp parsing, reading weights and
merge setup; allocation growth remains bounded for these workloads. The
existing dense-overlap work-limit assertion also passed. No performance rewrite
was justified by this run.

## Publication gates

The final full suite, offline wheel build/import/CLI smoke tests, `pip check`,
API comparison and `git diff --check` passed. Candidate files and all reachable
Git blobs are scanned with the existing reviewed credential-pattern and entropy
rules before committing, then scanned again after the commit. Gate/push evidence
is stored in `.pytest-tmp-round11/secret-scan-*.json` and
`.pytest-tmp-round11/result.json` (local ignored files).

Only the existing `https://github.com/dengzy1998/bisub.git` origin on `main`
is eligible, using the user's already-public repository authorization. Live
visibility lookup was attempted but blocked. No repository creation or visibility
change occurs. A normal push is attempted only after every local gate passes;
network failure leaves the verified commit local. No force push or proxy bypass.
