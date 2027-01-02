#!/usr/bin/env python3
"""Wait for independent background commands and keep complete output outside Git."""
import argparse
import re
import shlex
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
from project import DATA
LOGS = DATA / "jobs"
DIAGNOSTIC = re.compile(r"\b(error|failed|failure|fatal|warning|traceback)\b", re.I)

def run(job):
    command, path = job
    start = time.monotonic()
    with path.open("xb") as log:
        try:
            status = subprocess.run(command, cwd=PROJECT, stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=subprocess.STDOUT).returncode
        except (OSError, ValueError) as exc:
            log.write((str(exc) + "\n").encode())
            status = 127
    elapsed = time.monotonic() - start
    diagnostics = 0
    last = ""
    with path.open(encoding="utf-8", errors="replace") as log:
        for line in log:
            if DIAGNOSTIC.search(line):
                diagnostics += 1
            if line.strip():
                last = line.strip()[:180]
    print(f"{path.name} {Path(command[0]).name} exit={status} {elapsed:.1f}s "
          f"diagnostic_lines={diagnostics} last={last!r}", flush=True)
    return status

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", action="append", required=True, help="One quoted command, no shell expansion")
    parser.add_argument("--parallel", type=int, default=1, help="Independent checks only")
    args = parser.parse_args()
    try:
        commands = [shlex.split(job) for job in args.job]
    except ValueError as exc:
        parser.error(str(exc))
    if args.parallel < 1 or any(not cmd or not cmd[0] for cmd in commands):
        parser.error("Expected positive parallelism and nonempty commands")
    LOGS.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=LOGS, prefix=time.strftime("%Y%m%d-%H%M%S-")))
    print(f"Logs: {folder}", flush=True)
    jobs = [(cmd, folder / f"{i}.log") for i, cmd in enumerate(commands, 1)]
    # Keep the supervisor alive until every child has finished, including after a failure.
    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        results = list(pool.map(run, jobs))
    failed = sum(code != 0 for code in results)
    print(f"Finished {len(jobs)} jobs, {failed} failed")
    return int(bool(failed))

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
