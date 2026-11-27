# Build log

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
