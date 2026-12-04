# bisub

**Two subtitle files in, one perfect bilingual file out — 中英双语字幕，一条命令对齐合并。**

A zero-config Python command-line toolkit for bilingual subtitle creators: align
Chinese and English, convert formats, repair timings, and check delivery quality.
Python 3.9+; no runtime dependencies. OpenCC is optional for Chinese conversion.

## Why

- Stop copying Chinese and English lines between subtitle editors: merge by time overlap.
- Ship clean files: repair legacy encodings, remove overlaps, and catch readability issues.
- Keep your workflow portable: use SRT, WebVTT, or ASS with files and shell pipelines.

## Install

```sh
pip install bisub
```

From a source checkout:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

For Simplified/Traditional Chinese conversion:

```sh
pip install 'bisub[zhconv]'
```

## Quickstart

Merge Chinese and English, with Chinese lines first:

```sh
bisub merge zh.srt en.srt -o bilingual.srt
```

Each primary cue, in chronological order, selects the unused secondary cue with
the greatest positive time overlap. Ties choose the earlier secondary cue (then
its original input order). A paired cue retains primary start/end times. This is
a deterministic one-to-one alignment; it does not translate, synchronize drift,
or combine several secondary cues into a single primary cue. Unmatched cues from
both files are kept in time order. Use `--drop-unmatched` to keep only pairs or
`--swap` to put English first:

```sh
bisub merge zh.srt en.srt --swap --drop-unmatched -o english-first.srt
```

Convert between SRT, WebVTT, and ASS using file extensions:

```sh
bisub convert input.srt output.vtt
bisub convert input.ass output.srt
```

Shift cues forward or backward; times clamp to zero, and cues ending before zero
are dropped. Decimal offsets are rounded exactly to integer milliseconds,
using half-even rounding at an exact half millisecond. The Python offset parser
also remains exact under custom Decimal precision and exponent limits:

```sh
bisub shift input.srt --by 1.5s -o delayed.srt
bisub shift input.srt --by -300ms -o earlier.srt
```

Wrap long lines and segment cues exceeding 20 reading units per second:

```sh
bisub split input.srt -o readable.srt
bisub split input.srt --max-cps 18 --max-line 16 -o compact.srt
```

Segments receive duration proportional to reading units, with integer-millisecond
boundaries and no lost time. Wrapping prefers word boundaries and breaks long
words when needed. Splitting preserves text order and the entire original span:
**it cannot reduce aggregate CPS without adding time or removing text**. The CPS
limit triggers segmentation; it does not promise a lower resulting CPS. Use
`check` afterward to see any remaining delivery issues.

Repair encoding and cue structure, sort by start, drop empty cues, clamp each
previous end to the next start when they overlap, and renumber:

```sh
bisub fix legacy.srt -o fixed.srt
```

Input encoding is detected as UTF-8 (including BOM), GB18030, or Big5. When both
legacy encodings are valid, a common-character heuristic selects one (ties prefer
GB18030); ambiguous bytes cannot always be identified perfectly. Output is
always UTF-8 without BOM and uses LF newlines. Input files are only overwritten
if explicitly selected as the output path.

Check delivery quality, as a human-readable report or machine-readable JSON:

```sh
bisub check input.srt
bisub check input.srt --json --strict
bisub check input.srt --max-cps 24 --max-line 20 --min-duration .6 --max-duration 8
```

Empty cues, overlaps, and invalid timing are **errors**. Reading speed above 25
units/s, excessive line length, durations below 0.5 seconds, and durations above
7 seconds are **warnings**. Threshold comparisons are strict: equality passes.
Nested overlaps are detected as well as adjacent ones. Exit status is 1 for
errors, or for warnings with `--strict`; warnings alone otherwise return 0.
JSON contains `errors`, `warnings`, and `issues`; each issue has `cue_index`,
`code`, `severity`, and `message`. Issue codes are `empty`, `overlap`,
`invalid_timing`, `cps`, `line_length`, `duration_short`, and `duration_long`.

Convert only cue text between Chinese variants (OpenCC is loaded only here):

