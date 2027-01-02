#!/usr/bin/env python3
"""Update an installed kit as one transaction. Use --diff for the full patch.

The new files are tried in a separate copy, the old ones are backed up, and any failure puts the
old ones back. A copy of this file is saved beside each backup as recover.py. It needs only Python,
so it still works when the project's own tools are half written."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
sys.dont_write_bytecode = True

ACTIVE = ("ready", "writing", "restoring")
FIRST = ("Tools/project.py", "Tools/update_kit.py", "Tools/workflow.py")
LAST = ".gamekit/managed.json"
CONFIGS = (".claude/settings.json", ".codex/hooks.json")
MARGIN = 32 * 1024 * 1024
LIMIT = 900
SUITE = """
import json, sys, unittest
result = unittest.TextTestRunner(verbosity=0).run(unittest.defaultTestLoader.discover("Tools"))
bad = [test.id() for test, _ in result.failures + result.errors] + [t.id() for t in result.unexpectedSuccesses]
json.dump(sorted(set(bad)), open(sys.argv[1], "w"))
"""

class Busy(ValueError):
    """Another session holds the writer lock, so this update never started."""

def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()

def read(path):
    return path.read_bytes() if path.exists() else None

def mode(path):
    return stat.S_IMODE(path.stat().st_mode)

def group(path):
    """The group a file belongs to. For a file that is not there yet, the group this disk gives a new one."""
    if path.exists():
        return path.stat().st_gid
    with tempfile.TemporaryFile(dir=next(parent for parent in path.parents if parent.exists())) as file:
        return os.fstat(file.fileno()).st_gid

def target(root, name):
    path = root / name
    if root not in path.parents or path.resolve() != path or (path.exists() and not path.is_file()):
        raise ValueError(f"Unsafe path {name}")
    return path

def project(folder):
    return folder.parents[4] / folder.parents[2].name

def prefix(path, folder):
    return f".{path.name}.{folder.name}."

def put(path, data, mode, folder, owners=None):
    """Replace a file in one step. A power cut leaves the old or the new content, never a part.

    The temporary file is always a new one, so a file of the owner is never written over. For a project file,
    name its backup folder, otherwise None. That folder notes the temporary file, so recovery can tell it from the owner's files.
    A new file gets the group of its folder or account, so name the group in owners to keep another one."""
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=prefix(path, folder) if folder else f".{path.name}.")
    made = Path(name)
    try:
        with open(handle, "wb") as file:
            if folder:
                note = dict(name=made.relative_to(project(folder)).as_posix(), file=path.name, id=os.fstat(file.fileno()).st_ino)
                put(folder / "temporary.json", json.dumps(note).encode(), 0o644, None)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        if owners is not None and group(made) != owners:
            with contextlib.suppress(OSError):
                os.chown(made, -1, owners)  # Before the permissions, because this clears special bits.
            if group(made) != owners:
                raise ValueError(f"Your account or the disk cannot keep the group {owners} of {path.name}")
        made.chmod(mode)
        if mode & 0o7000 and stat.S_IMODE(made.stat().st_mode) != mode:
            raise ValueError(f"The disk cannot keep the permissions {mode:04o} of {path.name}")
        os.replace(made, path)
    except BaseException:
        made.unlink(missing_ok=True)
        raise
    if os.name != "nt":
        folder = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)

def load(folder):
    return json.loads((folder / "index.json").read_text(encoding="utf-8"))

def store(folder, index):
    put(folder / "index.json", (json.dumps(index, indent=2, sort_keys=True) + "\n").encode(), 0o644, None)

def backups(root):
    return root.parent / ".gamekit-data" / root.name / "updates/backups"

def python():
    return "python" if os.name == "nt" else "python3"

def advice(folder):
    return f'{python()} -B "{folder / "recover.py"}"'

def unfinished(root):
    """Stop new work while an earlier update is half done."""
    for path in sorted(backups(root).glob("*/index.json")):
        index = load(path.parent)
        if index.get("state") in ACTIVE and not index.get("undone"):
            raise ValueError("An earlier kit update stopped halfway. Nothing was changed now. "
                             f"Put the old files back first: {advice(path.parent)}")

@contextlib.contextmanager
def running(folder):
    """The system drops this lock when the process dies, so a live update is never mistaken for a dead one."""
    with (folder / "running").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError("This update is still running. Wait for it to finish.") from None
        yield

@contextlib.contextmanager
def writer(root, folder):
    """Hold the project's writer lock. Only a lock left by this same update may be taken over."""
    common = subprocess.check_output(["git", "-C", str(root), "rev-parse", "--path-format=absolute",
                                      "--git-common-dir"], text=True, encoding="utf-8").strip()
    lock = Path(common) / "gamekit-writer"
    owner = lock / "owner"
    try:
        lock.mkdir()
    except FileExistsError:
        if not owner.is_file() or owner.read_text(encoding="utf-8").splitlines()[:1] != [folder.name]:
            raise Busy("Another session is writing. Finish it and release its lock first.") from None
    owner.write_text(f"{folder.name}\nKit update. Files and backup: {folder}\n", encoding="utf-8")
    try:
        yield
    finally:
        owner.unlink(missing_ok=True)
        lock.rmdir()

