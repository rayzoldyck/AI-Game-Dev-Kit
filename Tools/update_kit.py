#!/usr/bin/env python3
"""Update the kit on request, with a choice for every file you changed. Nothing runs in the background."""
import argparse
import contextlib
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
sys.dont_write_bytecode = True
from project import ROOT, DATA, git_path, local, read, settings, unfinished

REPO = "rayzoldyck/AI-Game-Dev-Kit"
STATE = ROOT / ".gamekit/managed.json"
LEFT = ROOT / ".gamekit/left.json"
WORK = DATA / "updates"
CURRENT = WORK / "current.json"
BACKUPS = WORK / "backups"
LIMIT = 20 * 1024 * 1024
CHOICES = ("mine", "new", "combined")

def say(en, uk, ru):
    return {"uk": uk, "ru": ru}.get(local().get("language"), en)

def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()

def number(version):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Unexpected version")
    return tuple(map(int, version.split(".")))

def target(name):
    path = ROOT / name
    if ROOT not in path.parents or path.resolve() != path or (path.exists() and not path.is_file()):
        raise ValueError(f"Unsafe path {name}")
    return path

def content(name):
    path = target(name)
    return path.read_bytes() if path.exists() else None

def beside(path, data):
    """Write the new content next to the file, with the same group and permissions. The file itself stays as it is."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    made, old = Path(tmp.name), path.stat() if path.exists() else None
    try:
        if old and made.stat().st_gid != old.st_gid:
            with contextlib.suppress(OSError):
                os.chown(made, -1, old.st_gid)  # Before the permissions, because this clears special bits.
            if made.stat().st_gid != old.st_gid:
                raise ValueError(f"Your account or the disk cannot keep the group {old.st_gid} of {path.name}, so it was not replaced")
        made.chmod(old.st_mode & 0o7777 if old else 0o755 if path.suffix == ".py" else 0o644)
    except BaseException:
        made.unlink()
        raise
    return made

def save(path, data):
    os.replace(beside(path, data), path)

def save_json(path, value):
    save(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())

@contextlib.contextmanager
def writing():
    if settings().get("engine") == "unity":
        from workflow import closed
        closed()
    lock = git_path("--git-common-dir") / "gamekit-writer"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("Another session is writing. Finish it and release its lock first.") from None
    try:
        yield
    finally:
        lock.rmdir()

def installed():
    state = read(STATE)
    if not state:
        raise ValueError("Updates are off for this project. Run rejoin first." if LEFT.is_file() else "No kit installation found")
    return state

def fetch(url):
    # Only the public address is requested. Nothing about the project is sent.
    request = urllib.request.Request(url, headers={"User-Agent": "AI-Game-Dev-Kit"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Unexpected download size")
    return data

def latest():
    tag = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest"))["tag_name"]
    number(tag[1:])
    return tag[1:]

def filename(version):
    return f"AI-Game-Dev-Kit-{version}.zip"

def download(version):
    path = WORK / "releases" / filename(version)
    if not path.is_file():
        url = f"https://github.com/{REPO}/releases/download/v{version}/{path.name}"
        data = fetch(url)
        if fetch(url + ".sha256").decode().split() != [digest(data), path.name]:
            raise ValueError("The download is damaged. Nothing was changed. Try again later.")
        save(path, data)
    return path

def unpack(archive):
    with zipfile.ZipFile(archive) as z:
        prefix = archive.stem + "/"
        index = z.read(prefix + "release-manifest.json")
        expected = json.loads(index)
        if sorted(z.namelist()) != sorted(["__main__.py", prefix + "release-manifest.json"] + [prefix + n for n in expected]):
            raise ValueError("Unexpected release contents")
        files = {"release-manifest.json": index}
        for name, checksum in expected.items():
            entry = z.getinfo(prefix + name)
            if (not all(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", part) for part in name.split("/"))
                    or not stat.S_ISREG(entry.external_attr >> 16) or entry.file_size > LIMIT):
                raise ValueError("Unsafe release file")
            files[name] = z.read(entry)
            if digest(files[name]) != checksum:
                raise ValueError(f"Damaged release file: {name}")
    if archive.name != filename(files["VERSION"].decode().strip()):
        raise ValueError("Keep the original release ZIP name")
    return files

def kit_update(folder, *args):
    env = dict(os.environ, PYTHONUTF8="1")
    result = subprocess.run([sys.executable, "-B", str(folder / "kit/update.py"), str(ROOT), *map(str, args)],
                            env=env, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise ValueError(result.stderr.strip() or "The update stopped")
    return result.stdout

def show(before, after, old, new):
    print("".join(line if line.endswith("\n") else line + "\n" for line in difflib.unified_diff(
        before.decode("utf-8", "replace").splitlines(True), after.decode("utf-8", "replace").splitlines(True), old, new)))

def news(changelog, version):
    parts = re.split(r"(?m)^## (\d+\.\d+\.\d+)\s*$", changelog)
    for title, body in zip(parts[1::2], parts[2::2]):
        if number(title) > number(version):
            print(f"{title}: {body.strip()}\n")

def original(name, state, offline):
    """Find the kit's earlier text by its recorded hash, so both sets of changes can be combined."""
    try:
        path = WORK / "releases" / filename(state["version"])
        if not path.is_file():
            if offline:
                return None
            path = download(state["version"])
        return next((data for data in unpack(path).values() if digest(data) == state["managed"].get(name)), None)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        return None

