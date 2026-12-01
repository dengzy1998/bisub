# Round 15 review — backlog 277, resume #2

## Verified state and findings

Verified round-14 baseline `14b1a1a` and retained all
surviving tests, README edits and evidence. Fresh full-suite execution included
both existing tests and `tests/test_round15.py` before this resume's changes.

No production defect was reproduced. The surviving tests already correct the earlier
QA expectation at seeds 184, 392 and 492: a 21-unit CJK-heavy line uses the
18-unit default, so `line_length` is expected. The production threshold rule
was retained. This resume preserved the surviving test file without rewriting
it. The new README text clarifies the same Python API behavior and ASS precision.

The earlier README review links targeted a missing file; this report completes
those links. Receipt invocation labels now identify the project venv actually
used. Production source, dependency declarations and public exports are byte
identical to round 14. No dependency installation or update was made.

## Tests and fresh fuzzing

**10,941 → 14,341 tests**, **+3,400 (31.08%)**.
Fresh result: `14341 passed in 79.27s (0:01:19)`. Zero failures, errors or skips. The surviving
round-15 cases count toward this expansion; no duplicate test file was created.

| Independent round-15 coverage | Cases |
| --- | ---: |
| Shift integer oracle and ownership | 500 |
| Stable fix oracle and idempotence | 500 |
| ASS/SRT/VTT scalar conversion chains | 500 |
| Malformed block recovery across newline styles | 500 |
| Unicode wrapping and contiguous segmentation | 500 |
| QA strict thresholds and report accounting | 500 |
| Extreme timestamp hours and copy ownership | 400 |

Fresh resume probes: mutated_subtitle_containers_all_readers: 5,000.
No unexpected exceptions or invariant failures. Fixed seed base `0x152277`;
font cases use generated local fixtures with byte replacement and truncation.
Unicode cases include supplementary/new CJK, combining marks, emoji, bidi and
joiner controls, private use, noncharacters and Unicode separators. Allowed
resource-limit rejections are distinguished from unexpected exceptions.
Results: [fresh probes](tools/round15-resume-probes.json).
The workspace harness is `.round15-evidence/resume_review.py`.

Run from this repository root with its own installed test environment:

```sh
./.venv/bin/python -m pytest -q
```

No source or test edits followed the green suite, so that run remains the final
code/test verification. See [validation](tools/round15-validation.json) for the
measured summary, baseline, source and test hashes.

## API and local dependency review

The AST comparison against round 14 retained **46
public classes, callables and annotated fields**, including signatures and
defaults. No additions, removals or signature changes. Byte identity of the
production tree additionally covers constants and exports. `pip check` passed
in the project venv. Installed runtime dependency versions satisfy declarations:
fontTools 4.69.1, Brotli 1.2.1, Markdown 3.11.4 and optional OpenCC 0.1.7 where
applicable. Retained the declared dependency floors: no reproduced local conflict
or dependency defect justified an update. Network installs and upstream freshness
checks were outside the local-only scope; this is not a current advisory audit.
Only Python 3.12.3 and installed dependencies were exercised; Python 3.9/minimum
version matrices and isolated package builds were not run. The pip version
difference from round 14 reflects project versus shared venv metadata.
See [audit](tools/round15-audit.json).

## Performance review

Fresh benchmark execution uses warmup, three unprofiled samples, a separate
cProfile run and a separate tracemalloc run. No machine-specific time assertions.
Measurements are not CPU-isolated and Python peaks exclude native allocations.
Reproduce with `./.venv/bin/python tools/benchmark.py`.

| Workload | Size | Median seconds | Python peak MiB |
| --- | ---: | ---: | ---: |
| SRT parse | 10,000 | 0.4221 | 4.711 |
| sparse merge | 10,000 | 0.1904 | 5.075 |
| SRT parse | 20,000 | 0.7233 | 9.456 |
| sparse merge | 20,000 | 0.4844 | 11.078 |
| long word wrap | 100,000 | 1.1935 | 6.678 |
| long word wrap | 200,000 | 1.2819 | 13.375 |

SRT timestamp parsing, cue copying/merge and weighted wrapping dominate their respective profiles. Doubling cue count doubles parse allocations approximately; wrapping uses a linear scan. The dense-overlap guard also passed. No reproducible performance defect was established.
See [profiles](tools/round15-benchmark.json).

## README, secret scan and commit gates

Executed 16 shell usage examples and
1 Python example(s) with local generated fixtures and
the project venv. Installation and pytest blocks were excluded from the usage
helper; the complete suite was run separately. Counts, defaults, limits and API
descriptions were checked against source. See [README checks](tools/round15-readme.json).

Final secret-scan scope is every tracked and unignored candidate file plus all
reachable historical Git blobs, using offline credential/key patterns with
redacted locations only. See [scan receipt](tools/round15-secret-scan.json).
Pattern scanning cannot prove absence of every possible secret. Commits require
all three green suites, a clean scan and `git diff --check`. One push attempt
per existing origin follows the local commit. Actual commit hashes and push
outcomes are recorded in the workspace handoff, without repeated egress retries.
No deploys, submissions or network installs.