def run(root, home, *args):
    env = dict(os.environ, PYTHONUTF8="1", CODEX_HOME=str(home / "codex"), CLAUDE_CONFIG_DIR=str(home / "claude"))
    try:
        return subprocess.run([sys.executable, "-B", *args], cwd=root, env=env, stdin=subprocess.DEVNULL, timeout=LIMIT,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, "", f"No result after {LIMIT} seconds")

def configs(root):
    """Check both assistants' project settings without starting an assistant."""
    found = set()
    for name in CONFIGS:
        data = read(root / name)
        if data is None:
            continue
        try:
            groups = [group for event in json.loads(data).get("hooks", {}).values() for group in event]
            commands = [hook.get("command", "") for group in groups for hook in group["hooks"]]
        except (ValueError, AttributeError, KeyError, TypeError):
            found.add(f"{name} cannot be read")
            continue
        if any("usage.py" in command for command in commands) and not (root / "Tools/usage.py").is_file():
            found.add(f"{name} calls a missing tool")
    return found

def health(root):
    """Name everything that fails now, so an old failure is never blamed on the update."""
    found = configs(root)
    with tempfile.TemporaryDirectory() as home:
        result = Path(home) / "tests.json"
        start = run(root, Path(home), "Tools/workflow.py", "--help")
        if start.returncode:
            found.add("Tools/workflow.py does not start")
        suite = run(root, Path(home), "-c", SUITE, str(result))
        if result.is_file():
            found.update(json.loads(result.read_text()))
        else:
            found.add("The Tools tests did not finish: " + (suite.stderr.strip() or "no message")[-300:])
    return found

def workspace(root):
    """The project's own check covers the writer lock, an open Unity editor and the Git root."""
    with tempfile.TemporaryDirectory() as home:
        result = run(root, Path(home), "Tools/workflow.py", "check")
    if result.returncode:
        raise ValueError("Nothing was changed. The project check stops the update: "
                         + (result.stderr.strip() or result.stdout.strip())[-500:])

def room(root, changes):
    """Check disk space and permissions before the first write."""
    need = MARGIN + 3 * sum(len(before or b"") + len(after) for before, after in changes.values())
    for place in {root, root.parent, Path(tempfile.gettempdir())}:
        if shutil.disk_usage(place).free < need:
            raise ValueError(f"Nothing was changed. The update needs {need // 2**20} MB free at {place}.")
    blocked = []
    for name in changes:
        path = target(root, name)
        folder = next(parent for parent in path.parents if parent.exists())
        if not os.access(folder, os.W_OK) or (path.exists() and not os.access(path, os.W_OK)):
            blocked.append(name)
    if blocked:
        raise ValueError("Nothing was changed. No permission to write: " + ", ".join(blocked))