def draft(folder, item, state, offline):
    """Save your version, the new one and a combined draft next to each other."""
    place = folder / "conflicts" / item["name"]
    yours, new = content(item["name"]), item["content"].encode()
    save(place / "new", new)
    if yours is None:
        return place
    save(place / "yours", yours)
    base = original(item["name"], state, offline)
    if base is not None:
        save(place / "original", base)
        merged = subprocess.run(["git", "merge-file", "-p", "-L", "yours", "-L", "original", "-L", "new kit",
                                 "yours", "original", "new"], cwd=place, capture_output=True)
        if 0 <= merged.returncode < 128:
            save(place / "combined", merged.stdout)
    return place

def overlaps(data):
    return re.search(rb"(?m)^(?:<<<<<<<|>>>>>>>) ", data) is not None

def current():
    data = read(CURRENT)
    folder = WORK / data["folder"] if data else None
    if not folder or not (folder / "report.json").is_file():
        raise ValueError("Run preview first")
    return folder, read(folder / "report.json"), read(folder / "decisions.json")

def describe(folder, item):
    name, place = item["name"], folder / "conflicts" / item["name"]
    if item["yours"] is None:
        print(say(f"\nYOU DELETED {name}. mine: leave it out. new: restore it.",
                  f"\nВИ ВИДАЛИЛИ {name}. mine: не повертати. new: відновити.",
                  f"\nВЫ УДАЛИЛИ {name}. mine: не возвращать. new: восстановить."))
        return
    print(say(f"\nYOU CHANGED {name}. Your version and the new kit version:",
              f"\nВИ ЗМІНИЛИ {name}. Ваша версія та нова версія набору:",
              f"\nВЫ ИЗМЕНИЛИ {name}. Ваша версия и новая версия набора:"))
    show((place / "yours").read_bytes(), (place / "new").read_bytes(), "yours", "new kit")
    both = place / "combined"
    if not both.is_file():
        print("No automatic combination. To combine, write the result to", both)
    elif overlaps(both.read_bytes()):
        print("Both changed the same lines. To combine, resolve the marked lines in", both)
    else:
        print("A combined draft is ready for review:", both)

