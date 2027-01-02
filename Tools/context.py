#!/usr/bin/env python3
"""Select exact source sections for a task without summarizing away instructions."""
import argparse
import re
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def heading_range(lines, title):
    headings = []
    fence = None
    for index, line in enumerate(lines):
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
            continue
        code = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if code:
            fence = code[1]
        heading = re.match(r"^ {0,3}(#{1,6})\s+(.+)$", line)
        if heading:
            headings.append((index, len(heading[1]), heading[2].strip()))
    matches = [(i, level) for i, level, name in headings if name == title]
    if len(matches) != 1:
        raise ValueError(f"Expected one heading named {title!r}, found {len(matches)}")
    start, level = matches[0]
    end = next((i for i, depth, _ in headings if i > start and depth <= level), len(lines))
    return range(start, end)

def extract(argv):
    parser = argparse.ArgumentParser(description="Print selected project lines with original line numbers.")
    parser.add_argument("path", type=Path)
    parser.add_argument("--heading", action="append", default=[])
    parser.add_argument("--lines", action="append", default=[], metavar="FIRST:LAST")
    parser.add_argument("--find", action="append", default=[], metavar="LITERAL")
    parser.add_argument("--around", type=int, default=3)
    args = parser.parse_args(argv)
    path = args.path.resolve()
    if PROJECT not in path.parents or path.relative_to(PROJECT).parts[0] in {
            ".git", "Library", "Temp", "Build", "Logs", "obj"} or not path.is_file():
        parser.error("Choose a project source or document file")
    if args.around < 0 or not (args.heading or args.lines or args.find):
        parser.error("Choose a heading, line range or literal and nonnegative context")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        selected = set()
        for title in args.heading:
            selected.update(heading_range(lines, title))
        for span in args.lines:
            if not re.fullmatch(r"\d+:\d+", span):
                parser.error("Expected FIRST:LAST")
            first, last = map(int, span.split(":"))
            if not 1 <= first <= last <= len(lines):
                parser.error(f"Invalid range {span} for {len(lines)} lines")
            selected.update(range(first - 1, last))
        for term in args.find:
            hits = [i for i, line in enumerate(lines) if term and term in line]
            if not hits:
                parser.error(f"No match for {term!r}")
            for i in hits:
                selected.update(range(max(0, i - args.around), min(len(lines), i + args.around + 1)))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    for i in sorted(selected):
        print(f"{i+1}: {lines[i]}")

def document(path):
    return path.read_text(encoding="utf-8-sig")

def main():
    if sys.argv[1:2] == ["extract"]:
        return extract(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["milestone", "bug", "docs", "audit", "handover", "side"])
    parser.add_argument("--decision", action="append", default=[], help="Exact decision heading (repeatable)")
    parser.add_argument("--rules", action="append", default=[], choices=["UNITY", "BUGFIX", "TESTING", "AUDIT", "HANDOVER", "MODELS"])
    args = parser.parse_args()
    required = {
        "milestone": ["UNITY", "TESTING", "HANDOVER", "MODELS"],
        "bug": ["BUGFIX", "TESTING"],
        "docs": ["TESTING", "HANDOVER"],
        "audit": ["AUDIT", "UNITY", "BUGFIX", "TESTING", "HANDOVER", "MODELS"],
        "handover": ["HANDOVER", "TESTING"],
        "side": ["UNITY", "TESTING", "HANDOVER", "MODELS"],
    }
    print("Read shared rules once: AGENTS.md, CLAUDE.md, PROJECT.md, STATUS.md")
    print("Additional rules:", ", ".join(name + ".md" for name in dict.fromkeys(required[args.task] + args.rules) if (PROJECT / (name + ".md")).is_file()))
    if args.task in ("milestone", "audit"):
        text = document(PROJECT / "MILESTONES.md")
        # Bound the section at the next milestone or part.
        match = list(re.finditer(r"^### M\d+\..*: CURRENT$", text, re.M))
        if len(match) != 1:
            parser.error("Expected exactly one CURRENT milestone")
        start = match[0].start()
        remainder = text[match[0].end():]
        next_heading = re.search(r"^#{2,3} ", remainder, re.M)
        end = match[0].end() + next_heading.start() if next_heading else len(text)
        section = text[start:end].strip()
        print("\nMILESTONES.md\n" + section)
    if args.decision:
        decisions = document(PROJECT / "DECISIONS.md")
        lines = decisions.splitlines()
        for name in args.decision:
            try:
                selection = heading_range(lines, name)
            except ValueError as exc:
                parser.error(str(exc))
            print("\nDECISIONS.md\n" + "\n".join(lines[selection.start:selection.stop]).rstrip())

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    main()