def rehearse(root, managed, changes, prefs):
    """Build the result in a separate project and test it there first."""
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp).resolve() / "project"
        stage.mkdir()
        subprocess.run(["git", "init", "-q", str(stage)], check=True, capture_output=True)
        for name in {*managed, *changes, "gamekit.json", "ProjectSettings/ProjectVersion.txt"}:
            data = changes[name][1] if name in changes else read(root / name)
            if data is not None:
                (stage / name).parent.mkdir(parents=True, exist_ok=True)
                (stage / name).write_bytes(data)
        (stage / ".git/gamekit-local.json").write_bytes(read(prefs) or b"{}")
        workspace(stage)
        return health(stage)

def prepare(root, version, new, changes):
    """Save everything needed to go back, and prove it can be read, before the first write."""
    plan = [dict(name=name, before=digest(before), after=digest(after), mode=mode(root / name) if before is not None else None,
                 group=group(root / name))
            for name, (before, after) in changes.items()]
    made = sorted({parent.relative_to(root).as_posix() for name in changes for parent in (root / name).parents
                   if root in parent.parents and not parent.exists()})
    # Clients up to 1.9.0 write their own backup first. Use that one, so a single undo is enough.
    newest = max(backups(root).glob("*/index.json"), default=None)
    found = load(newest.parent) if newest else {}
    facts = [[change[key] for key in ("name", "before", "after")] for change in plan]
    if (not found.get("undone") and "state" not in found and
            [[change.get(key) for key in ("name", "before", "after")] for change in found.get("changes", [])] == facts):
        folder = newest.parent
    else:
        folder = backups(root) / (time.strftime("%Y%m%d-%H%M%S-") + f"{time.time_ns() % 10**9:09d}")
        folder.mkdir(parents=True)
    for name, (before, _) in changes.items():
        if before is not None:
            copy = folder / "files" / name
            copy.parent.mkdir(parents=True, exist_ok=True)
            put(copy, before, 0o644, None)
    put(folder / "recover.py", Path(__file__).read_bytes(), 0o755, None)
    # Freed before going back, so a full disk cannot block the way back.
    put(folder / "reserve", b"\0" * (2**20 + 2 * max(len(before or b"") for before, _ in changes.values())), 0o644, None)
    check_copies(folder, plan)
    # Windows and some external disks do not keep permissions, so a difference there proves nothing.
    modes = os.name != "nt" and (mode(folder / "recover.py"), mode(folder / "reserve")) == (0o755, 0o644)
    store(folder, dict(kind="update", version=version, to=new, changes=plan, made=made, modes=modes, state="ready"))
    return folder

def check_copies(folder, plan):
    bad = [c["name"] for c in plan if c["before"] is not None and digest(read(folder / "files" / c["name"])) != c["before"]]
    if bad:
        raise ValueError("The saved copies are damaged: " + ", ".join(bad))

def first_mode(name):
    """The permissions of a file that the update adds."""
    return 0o755 if name.endswith(".py") else 0o644

def condition(path, modes):
    """What a file is now: its content and, where the disk keeps them, its permissions and group."""
    return (digest(read(path)), *((mode(path), group(path)) if modes else (None, None))) if path.exists() else (None, None, None)

def versions(change, modes):
    """The conditions this update knows: the old file and the new one. An update keeps the permissions and group of a file it replaces."""
    kept = change["mode"] if change["before"] is not None else first_mode(change["name"])
    return [(content, *((kept, change["group"]) if modes and content is not None else (None, None)))
            for content in (change["before"], change["after"])]

def edited(root, plan, modes):
    """Find the files that are neither the old nor the new version. Changed permissions or a changed group count as an edit."""
    found = {change["name"]: condition(target(root, change["name"]), modes) for change in plan}
    return {c["name"]: found[c["name"]] for c in plan if found[c["name"]] not in versions(c, modes)}

def detail(change, now, modes):
    """Say so when the owner changed only the permissions or the group, because the content gives no hint."""
    same = [known for known in versions(change, modes) if known[0] == now[0]]
    return "" if not same else " (only its group)" if same[0][1] == now[1] else " (only its permissions)"

