#!/usr/bin/env python3
"""Check the workspace, hold one writer lock, and report handover evidence."""
import argparse
import hashlib
import json
import os
import tempfile
import re
import subprocess
import sys
import time
from pathlib import Path
sys.dont_write_bytecode = True
from project import ROOT, DATA, git_path, local, settings, unfinished

def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", str(ROOT), *args], text=True, encoding="utf-8", errors="replace").strip()

def status():
    return git("status", "--short", "--branch", "--untracked-files=all") + "\n" + git("status", "--porcelain=v2", "--branch", "-uno").splitlines()[0]

def closed(project=ROOT):
    if (project / "Temp/UnityLockfile").exists():
        raise ValueError("Unity lock present. Close this project first.")
    command = (["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                "$ErrorActionPreference='Stop'; Get-CimInstance Win32_Process -Filter \"Name='Unity.exe'\" | ForEach-Object { if (!$_.CommandLine) { exit 2 }; $_.CommandLine }"]
               if os.name == "nt" else ["ps", "-ax", "-o", "command="])
    procs = subprocess.run(command, capture_output=True, text=True)
    if procs.returncode:
        raise ValueError("Cannot verify Unity processes")
    if any(re.search(r"(?i)-projectpath\s+[\"']?" + re.escape(project.as_posix()) + r"/?(?=[\"']?(?:\s|$))", line)
           for line in procs.stdout.replace(chr(92), "/").splitlines()):
        raise ValueError("Unity is using this project")
    print("Unity workspace check passed")

def lock():
    return git_path("--git-common-dir") / "gamekit-writer"

def owner():
    return (lock() / "owner").read_text(encoding="utf-8", errors="replace")

def require_owner(session):
    if not session or not lock().is_dir() or owner().splitlines()[0] != session:
        raise ValueError("Acquire the writer lock with your own session ID first")

def fingerprint():
    digest = hashlib.sha256()
    for name in ("Assets", "Packages", "ProjectSettings", "Tools", "gamekit.json"):
        root = ROOT / name
        if root.is_symlink():
            raise ValueError(f"Linked project tree: {root}")
        for p in sorted(root.rglob("*")) if root.is_dir() else [root]:
            if p.is_symlink():
                raise ValueError(f"Review linked source before testing: {p}")
            if p.is_file() and p.name != ".DS_Store" and "__pycache__" not in p.parts:
                digest.update(str(p.relative_to(ROOT)).encode() + b"\0")
                with p.open("rb") as handle:
                    for block in iter(lambda: handle.read(1024 * 1024), b""):
                        digest.update(block)
    return digest.hexdigest()

def configuration():
    """Read gamekit.json, or name the file that needs repair."""
    try:
        config = settings()
    except (OSError, ValueError):
        config = None
    if not isinstance(config, dict):
        raise ValueError("gamekit.json cannot be read. Repair it as a JSON object")
    return config

def engine(config):
    if not isinstance(config.get("engine"), str):
        raise ValueError("gamekit.json names no engine")
    return config["engine"]

