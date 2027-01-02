"""Run a release ZIP from inside the target game directory."""
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import sys
import zipfile


def checked_contents(archive):
    with zipfile.ZipFile(archive) as z:
        prefix = archive.stem + "/"
        manifest = "release-manifest.json"
        index = z.read(prefix + manifest)
        expected = json.loads(index)
        if (len(z.namelist()) != len(expected) + 2 or
                set(z.namelist()) != {"__main__.py", prefix + manifest} | {prefix + n for n in expected}):
            raise ValueError("Unexpected ZIP contents")
        files = {manifest: index}
        for name, digest in expected.items():
            if not all(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", part) for part in name.split("/")):
                raise ValueError("Unsafe ZIP path")
            entry = z.getinfo(prefix + name)
            if not stat.S_ISREG(entry.external_attr >> 16):
                raise ValueError("Expected a regular release file")
            data = z.read(entry)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Release checksum mismatch: {name}")
            files[name] = data
        if files["__main__.py"] != z.read("__main__.py"):
            raise ValueError("Launcher mismatch")
        if prefix != "AI-Game-Dev-Kit-" + files["VERSION"].decode().strip() + "/":
            raise ValueError("Keep the original release ZIP name")
        return files


def check_stage(stage, files, complete):
    dirs = {parent for name in files for parent in Path(name).parents}
    for path in stage.rglob("*"):
        name = path.relative_to(stage)
        if path.resolve() != path or path.is_symlink():
            raise ValueError(f"Linked installer path: {path}")
        if path.is_dir() and name in dirs:
            continue
        if not path.is_file() or name.as_posix() not in files or path.read_bytes() != files[name.as_posix()]:
            raise ValueError(f"Unexpected installer file. Preserved: {path}")
    if complete and any(not (stage / name).is_file() for name in files):
        raise ValueError("Installer contents changed during verification")


def main():
    sys.dont_write_bytecode = True
    root = Path.cwd().resolve()
    archive = Path(sys.argv[0]).absolute()
    if (archive.is_symlink() or archive.resolve().parent != root or not archive.is_file()
            or root in (Path.home().resolve(), Path(root.anchor))):
        raise ValueError("Run the release ZIP from the root of your game folder")
    archive = archive.resolve()
    if not re.fullmatch(r"AI-Game-Dev-Kit-\d+\.\d+\.\d+\.zip", archive.name):
        raise ValueError("Use the versioned release ZIP with its original name")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    files = checked_contents(archive)
    stage = root / (".gamekit-install-" + digest[:16])
    def check_untracked():
        if (root / ".git").exists() and subprocess.check_output(
                ["git", "ls-files", "--", archive.name, stage.name], cwd=root).strip():
            raise ValueError("The installer can only clean up untracked release files")
    check_untracked()
    marker = stage / ".installer-owner"
    owner = (archive.name + "\n" + digest + "\n").encode()
    if stage.exists() or stage.is_symlink():
        if stage.resolve() != stage or marker.resolve() != marker or not marker.is_file() or marker.read_bytes() != owner:
            raise ValueError(f"Installer folder collision. Preserved: {stage}")
    else:
        stage.mkdir(mode=0o700)
        with marker.open("xb") as f:
            f.write(owner)
    inventory = dict(files, **{marker.name: owner})
    check_stage(stage, inventory, complete=False)
    for name, data in files.items():
        path = stage / name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(data)
    sys.path.insert(0, str(stage))
    import setup
    apply = setup.main(archive=archive)
    if not apply:
        print(f"Preview kept {archive.name} and {stage.name}. Repeat with --apply after review.")
        return
    print("Verifying the installed workspace and tools.", flush=True)
    subprocess.run([sys.executable, "-B", "Tools/workflow.py", "check"], cwd=root, check=True)
    subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "Tools"], cwd=root, check=True)
    state = json.loads((root / setup.MANIFEST).read_text())
    managed = setup.package(files, state["engine"], state["hooks"])
    for name, data in managed.items():
        if setup.target(root, name).read_bytes() != data:
            raise ValueError(f"Installed file changed during verification: {name}")
    check_untracked()
    check_stage(stage, inventory, complete=True)
    if archive.resolve() != archive or hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise ValueError("ZIP changed during installation. Preserving installer files")
    for name in files:
        (stage / name).unlink()
    directories = {parent for name in files for parent in (stage / name).parents if stage in parent.parents}
    for path in sorted(directories, key=lambda p: len(p.parts), reverse=True):
        path.rmdir()
    marker.unlink()
    stage.rmdir()
    archive.unlink()
    print("Installation verified. Removed the release ZIP and temporary installer folder.")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
