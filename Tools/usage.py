#!/usr/bin/env python3
"""Collect or report actual usage, or append supplied task metrics."""
import argparse
import json
import sys
sys.dont_write_bytecode = True
from project import DATA
from datetime import datetime, timezone
from pathlib import Path

def main():
    if len(sys.argv) > 1 and sys.argv[1] in {"collect", "report", "label", "hook", "compare", "recent", "reminders", "preview-reminder", "--db"}:
        from usage_collect import main as collect_main
        collect_main()
        return
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "For provider metrics use collect, report, recent, label, reminders or compare followed by --help. "
        "Example: Tools/usage.py report --completed --model MODEL_ID --effort medium"))
    parser.add_argument("--task", required=True)
    parser.add_argument("--assistant", choices=["Codex", "Claude Code"], required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", required=True)
    parser.add_argument("--status", choices=["completed", "blocked", "failed"], required=True)
    for name in ("input", "output", "cached", "seconds", "retries"):
        parser.add_argument("--" + name, type=int)
    parser.add_argument("--estimated", action="store_true", help="Supplied metrics are estimates")
    parser.add_argument("--log", type=Path, default=DATA / "usage.jsonl")
    args = parser.parse_args()
    data = vars(args).copy()
    path = data.pop("log")
    if any(data[name] is not None and data[name] < 0 for name in ("input", "output", "cached", "seconds", "retries")):
        parser.error("Metrics must be nonnegative")
    data["date"] = datetime.now(timezone.utc).isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(json.dumps(data, ensure_ascii=False) + "\n")
    print(f"Recorded {args.task}: {path}")

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    main()
