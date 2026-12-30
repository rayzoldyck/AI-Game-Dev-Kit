#!/usr/bin/env python3
"""Create a reproducible, reviewed, source-only archive."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import zipfile

ROOT = Path(__file__).resolve().parent
INDEX = "release-manifest.json"
FILES = """
README.md INSTALL.md CHANGELOG.md VERSION __main__.py setup.py update.py bundle.py
Core/AGENTS.md Core/CLAUDE.md Core/AUDIT.md Core/BUGFIX.md Core/TESTING.md Core/MODELS.md Core/HANDOVER.md
Templates/PROJECT.md Templates/STATUS.md Templates/MILESTONES.md Templates/DECISIONS.md
Templates/CHANGELOG.md Templates/CHANGELOG-tuning.md Templates/ai-content-log.md
Tools/README.md Tools/context.py Tools/workflow.py Tools/run.py Tools/project.py
Tools/usage.py Tools/usage_collect.py Tools/reminders.py Tools/test_reminders.py
Tools/test_usage.py Tools/test_workflow.py
Engines/Unity/UNITY.md Engines/Unity/unity.py Engines/Unity/KitBuild.cs.txt
Integrations/Claude-Code/settings.json Integrations/Codex/hooks.json Integrations/Obsidian/README.md
tests/test_install.py
LICENSE
Tools/update_kit.py
Engines/Unity/UNITY.ru.md Engines/Unity/UNITY.uk.md INSTALL.ru.md INSTALL.uk.md Integrations/Obsidian/README.ru.md Integrations/Obsidian/README.uk.md README.ru.md README.uk.md Tools/README.ru.md Tools/README.uk.md
Tools/Architecture.cs Tools/TypeScript.mjs Tools/architecture.py Tools/test_architecture.py
""".split()
PRIVATE = re.compile(
    r"(?i)(?:/(?:users|home)/[^/\s]+/|[a-z]:\\users\\|[\w.+-]+@[\w.-]+\.[a-z]{2,}"
    r"|-----BE" r"GIN [^\n]*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|sk-)[\w-]{16,}"
    r"|AKIA[A-Z0-9]{16}|(?:password|secret|api_key)\s*[:=]\s*['\"][^'\"]+|://[^/\s]+:[^/\s]+@)")
def reviewed(root=ROOT):
    index = root / INDEX
    if not index.is_file() or index.resolve() != index:
        raise ValueError("Missing or linked release manifest")
    hashes = json.loads(index.read_text())
    if sorted(hashes) != sorted(FILES):
        raise ValueError("Unexpected release manifest entries")
    data = {}
    for name in FILES:
        path = root / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Missing or linked file: {name}")
        content = path.read_bytes()
        text = content.decode("utf-8").replace("noreply@openai.com", "")
        if "\x00" in text or PRIVATE.search(text):
            raise ValueError(f"Possible private data in {name}")
        if hashlib.sha256(content).hexdigest() != hashes[name]:
            raise ValueError(f"Unreviewed change in {name}")
        data[name] = content
    data[INDEX] = (json.dumps(hashes, indent=2, sort_keys=True) + "\n").encode()
    return data

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    data = reviewed()
    version = data["VERSION"].decode().strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        parser.error("Invalid version")
    prefix = f"AI-Game-Dev-Kit-{version}/"
    with zipfile.ZipFile(args.destination, "x") as out:
        entries = {prefix + name: content for name, content in data.items()}
        entries["__main__.py"] = data["__main__.py"]
        for name, content in sorted(entries.items()):
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            mode = 0o755 if content.startswith(b"#!") else 0o644
            entry.external_attr = (stat.S_IFREG | mode) << 16
            out.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED)
    print(len(data), "reviewed files")
    print(hashlib.sha256(args.destination.read_bytes()).hexdigest(), args.destination.name)

if __name__ == "__main__":
    main()