```sh
bisub zhconv input.srt --to tw -o traditional.srt
bisub zhconv traditional.srt --to cn -o simplified.srt
```

Targets: `tw` (Taiwan Traditional), `hk` (Hong Kong Traditional), `cn` or `s`
(Simplified), and `t` (Traditional). Timings are unchanged, subject to the output
format's timestamp precision. This is text conversion, not translation. Missing
OpenCC produces an install hint and exit status 1.

Transformations write to stdout by default. Use `-` for stdin/stdout and an
explicit format where an extension is unavailable:

```sh
bisub convert - - --from srt --to vtt < input.srt > output.vtt
bisub shift - --input-format vtt --by -300ms < input.vtt > shifted.vtt
```

Streams default to SRT for input; stdout defaults to the input format. File
extensions determine file output formats. `--input-format` (alias `--from`) and
`--output-format` override inference; `convert` also accepts `--to` for output
format. Merge accepts `--secondary-format` for its second input, and at most one
merge input can be stdin. Run `bisub --help`, `bisub COMMAND --help`, or
`python -m bisub --help` for details. Usage errors exit 2; runtime errors exit 1
with a short `bisub:` message on stderr. Reports and subtitle output use stdout;
malformed-block warnings use stderr.

## Reading-speed model

Reading units are consistent across CPS, wrapping, proportional splitting, and
line QA:

- CJK ideographs, including supplementary-plane extensions and compatibility
  ideographs, full-width punctuation, Japanese kana, and Korean hangul count
  **1.0** per character.
- All other non-whitespace characters (including Latin letters, digits, and
  ASCII punctuation) count **0.5** each.
- Spaces and other whitespace count **0**.

CPS is reading units divided by cue duration in seconds. Default split threshold
is **20 units/s**; QA warns above **25 units/s**. The default line limit is
**21 units**, reduced to **18** for CJK-heavy lines (a majority of non-whitespace
characters have weight 1). Setting a nondefault `--max-line` uses that limit for
all text. Wrapped fragments are checked against their own language mix, so a
CJK-heavy fragment of a mixed line also uses the 18-unit default. Constants live
together in `src/bisub/units.py`.

## Format notes

- **SRT:** tolerant of UTF-8 BOM, CRLF, comma/dot milliseconds, optional indices,
  and extra blank lines (including consecutive space/tab-only separators).
  Invalid blocks are skipped and counted; a nonempty
  file containing only malformed blocks fails with a friendly error. Empty cues
  are retained for `check`/`fix` to inspect. Output indices are sequential.
- **WebVTT:** supports `WEBVTT` headers, optional cue identifiers, and timestamps
  with or without hours; an optional hour field accepts one to six ASCII digits.
  NOTE, STYLE, and REGION blocks are skipped. Cue settings are ignored and not
  preserved. Output always has a `WEBVTT` header.
- **ASS:** basic conversion only. Reads `[Events]` Dialogue records, strips
  `{...}` override tags, converts `\N`/`\n` to line breaks and `\h` to spaces.
  CRLF and CR delimit records, and dialogue payload whitespace is preserved.
  Custom `Format` fields must be unique, nonempty, and include Start, End,
  and Text; Dialogue records under a malformed schema are counted as skipped.
  Put Text last, as in standard ASS, so commas inside dialogue text remain literal.
  Styles, positioning, karaoke, and other typesetting are not preserved.
  Output has Script Info, one Default style, and Events. ASS centiseconds
  truncate sub-centisecond precision; SRT/WebVTT retain milliseconds.
- Content is plain text. HTML-like SRT/WebVTT markup is retained as text rather
  than interpreted or normalized. ASS reserved markup cannot be round-tripped
  literally through its override-tag syntax.

The Python model is `Cue(index, start_ms, end_ms, lines)`; times are integer
milliseconds and `lines` is a list of strings. Readers return a `ParseResult`
with `.cues` and `.skipped_count`. Pure transformations return independent cue
objects and leave their inputs untouched.

## Python API

