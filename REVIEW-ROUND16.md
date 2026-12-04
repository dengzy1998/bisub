# Round 16 adversarial review — item 287

Date: 2026-12-01. Baseline: `117a94e`, 14,341 passing tests.

## Findings fixed

1. **Mixed-language wrapping could violate its own default line limit.**
   A line beginning with 19–21 CJK characters followed by enough Latin characters
   selects the overall 21-unit mixed-text limit. Its first fragment can become
   CJK-heavy while still containing more than 18 units, so QA immediately warns
   about `split` output. `wrap_line` now rewraps only fragments exceeding their
   own limit. Rewrapping uses 18 units and terminates without another oversized
   fragment. Custom limits and already-CJK-heavy inputs retain their path.
   Reproduced against baseline by the first generated fragment-limit test.
2. **Offset parsing inherited external Decimal exponent limits.**
   With `localcontext().Emax = 5`, parsing `+740256556841.1189ms` raised
   `decimal.Overflow`; short precision and small Emin could also affect arithmetic.
   `offset_ms` now constructs the exact scaled Decimal tuple without arithmetic,
   preserving the existing finite-range gate and half-even integer rounding.
   The baseline failed offset case 1 under the hostile context.

Changes are localized to `src/bisub/operations.py` and `src/bisub/cli.py`.
No public callable signatures, dataclass fields, dependency declarations, or
CLI options changed. No network installation or dependency update was made.

## Regression expansion

**14,341 → 18,651 tests (+4,310, +30.05%).** All existing tests retained.

| New independently checked contract | Cases |
| --- | ---: |
| Mixed-language fragments: Unicode weights, own-language limit, custom limit | 700 |
| Greedy merge: exhaustive pairing oracle, ties, nested spans, translation, ownership | 900 |
| ASS: malformed schema rejection followed by valid shuffled-schema recovery | 900 |
| Signed decimal offsets: integer half-even oracle under hostile Decimal context | 910 |
| Nested/touching overlaps: pairwise oracle, JSON accounting, input ownership | 900 |

Deterministic seeds are in `tests/test_round16.py`; Unicode cases include CJK
extensions, kana, hangul, fullwidth punctuation, combining marks, emoji, joiners
and literal Unicode separators. These are parameterized contract cases, not
claims of exhaustive Unicode coverage. Baseline red receipts and final suite
outputs were inspected locally; the final validation receipt records the result.

Run from this project directory with its own venv:

```sh
.venv/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp-round16-final"
```

## README, API, dependency and performance checks

README language now describes per-fragment limits and Decimal-context independence;
its test count and review link match this round. `tools/verify_readme.py` executes
the shell/Python usage examples offline. This checkout's venv has no installed
`bisub` console script, so validation supplies an ignored local launcher and an
absolute `PYTHONPATH=src`; this is source-checkout verification, not a wheel test.
See `tools/round16-readme.json` for actual example counts.

`tools/round16_checks.py audit` compares public source declarations with HEAD,
including signatures and dataclass fields, and checks installed metadata and
`pip check`. The dependency check is offline: it does not establish current
upstream releases/advisories. Only Python 3.12 and the installed dependency set
were exercised; minimum-version and isolated packaging matrices were not run.
See `tools/round16-audit.json`.

Fresh timings, cProfile samples and separate tracemalloc measurements are in
`tools/round16-benchmark.json`, generated with the existing benchmark helper.
They are descriptive on a shared RAM-constrained VM; native allocations and
CPU isolation are outside scope. The original CJK-heavy wrapping path is retained;
fragment correction makes at most one additional 18-unit wrapping pass.

## Validation and publication

Final full suite: **18,651 passed in 29.20s**, zero failures/errors/skips.
README usage validation passed (16 shell examples, one Python example, seven
command-help checks). Whitespace checks passed. See the round-16 receipts.
The offline secret scan covers every tracked/unignored candidate file plus all
reachable historical Git blobs; it records identifiers rather than secret values.
Pattern scanning cannot prove absence of every possible secret.

Only the already-public existing origin is eligible for a push, and only after
all three final suites and scans are clean. If another repository cannot complete
its gates, no bisub push is attempted. No submissions, deployments or spending.

## Actual session outcome

The final candidate/history scan was clean (135 reachable baseline blobs).
`git add` then failed creating `.git/index.lock` with `Read-only file system`;
`git commit` was not reached. No push was attempted. All bisub production/test
edits remain in its working tree. The sibling repositories are also read-only,
so their proposed tests/docs and md2gzh's proposed fix are stored under
`round16-handoff/`, with separate unchanged-baseline and combined receipts.
Their original working trees and HEADs remain unchanged. Final scan receipts
include those handoff candidates too. No write-protection workaround was used.
