import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT))
import bundle

class InstallTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.project = self.root / "New Game"
        self.env = dict(os.environ, PYTHONUTF8="1", CODEX_HOME=str(self.root / "codex"),
                        CLAUDE_CONFIG_DIR=str(self.root / "claude"))

    def cmd(self, *args, ok=True, stdin="", cwd=KIT):
        proc = subprocess.run(args, cwd=cwd, env=self.env, input=stdin, text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(proc.returncode == 0, ok, proc.stderr + proc.stdout)
        return proc.stdout

    def install(self, *args, **kwargs):
        return self.cmd(sys.executable, "-B", "setup.py", self.project, "--engine", "generic", *args, **kwargs)

    def update(self, *args, **kwargs):
        return self.cmd(sys.executable, "-B", "update.py", self.project, *args, **kwargs)

    def tool(self, *args, **kwargs):
        return self.cmd(sys.executable, "-B", *args, cwd=self.project, **kwargs)

    def test_dry_run_and_default_profile(self):
        self.install()
        self.assertFalse(self.project.exists())
        self.install("--apply")
        self.assertFalse((self.project / ".codex").exists())
        self.assertFalse((self.project / "UNITY.md").exists())
        self.assertEqual(json.loads((self.project / ".git/gamekit-local.json").read_text()),
                         {"tracking": False, "profile": "shareable", "auto_push": False})
        self.assertIn("Already current", self.update("--apply"))
        self.tool("Tools/usage.py", "collect", ok=False)
        self.assertFalse((self.root / ".gamekit-data").exists())

    def test_personal_opt_out_and_hook_consent(self):
        self.install("--profile", "personal", "--apply")
        for name in (".claude/settings.json", ".codex/hooks.json"):
            self.assertIn("Stop", json.loads((self.project / name).read_text())["hooks"])
        self.assertIn("Scanned 0", self.tool("Tools/usage.py", "collect"))
        self.install("--no-tracking", "--apply")
        self.tool("Tools/usage.py", "collect", ok=False)
        self.assertEqual(self.tool("Tools/usage.py","hook","--assistant","Codex",stdin="{}").strip(), "{}")

    def test_unmanaged_windows_hook_repair(self):
        self.install("--apply")
        local = self.project / ".git/gamekit-local.json"
        local.write_text(json.dumps(dict(json.loads(local.read_text()), tracking=True)))
        path = self.project / ".codex/hooks.json"
        path.parent.mkdir()
        command = 'py -3.12 -X utf8 -B C:/Projects/Game/Tools/usage.py hook --assistant "Codex"'
        group = {"hooks": [{"type": "command", "command": command, "timeout": 30}]}
        original = {"hooks": {k: [group] for k in ("SessionStart", "UserPromptSubmit", "Stop", "PreToolUse")},
                    "description": "Keep this"}
        path.write_text(json.dumps(original))
        before = path.read_bytes()
        self.assertIn("SessionEnd, Interrupt", self.update("--apply"))
        self.assertIn("SessionEnd", self.update("--repair-codex-hooks", "--diff"))
        self.assertEqual(before, path.read_bytes())
        self.assertIn("Verified Codex", self.update("--repair-codex-hooks", "--apply"))
        result = json.loads(path.read_bytes())
        for event in ("SessionEnd", "Interrupt"):
            handler = result["hooks"].pop(event)[0]["hooks"][0]
            self.assertEqual(handler["timeout"], 3)
            self.assertTrue(handler["command"].startswith("py -3.12 -X utf8 -B "))
        self.assertEqual(result, original)
        self.assertFalse((self.project / ".claude").exists())
        self.assertIn("Already current", self.update("--repair-codex-hooks", "--apply"))
        self.assertIn("Already current", self.update("--apply"))

    def test_repair_requires_tracking(self):
        self.install("--apply")
        self.update("--repair-codex-hooks", "--apply", ok=False)
        self.assertFalse((self.project / ".codex").exists())

    def test_managed_hook_repair_and_invalid_input(self):
        self.assertIn("Verified Codex", self.install("--tracking", "--apply"))
        path = self.project / ".codex/hooks.json"
        data = json.loads(path.read_bytes())
        data["hooks"]["Interrupt"] = []
        data["hooks"]["Stop"][0]["hooks"][0]["command"] = "custom"
        path.write_text(json.dumps(data))
        self.update("--apply", ok=False)
        self.update("--repair-codex-hooks", "--apply")
        self.assertIn("Already current", self.update("--apply"))
        self.assertEqual(json.loads(path.read_bytes())["hooks"]["Stop"], data["hooks"]["Stop"])
        path.write_text('{"hooks": null}')
        self.update("--repair-codex-hooks", "--apply", ok=False)
        self.assertEqual(path.read_text(), '{"hooks": null}')

    def test_conflict_and_preserved_notes(self):
        self.install("--apply")
        status = self.project / "STATUS.md"
        status.write_text("Player feedback")
        rules = self.project / "CLAUDE.md"
        rules.write_text("Custom")
        self.assertIn("KEEP yours CLAUDE.md", self.update("--apply"))
        self.assertEqual(rules.read_text(), "Custom")
        path = self.project / ".gamekit/managed.json"
        state = json.loads(path.read_text())
        state["managed"]["CLAUDE.md"] = "earlier kit version"
        path.write_text(json.dumps(state))
        self.update("--apply", ok=False)
        self.assertEqual(status.read_text(), "Player feedback")
        self.assertEqual(rules.read_text(), "Custom")

    def test_preview_and_apply_upgrade(self):
        self.install("--apply")
        path = self.project / ".gamekit/managed.json"
        old = json.loads(path.read_text())
        old["version"] = "0.9.0"
        old["managed"]["AUDIT.md"] = hashlib.sha256(b"previous").hexdigest()
        path.write_text(json.dumps(old))
        (self.project / "AUDIT.md").write_text("previous")
        (self.project / "PROJECT.md").write_text("Keep my rules")
        self.assertIn("-previous", self.update("--diff"))
        self.assertEqual((self.project / "AUDIT.md").read_text(), "previous")
        self.update("--apply")
        self.assertEqual((self.project / "PROJECT.md").read_text(), "Keep my rules")
        self.assertEqual((self.project / "AUDIT.md").read_bytes(), (KIT / "Core/AUDIT.md").read_bytes())

    def test_existing_project_collision_blocks_all_writes(self):
        self.cmd("git","init","-b","main",self.project)
        (self.project / "AGENTS.md").write_text("My rules")
        self.install("--apply", ok=False)
        self.assertFalse((self.project / "CLAUDE.md").exists())
        self.assertEqual((self.project / "AGENTS.md").read_text(),"My rules")

    def test_link_escape_blocked(self):
        self.cmd("git","init","-b","main",self.project)
        try:
            (self.project / "Tools").symlink_to(self.root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.install("--apply",ok=False)
        self.assertFalse((self.root / "usage.py").exists())

    def test_lock_and_notes(self):
        vault = self.root / "Notes"
        vault.mkdir()
        self.install("--notes",vault,"--apply")
        self.tool("Tools/workflow.py","acquire","--session","first","--task","test")
        self.tool("Tools/workflow.py","review","--session","other",ok=False)
        self.tool("Tools/workflow.py","review","--session","first")
        self.tool("Tools/workflow.py","release","--session","other",ok=False)
        self.install("--tracking","--apply",ok=False)
        self.tool("Tools/workflow.py","notes","--session","first")
        self.tool("Tools/workflow.py","release","--session","first")
        self.assertEqual(len(list(vault.glob("*.md"))),1)

    def project_zip(self):
        self.project.mkdir(exist_ok=True)
        name = "AI-Game-Dev-Kit-" + (KIT / "VERSION").read_text().strip() + ".zip"
        archive = self.project / name
        self.cmd(sys.executable, "-B", "bundle.py", archive)
        return archive

    def zip_install(self, archive, *args, ok=True):
        return self.tool("-I", archive.name, *args, ok=ok)

    def test_project_zip_preview_then_verified_cleanup(self):
        archive = self.project_zip()
        self.zip_install(archive)
        stage, = self.project.glob(".gamekit-install-*")
        self.assertFalse((self.project / ".git").exists())
        self.assertTrue(archive.is_file())
        self.assertIn("Installation verified", self.zip_install(archive, "--apply"))
        self.assertFalse(archive.exists())
        self.assertFalse(stage.exists())
        self.assertTrue((self.project / ".gamekit/managed.json").is_file())

    def test_project_zip_failed_verification_and_retry(self):
        self.cmd("git", "init", "-b", "main", self.project)
        archive = self.project_zip()
        notes = self.project / "PROJECT.md"
        notes.write_text("My existing game")
        tools = self.project / "Tools"
        tools.mkdir()
        fail = tools / "test_project.py"
        fail.write_text("raise RuntimeError('verification fixture')\n")
        self.zip_install(archive, "--apply", ok=False)
        stage, = self.project.glob(".gamekit-install-*")
        self.assertTrue(archive.is_file())
        fail.write_text("")
        self.zip_install(archive, "--apply")
        self.assertFalse(stage.exists())
        self.assertFalse(archive.exists())
        self.assertEqual(notes.read_text(), "My existing game")
        self.assertTrue(fail.exists())

    def test_project_zip_interrupted_verification_preserves_installer(self):
        self.cmd("git", "init", "-b", "main", self.project)
        archive = self.project_zip()
        tools = self.project / "Tools"
        tools.mkdir()
        interrupt = tools / "test_interrupt.py"
        interrupt.write_text("raise KeyboardInterrupt()\n")
        self.zip_install(archive, "--apply", ok=False)
        stage, = self.project.glob(".gamekit-install-*")
        self.assertTrue(archive.is_file())
        self.assertTrue((stage / "setup.py").is_file())
        interrupt.write_text("")
        self.zip_install(archive, "--apply")
        self.assertFalse(archive.exists())

    def test_project_zip_interrupted_before_apply_and_extra_files(self):
        archive = self.project_zip()
        self.zip_install(archive, "--guided", ok=False)  # EOF at the first question.
        stage, = self.project.glob(".gamekit-install-*")
        extra = stage / "my-notes.txt"
        extra.write_text("keep")
        self.zip_install(archive, "--apply", ok=False)
        self.assertTrue(archive.is_file())
        self.assertEqual(extra.read_text(), "keep")
        extra.unlink()
        self.zip_install(archive, "--apply")
        self.assertFalse(stage.exists())

    def test_packaging(self):
        archive = self.root / "bundle.zip"
        self.cmd(sys.executable,"-B","bundle.py",archive)
        with zipfile.ZipFile(archive) as z:
            self.assertEqual({Path(*Path(p).parts[1:]).as_posix() for p in z.namelist() if p != "__main__.py"},
                             set(bundle.FILES) | {bundle.INDEX})
            self.assertIsNone(z.testzip())
            z.extractall(self.root / "expanded")
        extracted, = (p for p in (self.root / "expanded").iterdir() if p.is_dir())
        self.install("--guided","--apply",stdin="1\nshareable\nn\n",cwd=extracted)
        self.assertTrue((self.project / "AGENTS.md").is_file())
        (extracted / "README.md").write_text("unreviewed")
        with self.assertRaises(ValueError):
            bundle.reviewed(extracted)

    def test_installed_hook_commands_and_project_isolation(self):
        archive = self.root / "source.zip"
        self.cmd(sys.executable, "-B", "bundle.py", archive)
        with zipfile.ZipFile(archive) as z:
            z.extractall(self.root / "expanded")
        kit, = (p for p in (self.root / "expanded").iterdir() if p.is_dir())
        self.install("--profile", "personal", "--apply", cwd=kit)
        project = str(self.project)
        self.env["CLAUDE_PROJECT_DIR"] = project
        codex = Path(self.env["CODEX_HOME"]) / "sessions/rollout-test.jsonl"
        claude = (Path(self.env["CLAUDE_CONFIG_DIR"]) / "projects" /
                  re.sub(r"[^a-zA-Z0-9]", "-", project) / "s.jsonl")
        stamp = "2026-01-01T00:00:00Z"
        codex_rows = [
            {"type":"session_meta", "payload":{"id":"s","cwd":project}},
            {"type":"event_msg", "payload":{"type":"task_started","turn_id":"a"}},
            {"type":"turn_context", "payload":{"model":"coding","effort":"high"}},
            {"type":"token_usage_record", "payload":{"response_id":"r","turn_id":"a",
             "turn_token_usage":{"input_tokens":155000}, "usage":{"input_tokens":155000}}},
            {"type":"event_msg", "payload":{"type":"task_complete","turn_id":"a"}}]
        claude_rows = [
            {"type":"user","promptId":"a","cwd":project,"message":{"content":"fixture"}},
            {"type":"assistant","cwd":project,"effort":"medium","message":{"id":"b","model":"assistant",
             "usage":{"input_tokens":10,"cache_read_input_tokens":155000,"cache_creation_input_tokens":10}}},
            {"type":"system","subtype":"turn_duration","durationMs":200}]
        for path, events, config in [(codex,codex_rows,".codex/hooks.json"),
                                      (claude,claude_rows,".claude/settings.json")]:
            path.parent.mkdir(parents=True)
            path.write_text("".join(json.dumps(dict(row,timestamp=stamp))+"\n" for row in events))
            hooks = json.loads((self.project/config).read_text())["hooks"]
            for kind, expected in (("Stop","systemMessage"),("UserPromptSubmit","hookSpecificOutput")):
                event = dict(hook_event_name=kind,session_id="s",cwd=project,transcript_path=str(path))
                command = hooks[kind][0]["hooks"][0]["command"]
                response = subprocess.run(command, shell=True, input=json.dumps(event), cwd=self.project, env=self.env, capture_output=True, text=True, check=True).stdout
                self.assertIn(expected,json.loads(response))
        report = self.tool("Tools/usage.py","report","--work")
        self.assertEqual(sorted(json.loads(line)["input"] for line in report.splitlines()), [155000,155020])
        self.project = self.root / "Other Game"
        self.install("--tracking", "--apply", cwd=kit)
        self.tool("Tools/usage.py","collect")
        self.assertIn("No matching",self.tool("Tools/usage.py","report"))

    def test_named_engine_and_custom_commands(self):
        self.cmd(sys.executable, "-B", "setup.py", self.project, "--engine", "Godot", "--apply")
        path = self.project / "gamekit.json"
        config = json.loads(path.read_text())
        self.assertEqual(config["engine"], "godot")
        self.assertFalse((self.project / "Tools/unity.py").exists())
        config["commands"]["test"] = ["{python}", "-c", "print(123)"]
        path.write_text(json.dumps(config))
        self.tool("Tools/workflow.py", "acquire", "--session", "a", "--task", "test")
        result = self.tool("Tools/workflow.py", "run", "--session", "a", "--job", "test")
        self.assertIn("123", result)
        self.tool("Tools/workflow.py", "release", "--session", "a")

    def test_language_is_local_and_preserved(self):
        self.install("--guided","--apply",stdin="2\nshareable\nні\n")
        self.assertEqual(self.tool("Tools/workflow.py","language").strip(),"uk")
        self.assertNotIn("language", (self.project / "gamekit.json").read_text())
        out = self.install("--guided","--apply",stdin="3\nshareable\nнет\n")
        self.assertIn("Профиль",out)
        self.assertEqual(self.tool("Tools/workflow.py","language").strip(),"ru")
        self.update("--apply")
        self.assertEqual(self.tool("Tools/workflow.py","language").strip(),"ru")
        self.install("--language","Polski","--apply")
        self.assertEqual(self.tool("Tools/workflow.py","language").strip(),"Polski")

    def release(self, version, edits):
        """Package a newer kit with the given text changes."""
        kit = self.root / ("kit-" + version)
        for name in bundle.FILES:
            path = kit / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((KIT / name).read_bytes())
        notes = (kit / "CHANGELOG.md").read_text(encoding="utf-8").split("\n", 1)[1]
        edits = dict(edits, VERSION=version + "\n", **{"CHANGELOG.md": f"# Release history\n\n## {version}\n\nNews {version}\n" + notes})
        for name, text in edits.items():
            (kit / name).write_bytes(text.encode())
        (kit / bundle.INDEX).write_text(json.dumps(
            {n: hashlib.sha256((kit / n).read_bytes()).hexdigest() for n in bundle.FILES}))
        archive = self.root / f"AI-Game-Dev-Kit-{version}.zip"
        self.cmd(sys.executable, "-B", "bundle.py", archive, cwd=kit)
        return archive

    def kit(self, *args, **kwargs):
        return self.tool("Tools/update_kit.py", *args, **kwargs)

    def stopped(self, *args):
        proc = subprocess.run([sys.executable, "-B", "Tools/update_kit.py", *map(str, args)], cwd=self.project,
                              env=self.env, input="", text=True, encoding="utf-8", capture_output=True)
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)
        return proc.stderr

    def snapshot(self):
        return {p.relative_to(self.project).as_posix(): p.read_bytes() for p in self.project.rglob("*")
                if p.is_file() and ".git" not in p.relative_to(self.project).parts}

    def ready(self):
        """Install the current kit and remember its release, as a downloaded update does."""
        self.install("--apply")
        version = (KIT / "VERSION").read_text().strip()
        path = self.root / ".gamekit-data/New Game/updates/releases" / f"AI-Game-Dev-Kit-{version}.zip"
        path.parent.mkdir(parents=True)
        self.cmd(sys.executable, "-B", "bundle.py", path)
        (self.project / "game.txt").write_text("my game")
        (self.project / "PROJECT.md").write_text("my notes")
        return (KIT / "Core/AUDIT.md").read_text(encoding="utf-8")

    def test_kit_update_without_conflicts_and_undo(self):
        audit = self.ready()
        before = self.snapshot()
        archive = self.release("9.0.0", {"Core/AUDIT.md": audit + "New check\n"})
        self.assertIn("Run preview first", self.stopped("apply"))
        shown = self.kit("preview", "--zip", archive)
        for text in ("News 9.0.0", "UPDATE AUDIT.md", "Preview only"):
            self.assertIn(text, shown)
        self.assertNotIn("UPDATE PROJECT.md", shown)
        self.assertEqual(self.snapshot(), before)
        self.assertIn("Checks passed", self.kit("apply"))
        self.assertEqual((self.project / "AUDIT.md").read_text(encoding="utf-8"), audit + "New check\n")
        self.assertEqual((self.project / "PROJECT.md").read_text(), "my notes")
        self.assertIn("Already current", self.kit("preview", "--zip", archive))
        (self.project / "AUDIT.md").write_text("later work")
        self.assertIn("AUDIT.md", self.stopped("undo"))
        self.assertEqual((self.project / "AUDIT.md").read_text(), "later work")
        (self.project / "AUDIT.md").write_bytes((audit + "New check\n").encode())
        self.kit("undo")
        self.assertEqual(self.snapshot(), before)
        self.assertIn("No update to undo", self.stopped("undo"))

    def test_kit_update_asks_about_every_changed_file(self):
        audit = self.ready()
        names = ("AUDIT.md", "BUGFIX.md", "TESTING.md")
        old = {n: (KIT / "Core" / n).read_text(encoding="utf-8") for n in names}
        mine = {n: text + "My rule\n" for n, text in old.items()}
        for name, text in mine.items():
            (self.project / name).write_bytes(text.encode())
        (self.project / "HANDOVER.md").unlink()
        handover = (KIT / "Core/HANDOVER.md").read_text(encoding="utf-8")
        first = self.release("9.0.0", dict({"Core/" + n: "Kit rule\n" + old[n] for n in names},
                                          **{"Core/HANDOVER.md": handover + "Kit rule\n"}))
        before = self.snapshot()
        shown = self.kit("preview", "--zip", first)
        for name in names:
            self.assertIn("YOU CHANGED " + name, shown)
        self.assertIn("YOU DELETED HANDOVER.md", shown)
        self.assertIn("TESTING.md", self.stopped("apply"))
        self.kit("choose", "--file", "AUDIT.md", "--keep", "mine")
        self.kit("choose", "--file", "BUGFIX.md", "--keep", "new")
        self.assertIn("+Kit rule", self.kit("choose", "--file", "TESTING.md", "--keep", "combined"))
        self.assertIn("HANDOVER.md", self.stopped("apply"))
        self.assertEqual(self.snapshot(), before)
        self.kit("choose", "--file", "HANDOVER.md", "--keep", "mine")
        self.kit("apply")
        self.assertEqual((self.project / "AUDIT.md").read_text(encoding="utf-8"), mine["AUDIT.md"])
        self.assertEqual((self.project / "BUGFIX.md").read_text(encoding="utf-8"), "Kit rule\n" + old["BUGFIX.md"])
        self.assertEqual((self.project / "TESTING.md").read_text(encoding="utf-8"), "Kit rule\n" + mine["TESTING.md"])
        self.assertFalse((self.project / "HANDOVER.md").exists())
        # The kit did not change these files again, so there is nothing to ask.
        same = {"Core/" + n: "Kit rule\n" + old[n] for n in names}
        same["Core/HANDOVER.md"] = handover + "Kit rule\n"
        shown = self.kit("preview", "--zip", self.release("9.0.1", same))
        self.assertNotIn("YOU ", shown)
        self.assertIn("KEEP yours AUDIT.md", shown)
        self.kit("apply")
        self.assertEqual((self.project / "AUDIT.md").read_text(encoding="utf-8"), mine["AUDIT.md"])
        self.assertFalse((self.project / "HANDOVER.md").exists())
        shown = self.kit("preview", "--zip", self.release("9.0.2", dict(same, **{"Core/AUDIT.md": "Newer\n" + audit})))
        self.assertIn("YOU CHANGED AUDIT.md", shown)
        self.assertNotIn("YOU CHANGED TESTING.md", shown)
        self.assertNotIn("YOU DELETED", shown)

    def test_kit_update_overlapping_edits_and_late_changes(self):
        self.ready()
        path = self.project / "AUDIT.md"
        path.write_text("mine\n")
        self.kit("preview", "--zip", self.release("9.0.0", {"Core/AUDIT.md": "kit\n"}))
        self.assertIn("Resolve the marked lines", self.stopped("choose", "--file", "AUDIT.md", "--keep", "combined"))
        both, = (self.root / ".gamekit-data").rglob("conflicts/AUDIT.md/combined")
        both.write_text("mine and kit\n")
        self.kit("choose", "--file", "AUDIT.md", "--keep", "combined")
        both.write_text("changed after review\n")
        self.assertIn("changed after review", self.stopped("apply"))
        self.kit("choose", "--file", "AUDIT.md", "--keep", "combined")
        path.write_text("late edit\n")
        self.assertIn("Preview again", self.stopped("apply"))
        self.assertEqual(path.read_text(), "late edit\n")
        path.write_text("mine\n")
        lock = self.project / ".git/gamekit-writer"
        lock.mkdir()
        self.stopped("apply")
        self.assertEqual(path.read_text(), "mine\n")
        lock.rmdir()
        self.kit("apply")
        self.assertEqual(path.read_text(), "changed after review\n")

    def test_kit_leave_keeps_everything_and_rejoin(self):
        self.ready()
        (self.project / "CLAUDE.md").write_text("my rules")
        before = self.snapshot()
        self.kit("leave")
        after = self.snapshot()
        self.assertEqual(before.pop(".gamekit/managed.json"), after.pop(".gamekit/left.json"))
        self.assertEqual(before, after)
        self.tool("Tools/workflow.py", "check")
        archive = self.release("9.0.0", {})
        self.assertIn("rejoin", self.stopped("preview", "--zip", archive))
        self.kit("rejoin")
        self.assertIn("9.0.0", self.kit("preview", "--zip", archive))

    def test_reinstall_after_deleting_the_record(self):
        self.install("--apply")
        (self.project / ".gamekit/managed.json").unlink()
        self.install("--apply")
        self.assertTrue((self.project / ".gamekit/managed.json").is_file())

    def test_kit_remove_needs_the_shown_code_and_keeps_your_files(self):
        self.ready()
        (self.project / "TESTING.md").write_text("my tests")
        before = self.snapshot()
        shown = self.kit("remove")
        self.assertIn("ARE YOU SURE?", shown)
        self.assertIn("KEEP yours TESTING.md", shown)
        self.stopped("remove", "--confirm", "wrong")
        self.assertEqual(self.snapshot(), before)
        self.kit("remove", "--confirm", shown.split("--confirm ")[1].strip())
        left = self.snapshot()
        self.assertEqual({n: before[n] for n in left}, left)
        for name in ("game.txt", "PROJECT.md", "TESTING.md", "STATUS.md", "gamekit.json"):
            self.assertIn(name, left)
        self.assertFalse((self.project / "Tools").exists() or (self.project / "CLAUDE.md").exists())
        saved, = (self.root / ".gamekit-data").rglob("backups/*/files/CLAUDE.md")
        self.assertEqual(saved.read_bytes(), before["CLAUDE.md"])

    def test_kit_remove_stops_for_changed_hooks(self):
        self.install("--tracking", "--apply")
        path = self.project / ".claude/settings.json"
        path.write_text(json.dumps(dict(json.loads(path.read_text()), mine=True)))
        self.assertIn(".claude/settings.json", self.stopped("remove"))

    def test_kit_download_is_checked(self):
        self.ready()
        archive = self.release("9.0.0", {})
        script = """
import hashlib, pathlib, sys
sys.path.insert(0, "Tools")
import update_kit as u
data = pathlib.Path(sys.argv[1]).read_bytes()
seen = []
def fetch(url):
    seen.append(url)
    if url.endswith("latest"):
        return b'{"tag_name": "v9.0.0"}'
    if url.endswith(".sha256"):
        return (hashlib.sha256(data).hexdigest() + "  AI-Game-Dev-Kit-9.0.0.zip").encode()
    return data + sys.argv[2].encode()
u.fetch = fetch
try:
    u.preview(None)
except ValueError as error:
    print(error)
assert all(url.startswith(("https://api.github.com/repos/", "https://github.com/")) and "Game/" not in url for url in seen), seen
"""
        self.assertIn("damaged", self.tool("-c", script, archive, "x"))
        self.assertIn("Update", self.tool("-c", script, archive, ""))
        damaged = self.root / "bad" / archive.name
        damaged.parent.mkdir()
        with zipfile.ZipFile(archive) as source, zipfile.ZipFile(damaged, "w") as out:
            for entry in source.infolist():
                out.writestr(entry, source.read(entry) + (b"x" if entry.filename.endswith("AUDIT.md") else b""))
        self.assertIn("Damaged release file", self.stopped("preview", "--zip", damaged))

    def test_privacy_patterns(self):
        for value in ("/" + "Users/" + "owner/game", "person" + "@" + "mail.invalid",
                      "sk-" + "test" * 6, "api_key" + '="value"'):
            self.assertIsNotNone(bundle.PRIVATE.search(value))

if __name__ == "__main__":
    unittest.main()
