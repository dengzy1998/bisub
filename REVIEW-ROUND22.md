# Round 22 adversarial review

Reviewed 2026-12-04. Scope: parser grammar and recovery, timestamp conversion,
arbitrary Unicode payloads, byte decoding, package metadata, and dependency
provenance. `tests/test_round22.py` adds **21,191** deterministic seeded cases,
from **70,636 to 91,827** (+30.00%). The fixed-seed inputs are repeatable
fuzz samples, not exhaustive proofs.

## Findings

- No reproducible production defect was found. Timestamp expectations use
  independent integer arithmetic; parser tests exercise malformed cues,
  newline encodings, and Unicode payloads. No speculative runtime change was
  warranted.
- Dependency resolution is not lock-pinned. `pyproject.toml` declares no
  required runtime dependency; OpenCC and pytest are optional extras. There are
  no lock, constraints, or hash files, direct URL dependencies, or runtime
  downloads. Local installed package metadata is not proof of provenance.
- The dependency review included current upstream advisories for the companion
  projects' dependencies. The installed optional OpenCC is 0.1.7; no matching
  Python-package advisory was found in the targeted search. This is not a
  complete vulnerability inventory.

## Fixes applied

Added seeded regression coverage for timestamp parsing, malformed cue
recovery, Unicode payload preservation, and UTF-8 decoding. No runtime fix was
needed.

## Validation

The full suite passed **91,827 passed, 0 failed** in 625.50s using this
project's `.venv` and
`--basetemp="$PWD/.pytest-tmp/round22/full-final"`. The output is recorded in
`.pytest-tmp/round22/full-final.log`. An offline scan of the three changed
round-22 files found no private-key, cloud-key, GitHub/service-token, JWT,
credential-assignment, bearer-token, or credentialed-URL patterns. It did not
scan history or the separate `round16-handoff/` directory.
