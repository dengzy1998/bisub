Latest review: [round 11](ROUND11_REVIEW.md). The round-2 results below are historical.

# Adversarial review — round 2

Date: 2026-11-27. Scope: local file handling, malformed input, size and work
amplification, symbolic/hard links, and encoding edge cases.

## Confirmed findings and fixes

- Cue indices using Unicode digit lookalikes or thousands of digits could abort a whole parse. Identifiers now use a bounded ASCII conversion with sequential fallback.
- ASS timestamps accepted signed components; timestamp structure, range, and writer compatibility are now validated. Huge duration scaling returns a friendly error.
- Long-line wrapping, naive all-pairs merge, and unmatched ASS braces permitted excessive work. Wrapping and brace stripping now scan linearly; merge uses a sweep with a bounded overlap budget.
- Unbounded file/stdin reads and direct output truncation permitted resource exhaustion, FIFO blocking, symlink clobbering, and partial output. Bounded regular-file reads and atomic output replacement cover these cases.

## Verification

- Baseline: **208 passed**. Expanded full suite: **303 passed**, adding **95** tests (**45.7%** growth). No tests are skipped or expected to fail.
- Run from this repository: `../.venv-tools/bin/python -m pytest -q`. Tests use self-contained fixtures, including failure injection and hostile inputs.
- Local secret scan covers candidate Git files and historical blobs using credential patterns and entropy heuristics. No credential findings remained; the sole reviewed entropy match was cnfont documentation’s explicit 62-character ASCII alphabet. The scanner permits that exact SHA-256 only. No live credential validation was performed. An external scanner could not be installed because network access is blocked.
- See README for operational limits and trust boundaries. This review is not a security certification or a replacement for process isolation.

## Publication

Changes are retained locally. Publication is conditional on a passing full suite
and clean scan; GitHub access was unavailable in this environment.