```python
from bisub import Cue
from bisub.formats import parse_srt, write_vtt
from bisub.operations import shift

parsed = parse_srt("1\n00:00:01,000 --> 00:00:02,000\n你好\n\n")
output = write_vtt(shift(parsed.cues, 250))
```

`Cue` uses integer milliseconds and a list of text lines. Parser and writer
functions live in `bisub.formats`; transformations live in `bisub.operations`.
SRT/WebVTT preserve leading and trailing spaces in cue text, including the
last cue. CR/LF delimit container lines; other Unicode/control line separators
remain literal cue text. Blank container separators are not cue text.
QA thresholds must be finite; duration limits satisfy `0 <= minimum <= maximum`.
CLI duration limits accept zero and use exact decimal seconds with half-even
millisecond rounding, including values immediately beside rounding boundaries.

## Testing

<!-- TESTS: 91827 cases -->

Round 22 working-tree verification: **91,827 tests**, adding 21,191 seeded
timestamp, malformed-cue recovery, Unicode payload, and decoding cases to the
70,636-case round-21 baseline (**+30.00%**). See
[REVIEW-ROUND22.md](REVIEW-ROUND22.md) for adversarial findings and dependency
review.

Round 21 working-tree verification: **70,636 tests**, adding 16,301 seeded
Unicode, timestamp-boundary, byte-decoding, and malformed-ASS contracts to the
54,335-case round-20 baseline (**+30.00%**). See
[REVIEW-ROUND21.md](REVIEW-ROUND21.md) for findings, dependency review, and
validation scope.

Round 20 working-tree verification: **54,335 tests**, adding 12,539 deterministic malformed-input,
Unicode and contract cases to the 41,796-case round-19 baseline
(**+30.00%**). See [REVIEW-ROUND20.md](REVIEW-ROUND20.md) for the
coverage, supply-chain review and validation limits.

The isolated round-20 commit candidate contains **44,025 tests**. The larger
working-tree count includes 10,310 gated round-16/17 tests and their supporting
changes, which remain uncommitted and are excluded from the public candidate.

From a checkout, install the test extra and run:

```sh
python -m venv .venv
.venv/bin/python -m pip install -e '.[test,zhconv]'
mkdir -p .pytest-tmp/round22
.venv/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp/round22/full"
```

`tests/conftest.py` adds `src` to the import path, so an editable install is not
required when pytest and OpenCC are already available. The suite exercises the
real OpenCC converter as well as the missing-dependency path. It covers weighted
units, malformed input, legacy encodings, format round trips, timing operations,
merge pairing, QA severity/JSON, stream IO, CLI subprocess execution, and seeded
malformed-input fuzz cases. Supplementary CJK ideographs and compatibility
ideographs count as full reading units. Boundary coverage includes every
millisecond value in the first 120 ms of a timestamp second. Round-6 cases add
one-digit-hour timestamps and ASS dialogue whitespace/Unicode separator
coverage. Round-7 cases add generated Unicode round trips, wrapping, merge and
timestamp-hour boundary probes.

After installing the checkout with OpenCC, run `python tools/verify_readme.py`
to execute the README CLI and Python usage examples offline, with scratch files
under a project-local directory. Installation and pytest commands are verified
separately rather than executed by that helper.

## Roadmap

- Lyrics → ASS workflows.
- A TTS dubbing companion.
- A small GUI for preview and manual alignment.

## License

MIT — see [LICENSE](LICENSE).

## Input and output safety

Subtitle files and stdin are limited to 16 MiB; the parser APIs enforce the
same UTF-8 size limit. Inputs must be regular files (explicit input symlinks to
regular files are allowed), so devices and named pipes cannot make a file read
block indefinitely. Timestamps accept ASCII digits and at most six hour digits.
Malformed cue identifiers fall back to sequential numbering.

Outputs use a private temporary file beside the destination and atomic
replacement. Existing output symlinks and nonregular files are rejected;
replacing an existing regular file retains its ordinary read/write/execute
permissions, while special privilege bits are cleared. Replacing a hardlink
leaves its other names unchanged. In-place conversion is supported. Use output
directories whose ownership and parent paths you trust; this CLI is not a
sandbox for hostile concurrent directory renames.

