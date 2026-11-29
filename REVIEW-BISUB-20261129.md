# Multilingual edge cases and release compatibility — backlog 161

Reviewed 2026-11-29 UTC. This is a focused maintenance round covering encoding,
empty segments, malformed structures, unusual timestamps, non-Latin text, and
repeatable output. No submissions or deployments are part of this work.

## Baseline and results

The request cited round 10 and 3,251 tests. The actual clean checkout was
`d08b34b` on `main`, with round 11 already included. Its full suite passed:
**4,318 passed in 26.93s**. That checkout is the before/after baseline.

This round adds **83 regression cases** and six checked-in fixtures.
Against unchanged production code, those cases produced **12 failed, 71 passed**.
After correction, the focused suite passed **83/83**. The full suite passed
**4,401 tests in 35.45s**, with no failures, errors, skips, or deselections.
The requested minimum of 25 new cases and 3,276 total passes is exceeded.
Timings describe this host and are not performance benchmarks.

## Before/after compatibility

| Area | Before | After |
| --- | --- | --- |
| ASS duplicate Format fields | A dictionary silently overwrote earlier values; duplicate Text discarded subtitle text, and duplicate Start/End changed timings. | Dialogue under a duplicate schema is skipped and counted as malformed. A following valid Format restores normal parsing. |
| ASS empty Format names | Empty column names were accepted, hiding malformed schemas. | Empty names are rejected for subsequent Dialogue records. Start, End, and Text remain required. |
| Empty ASS container identification | An `[Events]` substring in a comment, title, or unrelated line could be accepted as an empty file. | An actual Events section line is required, with case and surrounding whitespace tolerated as by the parser. |
| Empty WebVTT with leading whitespace | The parser accepted the header, but the file reader rejected the empty container. | Reader and parser agree on the header after structural whitespace normalization. |
| Repeated BOM-only SRT | The parser accepted the empty input, but the reader could reject it after decoding removed only the first BOM. | Reader and parser agree that leading BOMs alone are empty input. |
| Supported encodings | UTF-8, UTF-8 BOM, GB18030, and Big5, with the documented heuristic for ambiguous legacy bytes. | Same encodings and heuristic. Four real byte fixtures crossed with LF, CRLF, and CR produce identical UTF-8 output. |
| Timing, text, and output | Millisecond SRT/VTT; ASS centisecond truncation; literal non-Latin text; stable greedy merge ties. | Unchanged, with additional boundary, malformed-record, overlap, and byte-output checks. |

Malformed ASS schemas intentionally change behavior: corrupted records that were
previously accepted can now be skipped. A file containing only such records
fails through the existing no-valid-cues error; a mixed file retains valid cues
and emits the existing malformed-block warning. This avoids silently producing
incorrect dialogue or times. No attempt is made to guess duplicate-field intent.
Valid custom Format layouts retain their existing behavior.

All **43 public function-signature and annotated-model-field contracts** match
`d08b34b`, including defaults and return annotations. Public exports, package
version, dependencies, CLI options, merge/fix semantics, and encoding-selection
rules were not changed. Empty-container normalization runs only when parsing
returns no cues, avoiding another normalization pass for ordinary valid files.

## Regression coverage

`tests/test_maintenance161.py` adds:

- 12 file/encoding/newline cases using real UTF-8, UTF-8 BOM, GB18030, and Big5
  fixtures, with byte-for-byte BOM-free LF UTF-8 output comparisons.
- 24 exact writer/reader round trips: Arabic, Hebrew with a direction marker,
  Devanagari, Thai, Japanese, Korean, combining accents and emoji with a joiner,
  and supplementary-plane Chinese, across SRT, WebVTT, and ASS.
- Six empty/whitespace cue cases retained for QA and removed only by fix.
- 16 unusual timestamp outcomes: zero duration, millisecond precision,
  leading-zero hour fields, the six-digit-hour maximum, invalid minute/hour
  ranges, Arabic-Indic timestamp digits, and excess fractional precision.
- A mixed WebVTT fixture with metadata, an empty cue, a malformed timestamp,
  non-Latin identifiers/text, ignored settings, and an overlap; exact parsing,
  skipped count, QA errors, and repaired cues are asserted.