def choose(name, choice):
    folder, report, decisions = current()
    item = next((c for c in report["conflicts"] if c["name"] == name), None)
    if item is None or choice not in CHOICES:
        raise ValueError("Name a file from the preview and choose mine, new or combined")
    yours = content(name)
    if digest(yours) != item["yours"]:
        raise ValueError(f"{name} changed after the preview. Preview again.")
    decision = dict(choice=choice, yours=item["yours"], kit=item["kit"])
    if choice == "combined":
        path = folder / "conflicts" / name / "combined"
        if yours is None or not path.is_file():
            raise ValueError(f"There is no combined version yet. Write it to {path}")
        data = path.read_bytes()
        if overlaps(data):
            raise ValueError(f"Resolve the marked lines first: {path}")
        show(yours, data, "yours", "combined")
        decision.update(path=str(path), combined=digest(data))
    decisions[name] = decision
    save_json(folder / "decisions.json", decisions)
    left = [c["name"] for c in report["conflicts"] if c["name"] not in decisions]
    print(name, "->", choice, "| still to decide:", ", ".join(left) or "none")

def ask():
    folder, report, decisions = current()
    for item in report["conflicts"]:
        while item["name"] not in decisions:
            describe(folder, item)
            answer = input(say("Choose mine, new or combined (Enter to stop) ",
                               "Оберіть mine (моя), new (нова) або combined (обидві), Enter щоб зупинитися ",
                               "Выберите mine (моя), new (новая) или combined (обе), Enter чтобы остановиться ")).strip().lower()
            if not answer:
                raise ValueError("Nothing was changed. Files still need your choice.")
            try:
                choose(item["name"], answer)
            except ValueError as error:
                print(error)
            decisions = current()[2]

def preview(archive):
    state = installed()
    offline = archive is not None
    if archive is None:
        version = latest()
        if number(version) <= number(state["version"]):
            print("Already current", state["version"])
            return
        archive = download(version)
    archive = archive.expanduser().resolve()
    files = unpack(archive)
    version = files["VERSION"].decode().strip()
    if number(version) <= number(state["version"]):
        print("Already current", state["version"])
        return
    WORK.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=WORK, prefix=version + "-"))
    for name, data in files.items():
        save(folder / "kit" / name, data)
    kit_update(folder, "--report", folder / "report.json")
    report = read(folder / "report.json")
    print(f"Update {state['version']} -> {version}\n")
    news(files["CHANGELOG.md"].decode(), state["version"])
    for change in report["changes"]:
        print("ADD" if change["before"] is None else "UPDATE", change["name"])
    for name in report["kept"]:
        print("KEEP yours", name)
    for item in report["conflicts"]:
        draft(folder, item, state, offline)
        describe(folder, item)
    save(WORK / "releases" / archive.name, archive.read_bytes())
    save_json(CURRENT, dict(folder=folder.name))
    if report["conflicts"]:
        print("Ask the owner about each file, then run: choose --file NAME --keep mine|new|combined")
    print("Preview only. Your game and project notes are untouched. Run apply after the owner's GO.")

def backup(kind, version, changes):
    folder = BACKUPS / (time.strftime("%Y%m%d-%H%M%S-") + f"{time.time_ns() % 10**9:09d}")
    for change in changes:
        before = content(change["name"])
        if digest(before) != change["before"]:
            raise ValueError(f"{change['name']} changed after the preview. Preview again.")
        if before is not None:
            save(folder / "files" / change["name"], before)
    save_json(folder / "index.json", dict(kind=kind, version=version, changes=changes))
    return folder

def reviewed(report, final):
    """The installed changes must be the previewed ones. Only files the owner decided about may differ."""
    asked = {item["name"] for item in report["conflicts"]} | {".gamekit/managed.json"}
    shown, now = ({c["name"]: (c["before"], c["after"]) for c in r["changes"] if c["name"] not in asked} for r in (report, final))
    if final["conflicts"] or shown != now:
        raise ValueError("Files changed after the preview. Preview again.")