Long-line wrapping and ASS override stripping use linear scans. Merge uses a
chronological sweep and stops with an explicit error after two million overlap
comparisons on adversarially dense inputs. Split large overlapping collections
into smaller files if that limit is reached.

## Round 4 review

See [ROUND4_REVIEW.md](ROUND4_REVIEW.md) for API findings, dependency audit
limits, large-input profiling, and verification evidence.

## Round 5 review and benchmarks

See [ROUND5_REVIEW.md](ROUND5_REVIEW.md) for fixes, API compatibility, dependency
review and performance results. Run `python tools/benchmark.py` from a checkout
to emit JSON with three timing samples, their median, a separate cProfile run,
and a separate tracemalloc peak. Timing is descriptive, with no machine-specific
pass/fail threshold. Python allocation peaks exclude native codec memory.
Round-7 measurements are saved in
[tools/round7-benchmark.json](tools/round7-benchmark.json).

## Round 7 review

See [ROUND7_REVIEW.md](ROUND7_REVIEW.md) for generated Unicode/operation probes,
API compatibility, performance profiling, dependency review and final test
results.

## Round 8 review

See [ROUND8_REVIEW.md](ROUND8_REVIEW.md) for Unicode 17 reading-unit and
WebVTT identifier fixes, generated differential checks, API stability,
profiling and dependency review.
The recorded round-8 profiles are in
[tools/round8-benchmark.json](tools/round8-benchmark.json).

## Round 9 review

See [ROUND9_REVIEW.md](ROUND9_REVIEW.md) for fresh parser/stream and Unicode
probes, API stability, performance profiles, dependency-audit limits and
final test results. Run tests with `--basetemp="$PWD/.pytest-tmp-round9/full"`
from this project root. Fresh profiles are in
[tools/round9-benchmark.json](tools/round9-benchmark.json).

## Round 10 review

See [ROUND10_REVIEW.md](ROUND10_REVIEW.md) for the review/fix/re-review chains,
Unicode and generated regression coverage, final suite count, API/dependency
audit limits, and fresh [performance profiles](tools/round10-benchmark.json).


## Round 11 review

See [ROUND11_REVIEW.md](ROUND11_REVIEW.md) for exact QA duration handling,
Unicode and parser regressions, final test counts, API and dependency audit
limits, and fresh [performance profiles](tools/round11-benchmark.json).

## Multilingual maintenance review

See [REVIEW-BISUB-20261129.md](REVIEW-BISUB-20261129.md) for backlog item 161:
encoding fixtures, multilingual and malformed-structure regressions,
before/after compatibility, README verification, and release gates.

## Round 12 review

See [ROUND12_REVIEW.md](ROUND12_REVIEW.md) for atomic-output permission
preservation, exhaustive mode coverage, final test counts, and publication
gates.

## Round 13 review

See [ROUND13_REVIEW.md](ROUND13_REVIEW.md) for bounded regular-file reads,
generated SRT/VTT and UTF-8 stream probes, API compatibility, fresh performance
profiles and dependency-audit limits.

## Round 14 review

See [REVIEW-ROUND14.md](REVIEW-ROUND14.md) for the SRT/WebVTT whitespace-separator
cue-loss fix,
independent operation/QA oracles, API compatibility, local dependency review
and fresh performance profiles.

## Round 15 review

See [REVIEW-ROUND15.md](REVIEW-ROUND15.md) for fresh seeded malformed-input
and Unicode checks, independent expected-result tests, API stability, large-input
profiles, local dependency audit limits, and final verification results.

CJK-heavy lines retain the 18-unit default when `max_line=21`; this also
applies to the Python QA API. A nondefault limit is used literally. Format
conversion chains retain scalar text subject to each format’s structural and
precision rules; ASS timestamps truncate to centiseconds.

## Round 16 review

See [REVIEW-ROUND16.md](REVIEW-ROUND16.md) for fragment-limit and Decimal-context
fixes, independent adversarial regression tests, and validation evidence.
