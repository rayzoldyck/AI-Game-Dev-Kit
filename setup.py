#!/usr/bin/env python3
"""Preview or apply a Game Kit installation. No downloads, commits or pushes."""
import argparse
import difflib
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
sys.dont_write_bytecode = True
from bundle import reviewed

KIT = Path(__file__).resolve().parent
VERSION = (KIT / "VERSION").read_text().strip()
MANIFEST = ".gamekit/managed.json"
HOOKS = {"Integrations/Codex/hooks.json": ".codex/hooks.json",
         "Integrations/Claude-Code/settings.json": ".claude/settings.json"}
LOCAL = "gamekit-local.json"
OLDEST = (1, 0, 0)

def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()

def package(data, engine, hooks):
    files = {}
    for name, content in data.items():
        if name.startswith("Core/"):
            files[Path(name).name] = content
        elif name.startswith("Tools/"):
            files[name] = content
        elif engine == "unity" and name.startswith("Engines/Unity/"):
            files[("" if name.endswith(".md") else "Tools/") + Path(name).name] = content
        elif hooks and name in HOOKS:
            files[HOOKS[name]] = content.replace(b"python3 -B", b"python -B") if os.name == "nt" else content
    return files

def target(root, name):
    path = root / name
    if root not in path.parents or path.resolve() != path or path.is_symlink():
        raise ValueError(f"Unsafe destination {name}")
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a regular file at {name}")
    return path

def read(path):
    return path.read_bytes() if path.exists() else None

def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()

def git(root, *cmd):
    return subprocess.check_output(["git", "-C", str(root), *cmd], text=True, encoding="utf-8").strip()

def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    os.chmod(tmp.name, path.stat().st_mode & 0o7777 if path.exists() else
             (0o600 if path.name == LOCAL else 0o755 if path.suffix == ".py" else 0o644))
    os.replace(tmp.name, path)

CODEX = ".codex/hooks.json"

def missing_events(content, expected):
    config = json.loads(content) if content is not None else {}
    events = config.get("hooks", {}) if isinstance(config, dict) else None
    if not isinstance(events, dict):
        raise ValueError("Expected a Codex hooks object")
    missing = []
    for event in expected:
        groups = events.get(event, [])
        if not isinstance(groups, list) or any(
            not isinstance(group, dict) or not isinstance(group.get("hooks"), list)
            for group in groups
        ):
            raise ValueError(f"Invalid Codex hook groups for {event}")
        if not any(isinstance(handler, dict) and handler.get("type") == "command"
                   and isinstance(handler.get("command"), str) and handler["command"].strip()
                   for group in groups for handler in group["hooks"]):
            missing.append(event)
    return config, missing

def repair_codex(config, missing, expected):
    events = config.setdefault("hooks", {})
    # Reuse a Windows Python launcher only. Never copy arbitrary shell commands.
    launchers = set()
    for event in expected:
        for group in events.get(event, []):
            for handler in group["hooks"]:
                if not isinstance(handler, dict):
                    continue
                command = handler.get("command")
                if isinstance(command, str) and "usage.py" in command:
                    match = re.match(r"^(py -3(?:\.\d+)?(?: -X utf8)?) -B ", command)
                    if match:
                        launchers.add(match[1])
    for event in missing:
        groups = expected[event]
        if len(launchers) == 1:
            for group in groups:
                for handler in group["hooks"]:
                    handler["command"] = re.sub(r"^python3? -B ", next(iter(launchers)) + " -B ", handler["command"])
        events.setdefault(event, []).extend(groups)
    return encode(config)