def apply(accept):
    state = installed()
    folder, report, decisions = current()
    if sys.stdin.isatty():
        ask()
        decisions = current()[2]
    undecided = [c["name"] for c in report["conflicts"] if c["name"] not in decisions]
    if undecided:
        raise ValueError("Nothing was changed. Ask the owner about: " + ", ".join(undecided))
    save_json(folder / "decisions.json", decisions)
    kit_update(folder, "--decisions", folder / "decisions.json", "--report", folder / "final.json")
    final = read(folder / "final.json")
    reviewed(report, final)
    # The new release tests itself in a copy, saves the old files, writes, checks and goes back if anything fails.
    extra = ["--accept-failures"] if accept else []
    done = kit_update(folder, "--decisions", folder / "decisions.json", "--apply", *extra)
    print(f"Updated {state['version']} -> {final['version']}")
    print("\n".join(line for line in done.splitlines() if line.startswith(("Old files", "Known failures"))))
    CURRENT.unlink()
    shutil.rmtree(folder)
    print("Checks passed. No commit or push performed. Review git status, or run undo to go back.")

def go_back(folder, *args):
    """Each backup carries its own recovery program, so a broken tool here cannot break it."""
    if settings().get("engine") == "unity":
        from workflow import closed
        closed()
    if subprocess.run([sys.executable, "-B", str(folder / "recover.py"), *args]).returncode:
        raise ValueError("See the message above. Your files and their backup are still there.")

def paired(options):
    """Bind every choice to its own file, in the order typed. An unclear order is refused, never guessed."""
    kinds = "".join("f" if option == "--file" else "k" for option, _ in options)
    values = [value for _, value in options]
    if re.fullmatch("(fk)+|(kf)+", kinds):
        pairs = [tuple(values[at:at + 2] if kinds[0] == "f" else values[at:at + 2][::-1]) for at in range(0, len(values), 2)]
    elif not kinds:
        pairs = []
    else:
        raise ValueError("Nothing was changed. Every named file needs its own choice. Write one --keep after each --file, for example: "
                         "--file AUDIT.md --keep mine --file Tools/run.py --keep new")
    if len(set(pairs)) != len({name for name, _ in pairs}):
        raise ValueError("Nothing was changed. One file has two different choices")
    return dict(pairs)

def recover(options):
    choices = paired(options)
    if "combined" in choices.values():
        raise ValueError("Nothing was changed. Use --keep mine to leave a changed file, or --keep new to save a copy and put the old file back")
    folder = next(unfinished(), None)
    if folder is None:
        print("No unfinished update")
        return
    go_back(folder, *(part for name, choice in choices.items() for part in ("--replace" if choice == "new" else "--keep", name)))

def undo():
    folders = [p for p in sorted(BACKUPS.glob("*/index.json"), reverse=True) if not read(p).get("undone")]
    if not folders:
        raise ValueError("No update to undo")
    index = read(folders[0])
    if (folders[0].parent / "recover.py").is_file():
        go_back(folders[0].parent, "--undo")
        return
    changed = [c["name"] for c in index["changes"] if digest(content(c["name"])) not in (c["before"], c["after"])]
    if changed:
        raise ValueError("Nothing was changed. You edited these files after the update: " + ", ".join(changed))
    with writing():
        ready = {}
        try:  # Prepare every file first, so one that cannot keep its group stops the undo before anything changes.
            for change in index["changes"]:
                path, saved = target(change["name"]), folders[0].parent / "files" / change["name"]
                ready[path] = None if change["before"] is None else beside(path, saved.read_bytes())
            for path, made in ready.items():
                os.replace(made, path) if made else path.unlink(missing_ok=True)
        finally:
            for made in filter(None, ready.values()):
                made.unlink(missing_ok=True)
    save_json(folders[0], dict(index, undone=True))
    print("Back on", index["version"])

def leave():
    installed()
    with writing():
        os.replace(STATE, LEFT)
    print("Updates are off. All rules, tools and notes stay and are yours. Run rejoin to get updates again.")

