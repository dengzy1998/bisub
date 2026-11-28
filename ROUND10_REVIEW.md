# Adversarial review — round 10 (backlog 141)

Reviewed 2026-11-28 UTC. Fuzzing round 7, Unicode edge cases round 6,
API stability round 6, performance profiling round 6, dependency audit round 5.

## Findings and review chains

Decimal CLI offsets passed through binary float before rounding, losing whole milliseconds above 2^53 and misrounding values immediately beside half-millisecond boundaries. The original code failed 100 generated large-offset regressions. Offset parsing now uses exact Decimal arithmetic in a local context sized to the input; the existing finite-range gate and half-even rounding convention remain intact.

After the first fix, re-review strengthened the near-tie oracle: perturbations now deliberately oppose half-even tie rounding, so float conversion cannot accidentally satisfy the expectation. Four end-to-end CLI regressions verify the actual emitted cue timings. Generated split/shift/parser probes and the full suite passed. The first full run had 43 fixture setup errors because the new basetemp parent did not yet exist; the parent was created, the failed infrastructure log preserved, and the entire suite rerun.

## Tests and reproduction

Baseline: **2,487 passed**. Added **764** collected cases
(**30.72%** growth). Final full suite: **3,251 passed in
18.70s**, with no failures, errors or skips.

764 added cases cover 200 large signed offsets, 160 exact near-half offsets, 160 Unicode multiline split partitions, 120 shift-composition oracles, 120 malformed timestamp recovery cases and four CLI output regressions. Unicode includes supplementary CJK, emoji, combining marks, joiners, NBSP and literal Unicode line separators.

From the project root, using the shared tools environment:

```sh
mkdir -p "$PWD/.pytest-tmp-round10"
../.venv-tools/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp-round10/full"
```

The parent directory must exist before pytest creates its basetemp. All test
scratch data and packaging scratch files stay inside this project. Logs,
including any earlier red/infrastructure runs, remain in workspace `build-notes`.

## API stability and dependency audit

An AST comparison against `56cafc9` confirms
**43 unchanged public function/method signatures and annotated fields**,
including argument defaults and return annotations. Public imports and module
CLI help were also checked from a freshly built offline wheel outside the source
tree. No public signature or required dependency was changed.

Installed fontTools 4.69.1, Brotli 1.2.1, Markdown 3.11.4, OpenCC 0.1.7 and
pytest 9.2.0 were inventoried; `pip check` passed. Declared floors and the prior
local advisory evidence were reviewed. Fresh official PyPI release/vulnerability
and GitHub upstream-advisory API requests were attempted but denied by the
sandbox (`Operation not permitted`). No dependency update was justified by local
evidence. **Current upstream releases and advisories could not be refreshed.**
This is a local compatibility audit, not a successful online vulnerability scan.

## Performance profiling

Fresh measurements: [tools/round10-benchmark.json](tools/round10-benchmark.json).
Every workload has a warmup, three unprofiled timings, a separate cProfile run
and a separate tracemalloc run. Python allocation peaks exclude native memory;
shared-host timings are descriptive and carry no wall-time pass threshold.

| Workload | Size | Median seconds | Python peak MiB |
| --- | ---: | ---: | ---: |
| SRT parse | 10,000 | 0.3026 | 4.711 |
| sparse merge | 10,000 | 0.1210 | 5.075 |
| SRT parse | 20,000 | 0.6811 | 9.456 |
| sparse merge | 20,000 | 0.4993 | 11.078 |
| long word wrap | 100,000 | 0.9231 | 6.678 |
| long word wrap | 200,000 | 1.1995 | 13.375 |

Timestamp parsing and per-character reading weights remain the main costs. Sparse merge, parsing and long-line wrapping retain bounded allocation growth; noisy timing ratios do not justify a performance rewrite. Dense-overlap work-limit behavior remains checked by the benchmark.

## Publication gates and evidence

`git diff --check`, offline wheel creation/import/CLI checks, and the full suite
passed. Before publication, scan candidate files and all reachable Git blobs
with the reviewed credential-pattern and entropy rules, then scan the final
commit. Only the existing `https://github.com/dengzy1998/bisub.git` origin on
`main` is eligible. No repository visibility change is requested.

One ordinary push is attempted after the green suite and clean secret scan.
An unreachable egress proxy leaves commits local without retry or force push.
The actual result and final commit are recorded in workspace
`build-notes/bisub-round10-push.json` and `oss-round10-summary.json`.
