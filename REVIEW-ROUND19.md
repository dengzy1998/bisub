# Round 19 fresh-lens review — 2026-12-03

## Findings

Wrapping could silently discard U+2028 LINE SEPARATOR and U+2029 PARAGRAPH
SEPARATOR when a long subtitle crossed an automatic wrap boundary. Both are
intentional Unicode line breaks, not disposable spaces. `wrap_line` now turns
them into explicit physical cue-line boundaries before applying ordinary
word wrapping. Regression coverage checks mixed Unicode text and confirms the
visible payload and boundary count survive.

No other production defect reproduced across malformed SRT, WebVTT, and ASS
inputs; timestamp range and precision boundaries; UTF-8/BOM decoding; Unicode
format controls; and split timing/payload conservation. The new deterministic
test groups add 9,645 cases in `tests/test_round19.py`.

## Dependency review

The package has no mandatory runtime dependency. Its optional OpenCC extra
and pytest test extra retain their existing minimums. The build backend floor
was below current setuptools security fixes, so it now requires
`setuptools>=84.1.0` on Python 3.10+ and `setuptools>=82.0.1` on Python 3.9.
The conditional retains the declared Python 3.9 support; setuptools 83.0+
requires Python 3.10. The latest Py3.9-compatible release remains affected by
the setuptools sdist Unicode-normalization advisory (GHSA-h35f-9h28-mq5c).
That upstream release gap is documented; builds on Python 3.9/macOS remain
subject to that issue.

The Python 3.10+ build floor includes the setuptools fixes for
[CVE-2025-47273](https://osv.dev/vulnerability/CVE-2025-47273),
[CVE-2026-59890](https://osv.dev/vulnerability/CVE-2026-59890), and
[GHSA-xmj3-9gf7-h52w](https://github.com/pypa/setuptools/security/advisories/GHSA-xmj3-9gf7-h52w).
The optional OpenCC package had no matching PyPI advisory in the OSV query
checked on this date. The checkout has no dependency lockfile or artifact
hashes; no isolated build or minimum-version matrix was run.

## Validation

The round-18 baseline was 32,151 passing cases. The full suite passed
**41,796 cases** after adding 9,645 cases (+30.00%). Validation uses the
current checkout, including pre-existing round-16/17 local changes. The
separate item-299 round-16 gate was not reapplied or committed.

```sh
mkdir -p .pytest-tmp/round19
./.venv/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp/round19/full"
```

The temporary directory is inside the project. pip check, README usage
checks, and the candidate/history secret scan are recorded alongside the
round-19 validation log. The scan is pattern-based and cannot establish that
all possible secrets are absent.
