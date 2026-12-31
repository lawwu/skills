# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Time one command in two checkouts, alternating between them, and report each pair.

Usage: uv run compare_runs.py BEFORE_DIR AFTER_DIR [--runs 7] [--seconds 60] -- COMMAND [ARG ...]

The command runs with each directory as its working directory. Every pair flips which side goes
first, and one warm-up run per side is discarded. It stops early once --seconds have passed.
"""

import argparse
import os
import resource
import statistics
import subprocess
import sys
import time
from pathlib import Path


def once(command: list[str], cwd: Path) -> tuple[float, float]:
    """Wall and CPU seconds of one run."""
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    done = subprocess.run(
        command, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=False
    )
    wall = time.perf_counter() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    if done.returncode:
        sys.exit(
            f"exit {done.returncode} in {cwd}:\n{done.stderr.decode(errors='replace')[-2000:]}"
        )
    return wall, after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--runs", type=int, default=7)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("command", nargs="+")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")

    sides = {"before": args.before, "after": args.after}
    began = time.monotonic()
    for folder in sides.values():
        once(args.command, folder)
    results: dict[str, list[tuple[float, float]]] = {"before": [], "after": []}
    for pair in range(args.runs):
        for side in ("before", "after") if pair % 2 == 0 else ("after", "before"):
            results[side].append(once(args.command, sides[side]))
        if time.monotonic() - began > args.seconds:
            break

    for side, runs in results.items():
        walls = [wall for wall, _ in runs]
        cpu = statistics.median(cpu for _, cpu in runs)
        print(
            f"{side:6} median {statistics.median(walls):.3f} s"
            f"  range {min(walls):.3f}-{max(walls):.3f}  CPU {cpu:.3f} s"
        )
    ratios = [b[0] / a[0] for b, a in zip(results["before"], results["after"], strict=True)]
    faster = sum(ratio > 1 for ratio in ratios)
    print(
        f"after was faster in {faster} of {len(ratios)} pairs, median {statistics.median(ratios):.2f}x"
    )
    if len(ratios) < 5:
        print("fewer than 5 pairs: too few to call; raise --seconds or use a shorter workload")
    print(f"load average {os.getloadavg()[0]:.1f} on {os.cpu_count()} cores")


if __name__ == "__main__":
    main()
