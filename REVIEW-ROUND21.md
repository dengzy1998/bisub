# Round 21 adversarial review

Reviewed 2026-12-04. Scope: subtitle parsers/writers, transformations, CLI
boundaries, Unicode handling, project metadata and dependency declarations.
`tests/test_round21.py` adds **16,301** seeded cases, taking the working-tree
suite from **54,335 to 70,636** (+30.00%). The cases exercise SRT/VTT round
trips for supplementary and combining characters, timestamp range edges,
malformed ASS brace overrides and UTF-8 BOM decoding. The inputs and assertions
are generated from fixed independent seeds; they are repeatable fuzz samples,
not exhaustive proofs.

## Findings

- **LOW — The previous setuptools note overstated exposure.** The setuptools
  advisory [GHSA-h35f-9h28-mq5c](https://github.com/advisories/GHSA-h35f-9h28-mq5c)
  fixes Unicode-normalization mismatches in `MANIFEST.in` exclusion rules at
  83.0.0. Python 3.9's compatible build line is older, but this repository has
  no `MANIFEST.in` and no exclusion rules to bypass. Evidence: `pyproject.toml`
  build markers and absence of `MANIFEST.in`. **Resolved in documentation:**
  `BUILD-LOG.md` now records the scope accurately; Python 3.9 support is
  retained. No vulnerable exclusion path was found in this project.
- **INFO — Dependency resolution is not lock-pinned.** `pyproject.toml`
  declares package-name version ranges, and no requirements lock, constraints
  lock or hash lockfile is present. That is normal for this installable
  library, but a fresh environment may resolve different transitive versions.
  No remote/VCS dependency source or dynamic runtime download is declared.
  No lockfile change was warranted.
- **No production defect reproduced.** The adversarial test additions and
  review of `src/bisub` did not reveal a data-loss, Unicode, parser recovery,
  timestamp-boundary, or unexpected-exception defect. No speculative code fix
  was made.

## Dependency review

The runtime has no required third-party dependency; optional conversion uses
`opencc-python-reimplemented>=0.1.7`, and tests use `pytest>=7`. The installed
OpenCC version is 0.1.7. Targeted primary advisory checks confirmed the known
setuptools exclusion advisory does not match this repository's build manifest
usage. The check is not a complete continuously refreshed vulnerability
inventory. There are no lockfiles, pinned transitive versions, or dependency
hashes. Package RECORD and `pip check` evidence is recorded by
`tools/round21-audit.json`; it reflects local metadata and does not establish
independent package provenance.

## Fixes applied

The checkout retains the earlier uncommitted round-16 fixes for exact offset scaling under custom Decimal contexts and mixed-language wrapping; those changes and their regressions are described in `REVIEW-ROUND16.md` and `REVIEW-ROUND17.md`.

## Validation

The added tests passed: **54,335 passed**. The full suite passed **70,636 passed, 0 failed** in 252.93s using
`./.venv/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp/round21-full-rerun"`; the complete output and exit marker are in `tools/round21-full.log`. An offline secret scan of changed worktree files found no matches; checked patterns and
file coverage are recorded in `tools/round21-secret-scan.json`. The scan does
not cover repository history. No dependency was installed.