def tidy(root, folder, changes):
    """Remove the temporary file of an interrupted write if it is provably still that file: the same one on the disk,
    empty or with content this update knows. Anything else may be the owner's."""
    record = folder / "temporary.json"
    if not record.exists():
        return
    note = json.loads(record.read_text(encoding="utf-8"))
    made = root / note["name"]
    known = {digest(b"")} | {change[key] for change in changes if (root / change["name"]) == made.with_name(note["file"])
                             for key in ("before", "after")}
    if made.is_file() and not made.is_symlink() and made.stat().st_ino == note["id"] and digest(read(made)) in known:
        made.unlink()
    record.unlink()

def strays(root, folder, changes):
    """Files named like this update's temporary ones that nobody can prove are not the owner's."""
    paths = [root / change["name"] for change in changes]
    return sorted(found.relative_to(root).as_posix() for path in paths if path.parent.is_dir()
                  for found in path.parent.iterdir() if found.name.startswith(prefix(path, folder)))

def put_back(root, folder, keep=(), replace=()):
    """Return to the state before the update. Safe to repeat. Stops before touching a later edit."""
    index = load(folder)
    plan, modes = [change for change in index["changes"] if change["name"] not in keep], index.get("modes", os.name != "nt")
    check_copies(folder, plan)
    later = edited(root, plan, modes)
    undecided = [c["name"] + detail(c, later[c["name"]], modes) for c in plan if c["name"] in later and c["name"] not in replace]
    if undecided:
        undo = " --undo" if index.get("state") == "done" else ""
        raise ValueError("These files changed after the update, so nothing was put back: " + ", ".join(undecided)
                         + ". Decide for each file. Add --keep NAME to leave it as it is now, or --replace NAME to save a copy "
                         f"beside the backup and put the old file back. Add every choice to this one command:\n{advice(folder)}{undo}")
    (folder / "reserve").unlink(missing_ok=True)
    for name in later:
        if read(root / name) is None:
            continue  # The owner deleted it, so there is nothing to copy.
        copy = folder / "edited" / f"{time.time_ns()}" / name
        copy.parent.mkdir(parents=True)
        put(copy, read(root / name), mode(root / name), None, group(root / name))
    store(folder, dict(index, state="restoring"))
    tidy(root, folder, index["changes"])
    for change in plan:
        path = target(root, change["name"])
        now, (old, new) = condition(path, modes), versions(change, modes)
        if now == old:
            continue
        if now != later.get(change["name"], new):
            raise ValueError(f"{change['name']} changed during recovery. Run the recovery again.")
        if change["before"] is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            put(path, (folder / "files" / change["name"]).read_bytes(), change["mode"], folder, change["group"])
    for name in reversed(index.get("made", [])):
        if (root / name).is_dir() and not any((root / name).iterdir()):
            (root / name).rmdir()
    wrong = [c["name"] for c in plan if condition(root / c["name"], modes) != versions(c, modes)[0]]
    if wrong:
        raise ValueError("These files are still not as before: " + ", ".join(wrong))
    (folder / "temporary.json").unlink(missing_ok=True)
    store(folder, dict(index, state="restored", undone=True))
    return index["version"]

def write(root, folder, changes):
    """Write the tools that can report an unfinished update first, and the version record last."""
    index = load(folder)
    store(folder, dict(index, state="writing"))
    order = sorted(changes, key=lambda name: (name == LAST, name not in FIRST, FIRST.index(name) if name in FIRST else 0, name))
    for name in order:
        before, after = changes[name]
        path = target(root, name)
        if read(path) != before:
            raise ValueError(f"{name} changed during the update")
        path.parent.mkdir(parents=True, exist_ok=True)
        put(path, after, mode(path) if before is not None else first_mode(name), folder, group(path))

def verify(root, changes, known, prefs, settings, extra):
    wrong = [name for name, (_, after) in changes.items() if read(root / name) != after]
    if wrong:
        raise ValueError("Files differ from the new version: " + ", ".join(wrong))
    extra()
    new = health(root) - known
    if new:
        raise ValueError("New failures after the update: " + ", ".join(sorted(new)))
    if read(prefs) != settings:
        raise ValueError("Local language or tracking settings changed during the update")

