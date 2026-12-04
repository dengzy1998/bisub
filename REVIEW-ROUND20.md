# Round 20 fresh-lens review — 2026-12-04

## Findings and regression expansion

No new production defect reproduced in this review. Production behavior was
retained; no speculative fix was added. The review covered independent exhaustive-overlap and shift/clamp oracles, malformed timestamps with recovery, shuffled ASS schemas, strict random-byte decoding, explicit Unicode breaks and subnormal CPS segmentation.

`tests/test_round20.py` adds **12,539** independently parameterized contract
cases: 2,200 merge; 2,200 shift; 2,200 timestamp recovery; 2,000 ASS; 1,800 byte decoding; 2,139 wrapping/splitting. The total grows from **41,796 to 54,335**
(**+30.0005%**). Cases use fixed seeds and varied assertions about
results, payload preservation, timing, ownership or error boundaries; passing
these samples does not establish exhaustive Unicode or parser correctness.

A separate exploratory corpus of 20,000 seeded malformed inputs was exercised
against bisub's three container readers and cnfont/md2gzh HTML readers with no
unexpected exceptions. Inherited tests remain present.

Resume verification also exercised a distinct seed (`3582002`) with 4,096
additional inputs per project: supplementary Unicode subtitle round trips,
mutated sfnt/WOFF/WOFF2 headers, or malformed Markdown/HTML and parser controls.
The scripts and results are `tools/round20_fuzz_extra.py` and
`tools/round20-fuzz-extra.json`; no unexpected exception was reproduced.

## Dependency and supply-chain review

Runtime/build declarations, package loading, parser resource boundaries and output
paths were reviewed. No dependency installation, new remote download, VCS/direct
URL dependency, shell execution or dynamic extension was introduced. The existing
setuptools Python-version floors and runtime floors are retained. Installed
runtime/test package RECORD hashes and `pip check` were checked afresh; the audit
is in `tools/round20-audit.json`. RECORD checks establish consistency with local
metadata, not independent package provenance.

The official OSV pages were checked on 2026-12-04 for
[setuptools normalization](https://osv.dev/vulnerability/GHSA-h35f-9h28-mq5c),
[fontTools](https://osv.dev/vulnerability/CVE-2025-66034),
[Brotli](https://osv.dev/vulnerability/PYSEC-2026-4322) and
[Markdown](https://osv.dev/vulnerability/CVE-2025-69534).
The previously documented Python 3.9/macOS setuptools normalization exposure
remains: its Python-3.9-compatible build floor does not include that fix. The
reviewed fontTools, Brotli and Markdown floors already include the cited fixes.
This is a targeted advisory review, not a complete live vulnerability inventory:
a direct OSV query-batch request was blocked with `Operation not permitted`.
The web retrieval and blocked query receipts are in `tools/round20-advisory-web.json`
and `tools/round20-osv.json`. No isolated build, minimum-version/Python-version
matrix, signed wheel verification or dependency lock/hash pinning was performed.

## Validation

A complete foreground pytest run uses the project's own venv, with temporary
files inside the repository:

```sh
PYTHONPATH=src .venv/bin/python tools/round20_fuzz.py
.venv/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp/round20-full"
.venv/bin/python tools/round20_checks.py audit > tools/round20-audit.json
.venv/bin/python tools/round20_checks.py scan > tools/round20-secret-scan.json
git diff --check
```

Exact suite summaries, exit codes, command arguments and source/test hashes are
recorded in `tools/round20-validation.json`; the full output is in
`tools/round20-full.log`. The candidate/reachable-history secret scanner reports
rule names and locations only; a clean pattern scan does not prove absence of
all possible secrets. Publication status is recorded in the workspace
`HANDOFF-round20.md`; local commits do not establish remote publication.

## Gated working-tree distinction

The round-19-only commit is `3b01def`. Its isolated candidate passed 31,486
cases; the working-tree baseline passed 41,796. The working tree still includes
round-16 fragment-limit/Decimal fixes and round-16/17 tests/documents. Those are
excluded from round-19 and round-20 commit candidates; the item-299 handoff is
not applied or committed. Thus the published-candidate test count is lower than
the working-tree total; its independently run result is recorded separately.

## Verified result

Full working-tree suite: **54335 passed in 459.66s (0:07:39)**, exit status 0.
Isolated round-20 commit candidate: **44025 passed in 532.22s (0:08:52)**, exit status 0; excludes gated round-16/17 additions.