def rejoin():
    if STATE.is_file() or not LEFT.is_file():
        raise ValueError("This project already gets updates" if STATE.is_file() else "No earlier kit installation found")
    with writing():
        os.replace(LEFT, STATE)
    print("Updates are on again, from version", installed()["version"])

def remove(confirm):
    record = STATE if STATE.is_file() else LEFT
    managed = read(record).get("managed")
    if not managed:
        raise ValueError("No kit installation found")
    present = {name: data for name in sorted(managed) if (data := content(name)) is not None}
    delete = {name: data for name, data in present.items() if digest(data) == managed[name]}
    yours = sorted(present.keys() - delete.keys())
    hooks = [n for n in yours if n in (".claude/settings.json", ".codex/hooks.json") and b"usage.py" in present[n]]
    if hooks:
        raise ValueError("You changed these hook files and they still call the kit. Remove its usage.py entries first: " + ", ".join(hooks))
    delete[record.relative_to(ROOT).as_posix()] = record.read_bytes()
    for name, data in delete.items():
        print("DELETE", name, len(data), "bytes")
    for name in yours:
        print("KEEP yours", name)
    print("KEEP your game, project notes and gamekit.json. A copy of every deleted file is saved in", BACKUPS)
    code = digest(json.dumps({n: digest(d) for n, d in delete.items()}, sort_keys=True).encode())[:8]
    if confirm != code:
        if confirm:
            raise ValueError("Nothing was deleted. The list changed or the code is wrong.")
        print(f"ARE YOU SURE? Nothing was deleted yet. After the owner's yes run: remove --confirm {code}")
        return
    saved = backup("remove", read(record)["version"], [dict(name=n, before=digest(d), after=None) for n, d in delete.items()])
    with writing():
        for name in delete:
            target(name).unlink()
        for folder in sorted({p for n in delete for p in (ROOT / n).parents if ROOT in p.parents}, reverse=True):
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
    print("Removed the kit. Copies are in", saved)

class Ordered(argparse.Action):
    """Remember --file and --keep in the order typed, so a choice stays with its file."""

    def __call__(self, parser, args, value, option=None):
        args.options = [*args.options, ("--" + self.dest, value)]

def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "preview", "choose", "apply", "undo", "recover", "leave", "rejoin", "remove"])
    parser.add_argument("--zip", type=Path, help="Preview a release ZIP you downloaded yourself")
    parser.add_argument("--file", help="File to decide about. Repeat it with its own --keep during recover", action=Ordered)
    parser.add_argument("--keep", choices=CHOICES, action=Ordered,
                        help="For choose: your version, the new one or the combined one. For recover: mine leaves the file as it is now, "
                             "new saves a copy of it and puts the old file back")
    parser.add_argument("--confirm", help="Code printed by remove")
    parser.add_argument("--accept-failures", action="store_true",
                        help="Apply although checks already fail in your project. New failures still stop it")
    parser.set_defaults(options=[])
    args = parser.parse_args()
    if args.action == "recover":
        return recover(args.options)
    half = next(unfinished(), None)
    if half:
        raise ValueError(f"A kit update stopped halfway. Its backup folder is {half}\nRun recover first.")
    if args.action == "check":
        version, newest = installed()["version"], latest()
        print("Installed", version, "| newest", newest, "|",
              "update available" if number(newest) > number(version) else "up to date")
    elif args.action == "preview":
        preview(args.zip)
    elif args.action == "choose":
        if sorted(option for option, _ in args.options) != ["--file", "--keep"]:
            raise ValueError("Nothing was recorded. Choose one file at a time: choose --file NAME --keep mine|new|combined")
        choose(dict(args.options)["--file"], dict(args.options)["--keep"])
    elif args.action == "remove":
        remove(args.confirm)
    elif args.action == "apply":
        apply(args.accept_failures)
    else:
        {"undo": undo, "leave": leave, "rejoin": rejoin}[args.action]()

if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError as exc:
        sys.exit(f"Cannot reach GitHub. Nothing was changed. {exc}")
    except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
