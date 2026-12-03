# Round 18 adversarial review — 2026-12-03, item 338

## Findings and scope

No new production defect reproduced; no production code changed in this round.
Reviewed timestamp/container parsing, sweep ordering, zero/negative spans, wrapping, Decimal parsing, CLI inference and atomic IO. New checks compose conversion with in-place writes, strict QA with JSON output, and merge with timing translation. No additional defect reproduced. The inherited round-16 CLI/wrapping fixes are unchanged; item 299 was not applied or committed.

Reviewed implementation boundaries: `src/bisub/safeio.py:67; src/bisub/cli.py:148; src/bisub/operations.py:116`. These are reviewed locations,
not claims of new fixes. Regression cases live in `tests/test_round18.py`.

Read round-17 review, BUILD-LOG and README in full, inspected Git status/diffs and
source, and independently re-ran the actual working-tree baseline. The initial
HEAD/status and SHA-256 hashes are in `tools/round18-initial-state.json`.
Round-16 handoff files were not edited. Validation concerns the current checkout,
which includes uncommitted prerequisites, rather than a clean HEAD checkout.

## Added coverage

| Contract | Added cases |
| --- | ---: |
| CLI format conversion and in-place replacement | 1,500 |
| JSON QA thresholds and strict exit status | 1,500 |
| Short binary/text reads at exact UTF-8 budgets | 1,500 |
| Atomic chmod/replace failures with hardlinks and all ordinary modes | 1,500 |
| Merge/shift commutation and result ownership | 1,500 |

All 7,500 added cases use bounded deterministic inputs. Expected outcomes
include exact payloads, externally observable file contents/permissions/inodes,
reopened font cmap coverage, exit statuses and independently parsed HTML.
Unlike round 17's predominantly isolated fuzz probes, these exercise compositions,
resource rejection and fault propagation through real entry points.

The first test draft incorrectly reopened files after removing read permissions.
The fault probes were corrected to assert retained modes before restoring read
access for content inspection; targeted reproductions pass. This was a test
oracle error, not a production fix. `.round18-tmp/new-draft.log` records that obsolete
diagnostic draft and is not validation evidence for the final source.

## Validation

Baseline: **24,651 passed**; exact independent run is in
`tools/round18-baseline.log`. Final full-suite result: **32151 passed in 295.21s (0:04:55)** (+30.42%; 7,500 added).

From the project root, after creating the basetemp parent:

```sh
mkdir -p .round18-tmp
.venv/bin/python -m pytest -q --basetemp="$PWD/.round18-tmp/full" > tools/round18-full.log 2>&1
```

Final run logs, source/test hashes and verification details are recorded in
`tools/round18-validation.json`. Temporary test data stays in `.round18-tmp/`.

## API and dependency review

`tools/round18-audit.json` records unchanged public signatures/annotated fields
relative to HEAD, satisfied installed runtime requirements, a successful
`pip check`, and matching hashes for every installed hashed RECORD entry examined.
Production source hashes also match the initial working-tree snapshot.

No dependency declarations or runtime loading paths changed. Requirements and
setuptools build floors remain unpinned. Installed RECORD checks are relative to
local metadata; no independent provenance, live advisory freshness, minimum-version
matrix, dependency installation, lockfile or isolated build was verified.

## Fresh large-input profiles

`tools/round18-benchmark.json` includes three unprofiled timing samples, their
median, a separate cProfile run and a separate tracemalloc peak for each workload.
Timing reflects shared-host load and is descriptive; there are no speed assertions.
Peak figures cover Python allocations, excluding native codec memory. cnfont's
benchmark covers collection; real font round trips run in the new CLI tests.

| Workload | Input size | Median seconds | Python peak bytes |
| --- | ---: | ---: | ---: |
| SRT parse | 10,000 | 0.589 | 4,939,812 |
| sparse merge | 10,000 | 0.211 | 5,322,036 |
| SRT parse | 20,000 | 1.005 | 9,915,436 |
| sparse merge | 20,000 | 0.678 | 11,616,148 |
| long word wrap | 100,000 | 0.903 | 7,001,906 |
| long word wrap | 200,000 | 2.308 | 14,024,978 |

## Documentation and publication

README testing counts and BUILD-LOG are updated from successful final logs.
Offline README usage checks use synthetic assets and source-checkout CLI wrappers;
no installation or external service is involved. The final candidate-file and
reachable-history credential scan uses inherited redacted patterns. Pattern
scanning cannot prove the absence of every secret.

Commit scope: only new round-18 review/tests/evidence and the round-18 scratch
ignore rule. Inherited round-16 and round-17 work, including README/BUILD-LOG
changes, stays uncommitted. The separate round-16 gate is not performed.

The proposed commit's complete source/test tree was independently exported from
HEAD with the round-18 tests added: **21841 passed in 117.20s (0:01:57)**.
This is 14,341 committed baseline cases plus 7,500 new cases; the full working
tree remains 32,151 cases. `tools/round18-commit-validation.json` records the
source/test hashes and `tools/round18-commit-tree.log` records that full run.
Actual commit/push outcomes are recorded in `../ROUND18-COMPLETION.md`. Nothing deployed or submitted.
