#!/usr/bin/env python3
"""Run isolated Unity tests or create native desktop players from a fresh project copy."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
sys.dont_write_bytecode = True
from project import ROOT, DATA, local
from workflow import closed, fingerprint, git, require_owner, status

def results(path):
    root = ET.parse(path).getroot()
    passed, total = int(root.attrib["passed"]), int(root.attrib["total"])
    if root.get("result") != "Passed" or total < 1 or passed != total:
        raise ValueError(f"Incomplete test results: {passed}/{total}")
    cases = list(root.iter("test-case"))
    if len(cases) != total or any(case.get("result") != "Passed" for case in cases):
        raise ValueError("Incomplete or failed Unity test cases")
    return passed

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["test", "build"])
    parser.add_argument("--session", required=True)
    parser.add_argument("--platform", choices=["EditMode", "PlayMode"])
    parser.add_argument("--filter")
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    if args.action == "test" and (not args.platform or args.development):
        parser.error("Use --platform EditMode or PlayMode for tests")
    if args.action == "build" and (args.platform or args.filter):
        parser.error("Test options are unavailable for builds")
    require_owner(args.session)
    version = (ROOT / "ProjectSettings/ProjectVersion.txt").read_text()
    match = re.search(r"^m_EditorVersion: ([\w.]+)$", version, re.M)
    if not match:
        parser.error("Cannot identify editor version")
    version = match[1]
    hosts = {
        "darwin": ("StandaloneOSX", "Game.app", Path(f"/Applications/Unity/Hub/Editor/{version}/Unity.app/Contents/MacOS/Unity")),
        "win32": ("StandaloneWindows64", "Game.exe", Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Unity/Hub/Editor" / version / "Editor/Unity.exe"),
        "linux": ("StandaloneLinux64", "Game.x86_64", Path.home() / "Unity/Hub/Editor" / version / "Editor/Unity"),
    }
    if sys.platform not in hosts:
        parser.error("Desktop Unity adapter unavailable on this host")
    target, player, default_editor = hosts[sys.platform]
    editor = Path(local().get("editor") or default_editor)
    if not editor.is_file():
        parser.error(f"Missing Unity {match[1]}. Set --editor in setup.")
    print(status())
    closed()
    start = fingerprint()
    parent = DATA / "unity"
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=args.action + "-", dir=parent))
    print("Evidence", out, flush=True)
    data = dict(fingerprint=start, head=git("rev-parse", "HEAD"), platform=args.platform or target,
                filter=args.filter, development=args.development, status="running", started=time.time())
    manifest = out / "result.json"
    manifest.write_text(json.dumps(data))
    try:
        with tempfile.TemporaryDirectory(dir=out) as temp:
            copy = Path(temp)
            for name in ("Assets", "Packages", "ProjectSettings"):
                shutil.copytree(ROOT / name, copy / name)
            env = os.environ.copy()
            cmd = [str(editor), "-batchmode", "-nographics", "-projectPath", str(copy),
                   "-logFile", str(out / "unity.log")]
            if args.action == "test":
                cmd += ["-runTests", "-testPlatform", args.platform, "-testResults", str(out / "tests.xml")]
                if args.filter:
                    cmd += ["-testFilter", args.filter]
            else:
                helper = copy / "Assets/Editor/GameKitDesktopBuild.cs"
                helper.parent.mkdir(exist_ok=True)
                with helper.open("x") as handle:
                    handle.write((ROOT / "Tools/KitBuild.cs.txt").read_text())
                env.update(GAMEKIT_APP=str(out / player), GAMEKIT_TARGET=target, GAMEKIT_DEV=str(int(args.development)))
                cmd += ["-quit", "-buildTarget", target, "-executeMethod", "GameKitDesktopBuild.Run"]
            subprocess.run(cmd, env=env, check=True)
            if args.action == "test":
                data["passed"] = results(out / "tests.xml")
            elif not ((out / player / "Contents/MacOS").is_dir() if sys.platform == "darwin" else (out / player).is_file()):
                raise ValueError("Player missing")
            if fingerprint() != start or git("rev-parse", "HEAD") != data["head"]:
                raise ValueError("Project changed during the run")
            data["status"] = "passed"
    finally:
        if data["status"] == "running":
            data["status"] = "failed"
        data["seconds"] = round(time.time()-data["started"], 2)
        manifest.write_text(json.dumps(data, indent=2) + "\n")
    print(data["platform"], data.get("passed", "build"), "passed", manifest)

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, ValueError, KeyError, ET.ParseError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