def check_source(root, prior):
    """Block unsupported starting points before anything is written."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", prior["version"]) or tuple(map(int, prior["version"].split("."))) < OLDEST:
        raise ValueError(f"Nothing was changed. Updates start from version {'.'.join(map(str, OLDEST))}. "
                         f"This project records {prior['version']}. Install the new version in a fresh folder and move your notes.")
    config = read(target(root, "gamekit.json"))
    engine = json.loads(config).get("engine") if config else prior["engine"]
    if engine != prior["engine"]:
        raise ValueError(f"Nothing was changed. gamekit.json says {engine}, but the kit was installed for {prior['engine']}. "
                         "Engine changes require a separate plan")

def main(update=False, archive=None, guard=None, install=None):
    parser = argparse.ArgumentParser(description=__doc__)
    if archive is None:
        parser.add_argument("project", type=Path)
    parser.add_argument("--apply", action="store_true", help="Write the previewed changes")
    parser.add_argument("--diff", action="store_true", help="Include text diffs of changed managed files")
    if update:
        parser.add_argument("--repair-codex-hooks", action="store_true",
                            help="Add missing Codex events when local tracking is enabled")
        parser.add_argument("--report", type=Path, help="Write the proposed changes and conflicts as JSON")
        parser.add_argument("--decisions", type=Path, help="JSON choices for files the owner changed")
        parser.add_argument("--accept-failures", action="store_true",
                            help="Update although checks already fail in the project. New failures still stop it")
    if not update:
        parser.add_argument("--profile", choices=["personal", "shareable"])
        parser.add_argument("--engine", help="Engine name, generic, or unity for the optional adapter")
        parser.add_argument("--tracking", action=argparse.BooleanOptionalAction, default=None)
        parser.add_argument("--auto-push", action=argparse.BooleanOptionalAction, default=None)
        parser.add_argument("--notes", type=Path, help="Existing dedicated external notes directory")
        parser.add_argument("--editor", type=Path, help="Installed Unity executable")
        parser.add_argument("--language", help="Local assistant language: en, uk, ru or another language name")
        parser.add_argument("--guided", action="store_true", help="Ask about engine, preferences and usage")
    args = parser.parse_args()
    data = reviewed()
    language = getattr(args, "language", None)
    guided = not update and args.guided
    if guided and not language:
        language = input("Which language? Якою мовою? На каком языке? [1 English / 2 Українська / 3 Русский / other name] ").strip()
    if language:
        language = {"1":"en", "2":"uk", "3":"ru", "english":"en", "українська":"uk", "русский":"ru",
                    "ukrainian":"uk", "russian":"ru"}.get(language.casefold(), language)
        if not re.fullmatch(r"[^\W\d_][^\d_]{0,39}", language) or not language.replace("-", "").replace(" ", "").isalpha():
            parser.error("Choose a language code or name")
    def say(en, uk, ru):
        return {"uk":uk, "ru":ru}.get(language, en)
    if guided:
        args.profile = input(say("Profile [shareable/personal, default shareable] ",
            "Профіль [shareable для друзів / personal для себе, типово shareable] ",
            "Профиль [shareable для друзей / personal для себя, по умолчанию shareable] ")).strip() or "shareable"
        if args.profile not in ("shareable", "personal"):
            parser.error("Unknown profile")
        answer = input(say("Allow local chat logs for usage and reminders? [y/N] ",
            "Дозволити читання локальних журналів чатів для статистики й нагадувань? [так/Ні] ",
            "Разрешить чтение локальных журналов чатов для статистики и напоминаний? [да/Нет] "))
        args.tracking = answer.strip().casefold() in ("y", "yes", "так", "да")

    root = archive.parent if archive else args.project.expanduser().resolve()
    installer_paths = {KIT, archive} if archive else set()
    if archive and KIT.parent != root:
        parser.error("Unexpected installer location")
    if root == KIT or KIT in root.parents or (not archive and root in KIT.parents) or root in (Path.home(), Path("/")):
        parser.error("Choose a separate project directory")
    initialized = (root / ".git").exists()
    if initialized:
        if (root / ".git").is_symlink():
            parser.error("Linked Git directory. Review the project first.")
        if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
            parser.error("Use the repository root")
        gitdir = Path(git(root, "rev-parse", "--absolute-git-dir"))
        common = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    else:
        if (root.exists() and any(p not in installer_paths for p in root.iterdir())) or any((p / ".git").exists() for p in root.parents):
            parser.error("Use an empty directory or initialize and review a separate Git repo first")
        gitdir = common = root / ".git"
    state = target(root, MANIFEST)
    local = target(gitdir, LOCAL)
    original = read(state)
    prior = json.loads(original or b"{}")
    if original is not None and (not isinstance(prior, dict) or not {"engine", "version", "managed", "hooks"} <= prior.keys()):
        parser.error("Unrecognized project manifest. Review before installing.")
    prefs = json.loads(read(local) or b"{}")
    if update and not prior:
        parser.error("No installation found")
    if prior and tuple(map(int, prior["version"].split("."))) > tuple(map(int, VERSION.split("."))):
        parser.error("Downgrades require a separate migration")
    if prior and not update and prior["version"] != VERSION:
        parser.error("Run update.py first")
    if update:
        check_source(root, prior)
        guard(root)
    if not prior and not getattr(args, "engine", None):
        args.engine = (input(say("Engine [generic] ", "Рушій [generic] ", "Движок [generic] ")).strip() if args.guided else "") or "generic"
    engine = prior.get("engine") or args.engine
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,62}", engine):
        parser.error("Use a short engine name")
    engine = engine.lower()
    if (getattr(args, "engine", None) or engine).lower() != engine:
        parser.error("Engine changes require a separate plan")
    if engine != "unity" and (root / "ProjectSettings/ProjectVersion.txt").exists() and not prior:
        parser.error("Detected Unity. Review the engine choice first.")
    if not update:
        profile = args.profile or prefs.get("profile", "shareable")
        changed = profile != prefs.get("profile")
        language = language or prefs.get("language")
        if changed:
            prefs = {}
        if language:
            prefs["language"] = language
            print("Language / Мова / Язык", language)
        prefs["profile"] = profile
        for key, default in (("tracking", profile == "personal"), ("auto_push", False)):
            choice = getattr(args, key)
            if choice is not None or changed:
                prefs[key] = default if choice is None else choice
        for field in ("notes", "editor"):
            value = getattr(args, field)
            if value:
                path = value.expanduser().resolve()
                if field == "notes" and (not path.is_dir() or path == root or root in path.parents):
                    parser.error("Use a dedicated external notes folder")
                if field == "editor" and not (path.is_file() and os.access(path, os.X_OK)):
                    parser.error("Choose an executable editor")
                prefs[field] = str(path)
    hooks = bool(prior.get("hooks") or (not update and prefs.get("tracking")))
    files = package(data, engine, hooks)
    if prior.get("hooks") and CODEX not in prior["managed"]:
        files.pop(CODEX, None)
    repair = update and args.repair_codex_hooks
    tracking = bool(prefs.get("tracking"))
    if repair and not tracking:
        parser.error("Enable local tracking before repairing Codex hooks")
    patch = None
    if tracking:
        codex = target(root, CODEX)
        current = read(codex)
        expected = json.loads(package(data, engine, True)[CODEX])["hooks"]
        config, missing = missing_events(current, expected)
        if missing and (update or current is not None):
            print("WARNING: Missing Codex hooks:", ", ".join(missing))
            if not repair:
                print("Preview with update.py PROJECT --repair-codex-hooks --diff")
        if repair and missing:
            patch = repair_codex(config, missing, expected)
            # Keep custom files outside template management on later updates.
            if patch != files.get(CODEX):
                files.pop(CODEX, None)
    hashes = {n: hashlib.sha256(v).hexdigest() for n,v in files.items()}
    old = prior.get("managed", {})
    changes, conflicts, asked, kept = {}, [], [], set()
    decisions = json.loads(args.decisions.read_text("utf-8")) if update and args.decisions else {}
    print(f"Kit {VERSION} | {root} | {engine} | {prefs.get('profile','shareable')}")
    print("Local tracking", bool(prefs.get("tracking")), "| push preference", bool(prefs.get("auto_push")),
          "| hooks in project", hooks)
    if not initialized:
        print("INIT Git main, no remote")
    def propose(path, content, managed=False):
        before = read(path)
        if patch is not None and path == codex and before != current:
            parser.error("Codex hooks changed during preview")
        if before == content:
            return
        if managed:
            name = path.relative_to(root).as_posix()
            if (before is None and name in old) or (before is not None and digest(before) != old.get(name)):
                yours, kit = digest(before), hashes[name]
                # Ask again only when the kit has a new version of a file the owner changed.
                if update and old.get(name) == kit and (before is not None or name in prior.get("kept", [])):
                    kept.add(name)
                    print("KEEP yours", name)
                    return
                choice = decisions.get(name, {})
                if (choice.get("yours"), choice.get("kit")) != (yours, kit) or choice.get("choice") not in ("mine", "new", "combined"):
                    conflicts.append(name)
                    asked.append(dict(name=name, yours=yours, kit=kit, content=content.decode()))
                    return
                if choice["choice"] != "new":
                    kept.add(name)
                if choice["choice"] == "mine":
                    print("KEEP yours", name)
                    return
                if choice["choice"] == "combined":
                    content = Path(choice["path"]).read_bytes()
                    if digest(content) != choice["combined"]:
                        parser.error(f"The combined version changed after review: {name}")
                    if content == before:
                        return
        print("ADD" if before is None else "UPDATE", path)
        if args.diff and (before is not None and managed or path == root / CODEX):
            print("".join(difflib.unified_diff((before or b"").decode().splitlines(True),
                  content.decode().splitlines(True), "installed", "proposed")), end="")
        changes[path] = before, content
    if patch is not None and CODEX not in files:
        propose(codex, patch)
    for name, content in sorted(files.items()):
        propose(target(root, name), content, not (name == CODEX and patch is not None))
    for name in sorted(old.keys() - files.keys()):
        print("RETAIN retired file for review", name)
    if not prior:
        seeds = {Path(n).name:v for n,v in data.items() if n.startswith("Templates/")}
        seeds["gamekit.json"] = encode(dict(engine=engine, commands={}, context_tokens=[100000,150000,200000],
                                           window_percent=85))
        for name, seed in seeds.items():
            path = target(root, name)
            if not path.exists():
                propose(path, seed)
            elif name == "gamekit.json" and json.loads(path.read_bytes()).get("engine") != engine:
                conflicts.append(name)
            else:
                print("KEEP", name)
    if not update:
        propose(local, encode(prefs))
    propose(state, encode(dict(version=VERSION, managed=hashes, engine=engine, hooks=hooks, kept=sorted(kept))))
    if update and args.report:
        args.report.write_bytes(encode(dict(version=VERSION, conflicts=asked, kept=sorted(kept), changes=[
            dict(name=p.relative_to(root).as_posix(), before=digest(b), after=digest(c),
                 mode=None if b is None else p.stat().st_mode & 0o7777) for p,(b,c) in changes.items()])))
        if not args.apply:
            return
    if conflicts:
        parser.error("No writes. Review local changes or collisions: " + ", ".join(conflicts))
    def verify_hooks():
        if tracking:
            _, absent = missing_events(read(codex), expected)
            if absent:
                print("WARNING: Still missing Codex hooks:", ", ".join(absent))
                # An owner who uses only Claude Code may have deleted this file and chosen to leave it out.
                left_out = CODEX in kept and read(codex) is None
                if repair or (CODEX in files and not left_out):
                    raise ValueError("Codex hook verification failed")
            else:
                print("Verified Codex hook commands:", ", ".join(expected))

    if not changes:
        verify_hooks()
        print("Already current")
        return args.apply
    if not args.apply:
        print(say("Preview only. Repeat with --apply after review.",
                  "Це попередній перегляд. Після перевірки повторіть команду з --apply.",
                  "Это предварительный просмотр. После проверки повторите команду с --apply."))
        return
    if install:
        install(root, local, prior["version"], VERSION, sorted(files), {p.relative_to(root).as_posix(): c for p, c in changes.items()},
                args.accept_failures, verify_hooks)
        print(len(changes), "files updated and checked. Review git status. No commit or push performed.")
        return True
    if engine == "unity" and root.is_dir():
        sys.path.insert(0, str(KIT / "Tools"))
        import workflow
        workflow.closed(root)
    if not initialized:
        root.mkdir(parents=True, exist_ok=True)
        if any(p not in installer_paths for p in root.iterdir()):
            parser.error("Target changed during preview")
        git(root, "init", "-b", "main")
    lock = common / "gamekit-writer"
    lock.mkdir()
    try:
        if any(read(p) != before or p.resolve() != p for p,(before,_) in changes.items()):
            raise ValueError("Target changed. Preview again.")
        for path, (_, content) in changes.items():
            replace(path, content)
        verify_hooks()
        print(len(changes), say("files applied. Review git status. No commit or push performed.",
            "файлів оновлено. Перевірте git status. Зміни не зафіксовано й не надіслано.",
            "файлов обновлено. Проверьте git status. Изменения не зафиксированы и не отправлены."))
    finally:
        lock.rmdir()
    return True

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
