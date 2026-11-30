# OSS trio review — round 14, backlog item 255

Resume #3. Surviving uncommitted round-13 work and partial round-14 artifacts
were inspected and retained. Earlier suite logs were not used as this resume's
final verification. Fresh fuzzing, Unicode, API, performance and dependency
review results follow.

## Findings and fixes

Fixed cue loss after consecutive space/tab-only separator lines in SRT and
WebVTT. The old block expression consumed only part of a separator run and
mistook remaining whitespace for a cue identifier. An independent before/after
rerun against the saved round-13 source confirmed that two numbered cues
became one cue plus one skipped block before the fix, and two cues with zero
skips afterward. The new expression consumes the entire separator run.
Literal Unicode separators and dialogue whitespace are preserved. The inherited
round-13 64 KiB bounded-read fix and its regression tests remain intact.

## Test expansion and full-suite result

Round-13 baseline: **8,341**. Added **2,600** independently
parameterized regression cases (**+31.17%**).
Fresh full suite: **10,941 passed**, zero failures/errors/skips.
Measured pytest summary: `10941 passed in 193.70s (0:03:13)`.

| Round-14 coverage | Cases |
| --- | ---: |
| SRT/WebVTT whitespace separators across LF/CRLF/CR | 600 |
| Independent exhaustive merge oracle, nested/unsorted intervals and input immutability | 600 |
| Unicode weighted splitting and contiguous positive spans | 400 |
| ASS field permutations, commas and Unicode payloads | 400 |
| Independent QA overlap and invalid-timing oracle | 300 |
| Files growing after fstat | 300 |

Run from the project root with the shared test environment:

```sh
mkdir -p "$PWD/.pytest-tmp-round14"
../.venv-tools/bin/pytest -q --basetemp="$PWD/.pytest-tmp-round14/resume3-full"
```

The 1,500-input malformed-HTML probe also produced no unexpected exceptions in
cnfont's text extractor or md2gzh's fragment transformer. Tests use generated
fixtures and fixed seeds rather than downloaded fonts or network services.

## API and dependency audit

The AST audit against the saved round-13 working source found **46
public classes, callables and annotated fields unchanged**; no removed or changed
signatures. The cnfont loader intentionally rejects malformed core tables earlier.
`pip check` passed. Installed versions: pytest 9.2.0, fontTools 4.69.1,
Brotli 1.2.1, Markdown 3.11.4 and OpenCC 0.1.7, unchanged from round 13.
Declared minimum versions were retained. Fresh PyPI and GitHub API reads failed
with `Operation not permitted`; upstream release/advisory freshness was not
verified. Prior round-13 online observations remain historical evidence.
Only Python 3.12 and the installed dependency set were exercised; minimum-version
matrices and isolated packaging were not run (shared venv lacks setuptools).
See [audit](tools/round14-audit.json) and [validation](tools/round14-validation.json).

## Performance review

Fresh warmup plus three unprofiled timing samples, a separate cProfile run and
a separate tracemalloc run are saved in [profiles](tools/round14-benchmark.json).
These descriptive measurements overlap suite execution and have no timing
threshold. Python peaks exclude native allocations; the synthetic font probe
does not establish worst-case loading cost for large CJK fonts.

| Workload | Size | Median seconds | Python peak MiB |
| --- | ---: | ---: | ---: |
| whitespace separator SRT parse | 2,500 | 0.2861 | 1.458 |
| sparse merge | 2,500 | 0.2093 | 1.254 |
| whitespace separator SRT parse | 5,000 | 0.3011 | 2.929 |
| sparse merge | 5,000 | 0.1847 | 2.777 |

## README and preservation checks

README usage examples and Python snippets were executed with local fixtures and
the shared interpreter; install commands were not executed. CLI help and default
behavior were checked against code. Counts and the review link now match this
round. cnfont documents core-table validation and raw-text entity semantics;
bisub documents whitespace separator tolerance and ASS Text ordering; md2gzh
installs its declared test extra. md2gzh's 144 corpus outputs have identical
manifests under `PYTHONHASHSEED=1` and `14`.

Inherited round-13 files outside README/BUILD-LOG remain byte-identical to the
saved pre-review hashes, including their source fixes and tests. Documentation
was extended rather than resetting that work.

## Secret scan and publication

The offline pattern scan covers complete candidate trees and all reachable Git
blobs, including inherited uncommitted changes. See the final
[redacted scan receipt](tools/round14-secret-scan.json). It records locations and
hashes, never matched secret values. Pattern scanning is not proof of every
possible secret's absence. `git diff --check` is required before each commit.

Push retry to the existing public origin `https://github.com/dengzy1998/bisub.git`: **failed**.
Exit code: 128. fatal: unable to access 'https://github.com/dengzy1998/bisub.git/': Failed to connect to hatch-egress-proxy port 3128 after 2 ms: Couldn't connect to server
No other repository or remote was created or targeted.
