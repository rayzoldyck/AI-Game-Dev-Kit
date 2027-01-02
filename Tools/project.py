"""Portable paths and machine-local opt-ins for installed projects."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / ".gamekit-data" / ROOT.name

def read(path):
    if not path.is_file() or path.is_symlink():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))

def git_path(option):
    result = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", option],
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode or not (ROOT / ".git").exists():
        raise ValueError("Open the installed project at its Git root")
    return Path(result.stdout.strip())

def local():
    if not (ROOT / ".git").exists():
        return {}
    return read(git_path("--git-dir") / "gamekit-local.json")

def unfinished():
    """Backups of kit updates that stopped halfway. Their recover.py puts the old files back."""
    for path in sorted((DATA / "updates/backups").glob("*/index.json")):
        index = read(path)
        if index.get("state") in ("ready", "writing", "restoring") and not index.get("undone"):
            yield path.parent

def tracking():
    return local().get("tracking") is True

def settings():
    return read(ROOT / "gamekit.json")