def accept(known, allowed, command):
    if known and not allowed:
        raise ValueError("Nothing was changed. These checks already fail in your project, before any update:\n  "
                         + "\n  ".join(sorted(known)) + "\nFix them and try again. To update anyway and keep them as "
                         "known failures, the owner can run:\n" + command)

def go_back(root, folder, version, error):
    reason = str(error) or type(error).__name__
    try:
        put_back(root, folder)
    except (OSError, ValueError) as problem:
        raise ValueError(f"The update stopped: {reason}\nYour files could not all be put back: {problem}\n"
                         f"Nothing is lost. The old files are in {folder}\nThen run: {advice(folder)}") from error
    raise ValueError(f"The update stopped: {reason}\nVersion {version} was put back and checked. "
                     f"Copies of the old files: {folder}") from error

def install(root, prefs, version, new, managed, changes, allowed, extra):
    """Write the reviewed changes, or leave the project exactly as it was."""
    room(root, changes)
    workspace(root)
    known = health(root)
    accept(known, allowed, " ".join([python(), "-B", f'"{Path(__file__).resolve()}"',
                                     *(f'"{arg}"' for arg in sys.argv[1:]), "--accept-failures"]))
    broken = rehearse(root, managed, changes, prefs) - known
    if broken:
        raise ValueError("Nothing was changed. The new version failed its trial run in a separate copy: " + ", ".join(sorted(broken)))
    settings = read(prefs)
    try:
        folder = prepare(root, version, new, changes)
    except OSError as error:
        raise ValueError(f"Nothing was changed. The backup could not be saved: {error}") from error
    try:
        with running(folder), writer(root, folder):
            try:
                write(root, folder, changes)
                verify(root, changes, known, prefs, settings, extra)
                store(folder, dict(load(folder), state="done"))
            except BaseException as error:
                go_back(root, folder, version, error)
    except Busy:
        store(folder, dict(load(folder), state="restored", undone=True))
        raise
    for name in ("reserve", "temporary.json"):
        (folder / name).unlink(missing_ok=True)
    print("Old files are saved in", folder)
    if known:
        print("Known failures from before the update:", ", ".join(sorted(known)))

def recover():
    parser = argparse.ArgumentParser(description="Put back the files from before this kit update.")
    parser.add_argument("--keep", action="append", default=[], metavar="NAME", help="Leave this file as it is now")
    parser.add_argument("--replace", action="append", default=[], metavar="NAME",
                        help="Save a copy of this changed file beside the backup, then put the old one back")
    parser.add_argument("--undo", action="store_true", help="Also go back from a finished update")
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    root = project(folder)
    index = load(folder)
    unknown = {*args.keep, *args.replace} - {change["name"] for change in index["changes"]}
    if unknown:
        raise ValueError("Nothing was changed. Not part of this update: " + ", ".join(sorted(unknown)))
    both = sorted({*args.keep} & {*args.replace})
    if both:
        raise ValueError("Nothing was changed. Choose either --keep or --replace for: " + ", ".join(both))
    if index.get("undone"):
        print("Nothing to do. This update was already put back.")
        return
    if index.get("state") not in ACTIVE and not args.undo:
        raise ValueError("This update finished. Add --undo to go back from it.")
    with running(folder), writer(root, folder):
        print("Back on", put_back(root, folder, args.keep, args.replace))
    if args.keep:
        print("Left as they are now:", ", ".join(args.keep))
    left = strays(root, folder, index["changes"])
    if left:
        print("Not deleted, because they may be yours. Check these files:", ", ".join(left))

def main():
    if sys.version_info < (3, 10):
        raise ValueError("Use Python 3.10 or newer. Nothing was changed.")
    if Path(__file__).name == "recover.py":
        recover()
    else:
        from setup import main as plan
        plan(update=True, guard=unfinished, install=install)

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
