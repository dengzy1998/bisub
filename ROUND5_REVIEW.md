# Adversarial review — round 5

Backlog item 54; 2026-11-27. Scope: large-input performance, API stability,
README accuracy and dependency updates.

## Findings fixed

The timed-text block parser used `str.strip()` on the whole source. That
silently removed spaces, tabs, nonbreaking spaces and ideographic spaces from
the final cue's text. It now trims container newlines while preserving cue text.
Leading container whitespace remains tolerated. SRT/WebVTT regression cases
cover three newline conventions, Unicode text and six whitespace forms.
Literal Unicode/control separators now remain in the original cue text line.
A separate seeded oracle compares greedy merge behavior against an independent
brute-force implementation, including ties, unsorted inputs and unmatched cues.

## Validation and API stability

Round-4 baseline: **561**. Final full suite: **758 passed**
(**35.1% growth**), no skips or expected failures.
Run `../.venv-tools/bin/python -m pytest -q` in this workspace, or install
`.[test]` (also `.[zhconv]` for bisub) and run `python -m pytest -q`.
New defect cases were verified failing against the round-4 implementation:
108 original failures before the whitespace fix. A fresh resumed review found
that `splitlines()` also split eight literal Unicode/control separators inside
cue text. Sixteen additional SRT/WebVTT round-trip cases failed before changing
the timed parser to split only normalized LF container newlines.

Public top-level function argument signatures match round 4 by AST comparison.
Existing tests continue to exercise CLI exit codes and output contracts.
A wheel built from an isolated source copy passes CLI `--help` and a packaged
API smoke check outside the source tree; cnfont's smoke check includes bundled
preset data and real Noto CJK WOFF2 generation. README examples/options were
compared with the CLI and API; test counts and changed edge behavior now match.

## Dependency update audit

The saved round-5 review checked these primary release pages on 2026-11-27
before this session resumed:
[fontTools](https://pypi.org/project/fonttools/),
[Brotli](https://pypi.org/project/brotli/),
[Python-Markdown](https://pypi.org/project/Markdown/), and
[OpenCC reimplementation](https://pypi.org/project/opencc-python-reimplemented/).
Installed versions still match those recorded release files: fontTools 4.69.1,
Brotli 1.2.1, Markdown 3.11.4 and OpenCC 0.1.7. No runtime update was needed.
`pip check` passes in the Python 3.12 / pytest 9.2.0 test environment.

The saved review also checked maintainer advisory lists for
[fontTools](https://github.com/fonttools/fonttools/security/advisories),
[Markdown](https://github.com/Python-Markdown/markdown/security/advisories),
[Brotli](https://github.com/google/brotli/security/advisories) and
[OpenCC](https://github.com/yichen0831/opencc-python/security/advisories).
The fontTools list still contains the two issues discussed in round 4; the
existing >=4.60.2 floor excludes their affected releases. The other lists expose
no published advisories. Absence from those lists is not exhaustive advisory
coverage. Existing runtime ranges remain unchanged.

Current fontTools and Markdown require Python >=3.11; pip on the advertised
Python 3.9/3.10 floor must select older compatible versions from the declared
ranges. Only Python 3.12 was executable here. Minimum-version and multi-Python
installation testing remain unverified. Network package downloads and a full
online resolver/advisory scan were unavailable. Unbounded build/test ranges and
lack of a hash-locked release environment remain reproducibility limitations;
this review does not certify every historical version allowed by the manifests.
Wheel builds used the locally available system setuptools 68.1.2, without
network access or changing dependency floors.

## Performance evidence

Final results on Python 3.12.3 are in
[tools/round5-benchmark.json](tools/round5-benchmark.json). The script warms up,
times three unprofiled runs, and reports their median. cProfile and tracemalloc
are separate runs; workload construction is outside measurement. Python peaks
exclude native allocations and are not total process memory. Concurrent VM load
makes these descriptive samples, not portable performance gates.

| Workload | Input size | Median seconds | Python peak MiB |
| --- | ---: | ---: | ---: |
| SRT parse | 10,000 | 0.8721 | 4.711 |
| sparse merge | 10,000 | 0.6249 | 5.075 |
| SRT parse | 20,000 | 1.2589 | 9.456 |
| sparse merge | 20,000 | 1.3169 | 11.078 |
| long word wrap | 100,000 | 1.3161 | 6.678 |
| long word wrap | 200,000 | 2.0248 | 13.375 |

Parse/merge sizes count cues; wrap sizes count characters in a single CJK word.
SRT parsing uses mixed Chinese/English cues with 500 ms duration and one-second
spacing. Timestamp validation dominates parsing; cue copies dominate sparse
merge. Wrap profiling is dominated by character weighting and reading-unit
calculations. Profile calls and Python peaks grow approximately with input size;
these cases did not justify an additional performance rewrite. The dense
2,100-by-2,100 overlap probe raises the expected comparison work-limit error.

## Resumed verification and publication gate

The saved source changes, regression cases, wheel smoke checks and benchmark
runs were retained. All suites were rerun with this workspace's `.venv-tools`
interpreter; no network packages were installed. Public function signatures were
compared with round 4 again, and `pip check` passed. Only bisub needed another
source fix; its final wheel smoke check also covers literal text separators.

Before publication, candidate files and every reachable historical Git blob are
scanned with the existing offline credential-pattern and entropy scanner. Only
its previously reviewed exact nonsecret exceptions are allowed. A clean scan
and every full suite passing are required before pushing to the existing public
`origin` repositories. Push results are recorded separately; these checks do not
imply that a remote accepted a push. No submissions or deployments were made.
