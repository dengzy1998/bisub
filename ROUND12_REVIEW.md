# Round 12 — atomic output permission review

Reviewed 2026-11-29 UTC from checkout 9554962. The fresh review examined
filesystem metadata at atomic output boundaries.

## Finding and fix

Replacing an existing output through atomic_write changed its mode to the
temporary file's private 0600 mode. A regular 0640 subtitle therefore lost
group-read access after a successful conversion. The writer now captures the
destination's ordinary read/write/execute bits and applies them to the staged
file before replacement. Setuid, setgid, and sticky bits are not carried onto
new content. New outputs retain the private temporary-file defaults; symlink,
nonregular-file, hardlink, and failure behavior is unchanged.

## Tests

The baseline suite passed **4,401 tests**. This round adds **1,540 cases**:
every one of the 512 ordinary Unix permission combinations crossed with ASCII,
multilingual UTF-8, and punctuation payloads; three special-bit cases; and an
end-to-end CLI conversion check. The full suite passed **5,941 tests** with no
failures, errors, or skips (**+34.99%**).

The 0640 regression was reproduced before the fix: the resulting file had mode
0600. All new regression cases pass after the fix.

    mkdir -p "$PWD/.pytest-tmp-round12"
    ../.venv-tools/bin/python -m pytest -q --basetemp="$PWD/.pytest-tmp-round12/full"

pip check and git diff --check passed. The public API and dependencies are
unchanged. README safety guidance and this review are linked from the README.
Candidate-file and reachable-history secret scans must both be clean before
publication; evidence is kept in the ignored .pytest-tmp-round12/ directory.
Only the existing public origin on main is eligible for a normal push.
