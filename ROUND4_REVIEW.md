# Adversarial review — round 4

Scope: public API and CLI contracts, dependency/API compatibility, large inputs,
and README accuracy. Existing partial round-4 tests and README edits were reused.

## Findings fixed

WebVTT header-prefix identifiers were silently discarded; only the first exact WEBVTT header (optionally followed by space/tab metadata) is now recognized. NaN/infinite duration QA thresholds now fail validation instead of silently disabling checks.

## Tests

Round-3 baseline: **394**. Final full suite: **561 passed**
(**42.4% growth**), with no skips or expected failures.
Run `../.venv-tools/bin/python -m pytest -q` from the repository, or install
`.[test]` (and `.[zhconv]` for bisub) and run `python -m pytest -q`.
Existing boundary matrices were retained; new regression and integration cases
exercise the corrected API behavior and generated output.

## Dependency audit

Test environment: Python 3.12, pytest 9.2.0, fontTools 4.69.1, Brotli 1.2.1,
Python-Markdown 3.11.4, and opencc-python-reimplemented 0.1.7. bisub has no
required runtime dependencies. PyPI release pages accessed through connected web
search confirmed these installed runtime versions as current on the review date.
Direct shell PyPI requests and package downloads were blocked, so minimum-version
installation tests and an automated online advisory scan were not performed.

The audit found cnfont's old `fonttools[woff]>=4.40` range admitted releases
with the OT-SVG subsetting XXE issue
([CVE-2023-45139](https://github.com/fonttools/fonttools/security/advisories/GHSA-6673-4983-2vx5),
fixed in 4.43.0). cnfont now requires `fonttools[woff]>=4.60.2`, also excluding
the separate varLib arbitrary-write issue
([CVE-2025-66034](https://github.com/fonttools/fonttools/security/advisories/GHSA-768j-98cg-p3fv)).
cnfont does not invoke varLib or process designspace files. The
[4.60.2 release](https://pypi.org/project/fonttools/4.60.2/) still supports Python
3.9, preserving the project's declared Python floor. Brotli remains >=1.2.1 for
the bounded streaming API; this also excludes the <=1.2.0 range in
[CVE-2026-111497](https://nvd.nist.gov/vuln/detail/CVE-2026-111497).

bisub and md2gzh dependency declarations are unchanged. Their optional OpenCC and
Python-Markdown extension/preprocessor APIs passed the current-version suite.
This targeted release/advisory review does not claim exhaustive vulnerability
coverage. Library dependencies remain minimum-version ranges.

Release references: [fontTools](https://pypi.org/project/fonttools/),
[Brotli](https://pypi.org/project/brotli/),
[Python-Markdown](https://pypi.org/project/Markdown/),
[OpenCC reimplementation](https://pypi.org/project/opencc-python-reimplemented/).

## Performance

Profiled generated cues with 500 ms durations, 1 second spacing, and mixed
Chinese/English text, using `cProfile` and `time.perf_counter` on Python 3.12:

| Workload | 10,000 cues | 20,000 cues |
| --- | ---: | ---: |
| SRT parse (0.51 / 1.03 MB UTF-8) | 2.004 s | 2.301 s |
| Merge two equally sized cue lists | 2.213 s | 3.411 s |

Parse calls grew from 321k to 640k; merge calls from 320k to 640k. Timestamp
validation dominated parsing; copying dataclasses dominated merge. These samples
show no unexpected work amplification on sparse inputs. Dense overlap remains
bounded by the documented comparison budget. No speculative optimization added.

Times include profiler overhead and concurrent local CPU load; they are single
samples, not portable benchmarks or performance guarantees.

## Secret scan and publication

Publication requires the entire suite to pass and the offline credential-pattern
and entropy scan of candidate files and all reachable historical Git blobs to
return no findings. The scanner does not validate credentials online. Entropy matches for the two
public GitHub advisory URL paths above were reviewed and allowed by exact SHA-256;
the existing exact exception for the README ASCII alphabet was retained. Publication
status is reported by the session separately; this document does not imply that
GitHub accepted a push.
