# Build log

## Round 14 — backlog 255, resume #3

- Full suite: **8,341 → 10,941 passed** (+31.17%), zero failures/errors/skips.
- Fresh review, fixes, test coverage, profiles, README checks and limitations:
  [REVIEW-ROUND14.md](REVIEW-ROUND14.md).
- Inherited round-13 source/tests/evidence retained; signatures unchanged and `pip check` clean.
- Publication: failed. Final secret scan covers candidate trees and reachable history.

## 2026-11-30 — backlog item 239, OSS trio round 13

- Fixed an oversized single-read allocation in `safeio.read_bytes`; reads are
  capped at 64 KiB and retain the post-stat growth/size guard.
- Added 2,400 generated regression cases (+40.40% over round 12); the full
  project-venv suite passed **8,341 tests**. Details are in
  [ROUND13_REVIEW.md](ROUND13_REVIEW.md).
- Public API signatures are unchanged; `pip check` passed. Installed versions
  match observed current PyPI releases and reviewed advisory fixes; direct PyPI
  API access was blocked.
- Performance profiles, offline audit evidence, and the review are in
  `tools/round13-*` and [ROUND13_REVIEW.md](ROUND13_REVIEW.md).
- Offline candidate and reachable-history secret scans were clean.
- Work remains local; no push, publication, deployment, or submission.

## 2026-11-27 — backlog item 54, OSS trio round 5

Resumed and retained the previous session's partial work; reviewed the diffs,
README/API behavior, dependency evidence, profiles and large-input benchmarks.

- Full suite: **561 → 758 passed** (+35.1%), no skips/xfails.
- Command from repo root: `../.venv-tools/bin/python -m pytest -q`.
- Fixes: Preserve final-cue whitespace and literal Unicode/control separators; add a seeded independent greedy-merge oracle.
- Public function argument signatures match round 4. Local wheel build,
  packaged API smoke check and CLI help pass. bisub's wheel was rechecked after
  the resumed separator fix; the other saved packaging checks remain applicable.
- Current installed dependency metadata and `pip check` were rechecked offline;
  no dependency update or network install. Python 3.9/3.10 and minimum-version
  dependency installation remain unverified.
- Repeatable timings, profiles, Python peaks and guard probes are documented in
  [ROUND5_REVIEW.md](ROUND5_REVIEW.md) and
  [tools/round5-benchmark.json](tools/round5-benchmark.json).
- Publication gate: every full suite green and offline secret scan clean for
  candidates and all reachable historical Git blobs. Push attempts target only
  this project's already-public origin. Session summary records actual outcomes;
  this log does not assert a successful remote push. No submissions or deploys.


## 2026-12-01 — round 15, backlog 277, resume #2

- Verified and preserved surviving round-15 files; fresh full suite: **14,341 passed**
  (10,941 baseline, +3,400, +31.08%). Production source unchanged.
- Completed fresh malformed-input/Unicode probes, API and local dependency
  review, large-input profiles and README usage verification. No reproduced
  production defect; documentation and evidence corrections are described in
  [REVIEW-ROUND15.md](REVIEW-ROUND15.md).
- Commit gates: all three suites green, clean candidate-tree/history secret scan
  and whitespace checks. One push attempt per existing origin; actual outcomes
  recorded in the session handoff. No deployments, submissions or installs.

## 2026-12-03 — round 19

- Preserved explicit U+2028/U+2029 breaks in wrapped cue text; regression
  tests confirmed the separators were lost only when the automatic wrapping
  path crossed them.
- Full suite: **32,151 → 41,796 passed** (+30.00%); 9,645 deterministic
  malformed-input, Unicode, timestamp, and operation cases.
- Raised the setuptools build floor with Python-version markers. Python 3.9
  remains supported at its latest compatible setuptools line; the outstanding
  upstream Py3.9/macOS normalization advisory is recorded in
  [REVIEW-ROUND19.md](REVIEW-ROUND19.md).
- Fresh README testing instructions and basetemp path use `.pytest-tmp/round19`.

## 2026-12-04 — round 20

- Fresh-lens review: Independent exhaustive-overlap and shift/clamp oracles, malformed timestamps with recovery, shuffled ASS schemas, strict random-byte decoding, explicit Unicode breaks and subnormal CPS segmentation.
- No new production defect reproduced; added 12,539 cases, for a target full
  suite of **54,335** (+30.00%). Actual results are recorded in
  `tools/round20-validation.json` and [REVIEW-ROUND20.md](REVIEW-ROUND20.md).
- Rechecked installed package consistency/integrity and targeted official OSV
  advisories; direct OSV query-batch access was blocked. Existing Python 3.9
  build-backend advisory and lack of artifact pinning remain disclosed.
- Final scans, isolated bisub candidate checks and publication outcomes are
  recorded separately; item 299 remains untouched.
- Verified full working-tree result: **54335 passed in 459.66s (0:07:39)**, exit status 0.
