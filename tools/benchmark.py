"""Repeatable round-5 workload benchmark; run from any directory.

Timing: median of three unprofiled runs after a warmup. Profile and Python
allocation peak are separate runs. No wall-time assertions or network calls.
"""
import cProfile
import io
import json
import platform
import pstats
import statistics
import sys
import time
import tracemalloc
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def measure(name, size, operation):
    operation()
    samples = []
    for _ in range(3):
        start = time.perf_counter()
        result = operation()
        samples.append(time.perf_counter() - start)
    profile = cProfile.Profile()
    profile.runcall(operation)
    summary = io.StringIO()
    pstats.Stats(profile, stream=summary).strip_dirs().sort_stats("cumulative").print_stats(8)
    tracemalloc.start()
    operation()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"workload": name, "size": size, "seconds": samples,
            "median_seconds": statistics.median(samples), "python_peak_bytes": peak,
            "result_size": len(result), "profile": summary.getvalue()}


from bisub import Cue
from bisub.formats import parse_srt, write_srt
from bisub.operations import merge, wrap_line


def main():
    rows = []
    for count in (10000, 20000):
        cues = [Cue(i, i * 1000, i * 1000 + 500, ["中文 English"]) for i in range(count)]
        source = write_srt(cues)
        def parse():
            result = parse_srt(source)
            assert result.skipped_count == 0 and len(result.cues) == count
            return result.cues
        rows.append(measure("SRT parse", count, parse))
        rows.append(measure("sparse merge", count, lambda: merge(cues, cues)))
    for count in (100000, 200000):
        rows.append(measure("long word wrap", count, lambda: wrap_line("中" * count)))
    # Exercise the documented dense-overlap guard, without timing assertions.
    dense = [Cue(i, 0, 10000, ["x"]) for i in range(2100)]
    try:
        merge(dense, dense)
    except ValueError as exc:
        assert "work limit" in str(exc)
    else:
        raise AssertionError("dense merge guard did not fire")
    return rows


if __name__ == "__main__":
    print(json.dumps({"python": platform.python_version(), "results": main()}, indent=2))