def handover(result):
    print(status())
    print((ROOT / "STATUS.md").read_text(encoding="utf-8-sig", errors="replace").strip())
    if result:
        data = json.loads(result.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("status") != "passed" or data.get("fingerprint") != fingerprint():
            raise ValueError("Missing, failed or stale test evidence")
        if data.get("platform") not in ("EditMode", "PlayMode"):
            raise ValueError("Use a test result manifest for handover")
        import xml.etree.ElementTree as ET
        try:
            xml = ET.parse(result.with_name("tests.xml")).getroot()
        except ET.ParseError as exc:
            raise ValueError("Unreadable test result") from exc
        count = data.get("passed")
        if (type(count) is not int or count < 1 or xml.get("result") != "Passed" or
                xml.get("passed") != str(count) or xml.get("total") != str(count)):
            raise ValueError("Incomplete test evidence")
        print("Matching test evidence", data["platform"], count, "passed", result,
              "filter", data.get("filter") or "none")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "acquire", "release", "handover", "review", "cleanup", "notes", "run", "language"])
    parser.add_argument("--session")
    parser.add_argument("--task")
    parser.add_argument("--result", type=Path)
    parser.add_argument("--job", help="Reviewed command name from gamekit.json")
    args = parser.parse_args()
    if args.action == "language":
        print(local().get("language") or "ask")
    elif args.action == "release":
        require_owner(args.session)
        (lock() / "owner").unlink()
        lock().rmdir()
    elif args.action in ("check", "acquire"):
        before = status()
        print(before)
        half = next(unfinished(), None)
        if lock().exists():
            raise ValueError("Writer active: " + owner())
        if half:
            raise ValueError(f"A kit update stopped halfway. Its backup folder is {half}\nRun Tools/update_kit.py recover first.")
        if engine(configuration()) == "unity":
            closed()
        prefs = local()
        print("Profile", prefs.get("profile", "shareable"), "tracking", prefs.get("tracking", False),
              "push preference", prefs.get("auto_push", False), "local logs", DATA)
        if args.action == "acquire":
            if not args.task or not re.fullmatch(r"[A-Za-z0-9_.-]+", args.session or ""):
                parser.error("Supply --session ID --task 'task and paths'")
            lock().mkdir()
            (lock() / "owner").write_text(args.session + "\n" + args.task + "\n" + before + "\n", encoding="utf-8")
            if status() != before:
                raise ValueError("Git changed. Inspect and release your lock.")
            print("Reserved", args.session)
    elif args.action == "run":
        require_owner(args.session)
        config = configuration()
        argv = config.get("commands", {}).get(args.job)
        if not isinstance(argv, list) or not argv or not all(isinstance(arg, str) for arg in argv):
            parser.error("Choose a configured command array with --job")
        if engine(config) == "unity":
            closed()
        print(status())
        from run import run
        parent = DATA / "jobs"
        parent.mkdir(parents=True, exist_ok=True)
        path = Path(tempfile.mkdtemp(dir=parent)) / "job.log"
        print("Log", path, flush=True)
        if argv[0] == "{python}":
            argv[0] = sys.executable
        if run((argv, path)):
            raise SystemExit(1)
    elif args.action == "review":
        require_owner(args.session)
        before = status()
        config = configuration()
        if engine(config) == "unity":
            closed()
        for flags in ([], ["--cached"]):
            subprocess.run(["git", "diff", *flags, "--check"], cwd=ROOT, check=True)
        hook = Path(git("rev-parse", "--path-format=absolute", "--git-path", "hooks/pre-commit"))
        if hook.is_file() and b"Tools/architecture.py" in hook.read_bytes():
            subprocess.run([sys.executable, "-B", "Tools/architecture.py"], cwd=ROOT, check=True)
        print("Configured jobs to consider:", sorted(config.get("commands", {})))
        handover(args.result)
        require_owner(args.session)
        if status() != before:
            raise ValueError("Workspace changed during review")
    elif args.action == "handover":
        handover(args.result)
    elif args.action == "notes":
        require_owner(args.session)
        vault = local().get("notes")
        if not vault:
            parser.error("Configure a dedicated Obsidian project folder with --notes")
        dest = Path(vault) / time.strftime("Status-%Y%m%d-%H%M%S.md")
        with dest.open("x", encoding="utf-8") as handle:
            handle.write("---\ntags: [work/docs]\n---\n" + (ROOT / "STATUS.md").read_text(encoding="utf-8"))
        print(dest)
    else:
        for root in [ROOT / "Build", DATA / "unity"]:
            if root.is_dir() and not root.is_symlink():
                for p in sorted(root.iterdir()):
                    if not p.is_symlink():
                        size = sum(q.stat().st_size for q in ([p] if p.is_file() else p.rglob("*"))
                                   if not q.is_symlink() and q.is_file())
                        print(size, "bytes", p)
        print("Inventory only. Confirm recoverability and ask ARE YOU SURE? before any deletion.")

def explain(error):
    """Name a file the way the project does. A full path may show a private folder."""
    if not isinstance(error, OSError) or not error.filename:
        return str(error)
    path = Path(os.fsdecode(error.filename))
    name = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name
    return f"{name}: {error.strerror}"

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(explain(exc))