- Six ASS schema cases plus a duplicate-field/recovery fixture, five false
  section-marker cases, and three empty-container consistency cases.
- Four truncated/unsupported encoding samples and an end-to-end decoding failure
  that preserves an existing output file.
- A stable equal-overlap multilingual merge and idempotent fix check that also
  checks input independence.
- Three real CLI output formats, each compared across three distinct
  `PYTHONHASHSEED` processes, including stdout bytes, stderr warning bytes,
  LF/no-BOM guarantees, and parsed text.

Fixtures are under `tests/fixtures/maintenance161/`. The tests preserve the
existing code-point reading-unit model; they do not introduce grapheme-cluster
wrapping, normalization, translation, or automatic UTF-16/UTF-32 support.
The unsupported-encoding tests cover explicit samples, not universal detection
of all unsupported or ambiguous byte strings.

## README and installed-package verification

The checkout built and installed successfully offline as a wheel using
`--no-index --no-deps --no-build-isolation` into a project-local prefix. This
container's test environment lacks setuptools; the build used the already
available system build tools via `PYTHONPATH=/usr/lib/python3/dist-packages`.
No package download or dependency update was required. `pip check` passed.

`tools/verify_readme.py` extracts and executes the trusted README usage examples
against the installed package, in a temporary directory below its project-local
work directory. Results: **16 shell usage examples, one Python API example,
and seven command-help checks passed**. This includes both shell pipelines,
negative shifts, strict JSON QA, all conversion/merge/fix/split commands, and
both actual OpenCC examples. It validates exit status, stderr, JSON structure,
output encoding, reparsing, selected exact results, and output hashes.
Installation/network instructions and the pytest command are excluded from the
helper and checked separately by the offline build/install and full suite.
No claim is made about downloading the published package from PyPI.

The README's stale 3,251-case comment now records 4,401. It also documents ASS
schema validation and links this report and the runnable example verifier.

## Reproduction and release gates

Use a Python environment with the checkout installed, pytest, and optional
OpenCC (the README's test extra). From the project root:

```sh
mkdir -p "$PWD/.pytest-tmp-maintenance161"
python -m pytest -q tests/test_maintenance161.py --basetemp="$PWD/.pytest-tmp-maintenance161/focused"
python -m pytest -q --basetemp="$PWD/.pytest-tmp-maintenance161/full"
python tools/verify_readme.py --workdir="$PWD/.pytest-tmp-maintenance161/readme"
python -m pip check
git diff --check
```

The recorded suite runs used `../.venv-tools/bin/python`. Every pytest invocation
used an explicit workspace-local basetemp; none used the read-only mounted tmp
directory or pytest's default temporary directory. Validation used Python 3.12.3;
other supported interpreter versions were not available in this round.

`tools/maintenance161-validation.json` records the counts and checks. Detailed
before/after/full logs, build/install output, README output hashes, API comparison,
and scan/push evidence are retained locally under the ignored
`.pytest-tmp-maintenance161/` directory.

The secret scan uses the existing reviewed offline credential-pattern and
high-entropy rules against **all reachable Git blobs and all nonignored tracked
or untracked candidate files**. Findings must be empty before committing and
again before pushing. No new scan exclusions or allowlist entries were added.
This is an offline secret scan, not live credential verification or an online
dependency vulnerability audit. `git diff --check` must also pass.

Only the existing public origin `https://github.com/dengzy1998/bisub.git` on
`main` is eligible under the standing authorization. After the local gates pass,
a single normal push is permitted. A proxy/network failure leaves the verified
commit local without repeated attempts or proxy bypass. The actual push outcome
is recorded in the local result file and completion message.


### Publication outcome in this sandbox

All pre-commit gates passed, including the candidate/history secret scan. Git
staging then failed with `Unable to create .git/index.lock: Read-only file
system`: this session mounts the repository's Git metadata read-only. No commit
was created, no committed-history re-scan was applicable, and **no push was
attempted**. The verified changes remain in the working tree. No alternate Git
directory, permission workaround, or repeated publication attempt was used.
After recording this limitation, the final candidate/history scan and
`git diff --check` passed again.
