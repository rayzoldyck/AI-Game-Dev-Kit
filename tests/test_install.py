import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote
import zipfile

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT))
import bundle

ADDED = "Tools/test_reminders.py"  # Any kit file serves as one that the update adds.

class Project(unittest.TestCase):
    """A disposable game, its own assistant folders and releases to install."""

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

    def pin(self):
        """Name an editor nobody has, so the compiler checks run once in the Tools suite and not inside every update."""
        path = self.project / "ProjectSettings/ProjectVersion.txt"
        path.parent.mkdir()
        path.write_text("m_EditorVersion: 0.0.0f0\n")

    def earlier(self):
        """Turn the installation into one from an older kit, which lacks one of today's files. Write exact bytes, because
        text mode changes line endings on Windows and the record would no longer match."""
        path = self.project / ".gamekit/managed.json"
        old = json.loads(path.read_text())
        old["version"] = "1.9.0"
        for name in ("Tools/workflow.py", "Tools/context.py", "Tools/test_workflow.py"):
            (self.project / name).write_bytes(b"import unittest\n" if "test_" in name else b"print('earlier')\n")
            old["managed"][name] = hashlib.sha256((self.project / name).read_bytes()).hexdigest()
        (self.project / ADDED).unlink()
        del old["managed"][ADDED]
        path.write_text(json.dumps(old))

    def ready(self):
        """Install the current kit and remember its release, as a downloaded update does."""
        self.install("--apply")
        version = (KIT / "VERSION").read_text().strip()
        path = self.root / ".gamekit-data/New Game/updates/releases" / f"AI-Game-Dev-Kit-{version}.zip"
        path.parent.mkdir(parents=True)
        self.cmd(sys.executable, "-B", "bundle.py", path)
        (self.project / "game.txt").write_text("my game")
        self.pin()
        (self.project / "PROJECT.md").write_text("my notes")
        return (KIT / "Core/AUDIT.md").read_text(encoding="utf-8")

class InstallTests(Project):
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
        self.pin()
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
        self.pin()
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
        self.pin()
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
        self.pin()
        path = self.project / ".gamekit/managed.json"
        old = json.loads(path.read_text())
        old["version"] = "1.0.0"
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

    def test_handover_shows_records_in_new_and_updated_projects(self):
        """The kit prints the records for the assistant. It neither judges them nor runs a tool the project owns."""
        for engine in ("generic", "unity"):
            with self.subTest(engine):
                self.project = self.root / f"Game {engine}"
                self.cmd(sys.executable, "-B", "setup.py", self.project, "--engine", engine, "--apply")
                self.assertIn("M0 is current.", self.tool("Tools/workflow.py", "handover"))
                self.pin()
                self.earlier()
                mine, ran = self.project / "Tools/handover.py", self.root / "ran"
                own = f"open({str(ran)!r}, 'w')\n".encode()
                mine.write_bytes(own)
                (self.project / "STATUS.md").write_text("M0 триває.\n\nНаш план: узгодити задум.\n", encoding="utf-8")
                self.update("--apply", "--accept-failures")
                self.tool("Tools/workflow.py", "acquire", "--session", "first", "--task", "test")
                for args in (["handover"], ["review", "--session", "first"]):
                    self.assertIn("Наш план: узгодити задум.", self.tool("Tools/workflow.py", *args))
                self.assertEqual(mine.read_bytes(), own)
                self.assertFalse(ran.exists())

    def test_new_kit_file_arrives_with_the_update_and_leaves_with_undo(self):
        self.install("--apply")
        self.pin()
        self.earlier()
        self.assertIn(f"ADD {self.project / ADDED}", self.update("--diff"))
        self.update("--apply")
        self.assertEqual((self.project / ADDED).read_bytes(), (KIT / ADDED).read_bytes())
        self.kit("undo")
        self.assertFalse((self.project / ADDED).exists())
        self.assertEqual((self.project / "Tools/workflow.py").read_bytes(), b"print('earlier')\n")

    def test_own_file_with_the_name_of_a_new_kit_file_is_kept(self):
        self.install("--apply")
        self.pin()
        self.earlier()
        mine, own = self.project / ADDED, b"import unittest\n# my own file\n"
        mine.write_bytes(own)
        before = self.snapshot()
        self.update("--apply", ok=False)
        self.assertEqual(self.snapshot(), before)
        report, choices = self.root / "report.json", self.root / "choices.json"
        self.update("--report", report)
        item, = json.loads(report.read_text())["conflicts"]
        self.assertEqual(item["name"], ADDED)
        choices.write_text(json.dumps({ADDED: dict(choice="mine", yours=item["yours"], kit=item["kit"])}))
        self.update("--decisions", choices, "--apply")
        self.assertEqual(mine.read_bytes(), own)
        self.kit("undo")
        self.assertEqual(mine.read_bytes(), own)

    def test_texts_stay_readable_without_utf8_settings(self):
        """Windows redirects output in an older encoding unless a program chooses one."""
        self.project = self.root / "Гра"
        self.env.pop("PYTHONUTF8")
        self.env["PYTHONIOENCODING"] = "cp1252"
        self.assertIn("попередній перегляд", self.install("--language", "uk"))
        self.install("--apply")
        (self.project / "STATUS.md").write_text("M0 is current.\n\nНаступна дія: Перевірити двері.\n", encoding="utf-8")
        (self.project / "Двері.md").write_text("# Двері\n\nВідчинити\n", encoding="utf-8")
        shown = self.tool("Tools/workflow.py", "handover")
        self.assertIn("Наступна дія: Перевірити двері.", shown)
        self.assertIn("Відчинити", self.tool("Tools/context.py", "extract", "Двері.md", "--heading", "Двері"))
        self.assertIn("Двері.md", self.tool("Tools/run.py", "--job", "git -c core.quotepath=off status --short -uall"))
        self.assertIn(str(self.project), self.update("--diff"))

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

    def test_guides_lead_somewhere_in_the_release_and_in_a_project(self):
        """Readers open the same guide in both places, so each link must work in both."""
        def anchors(text):
            return {re.sub(r"[^\w\- ]", "", title).strip().lower().replace(" ", "-") for title in re.findall(r"(?m)^#+ (.+)$", text)}
        self.install("--apply")
        for root in (KIT, self.project):
            for path in [p for p in root.rglob("*.md") if not {".git", "Templates", "Core"} & set(p.relative_to(root).parts)]:
                text = re.sub(r"(?ms)^```.*?^```|`[^`\n]*`", "", path.read_text("utf-8"))
                for link in re.findall(r"\]\(([^)\s]+)", text):
                    if re.match(r"[a-z]+:", link):
                        continue
                    with self.subTest(f"{path.relative_to(root)}: {link}"):
                        name, _, anchor = unquote(link).partition("#")
                        goal = path.parent / name if name else path
                        # Core files are installed beside Tools, one level higher than in the release.
                        goal = root / "Core" / Path(name).name if root == KIT and not goal.exists() and name.startswith("../") else goal
                        self.assertTrue(goal.exists())
                        if anchor:
                            self.assertIn(anchor.lower(), anchors(goal.read_text("utf-8")))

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

FAULT = """
import types
_put, FLAG = put, Path(%r)
def put(path, data, mode, tag, *rest):
    if path.as_posix().endswith(%r) and "updates/backups" not in path.as_posix() and FLAG.exists():
        %s
    _put(path, data, mode, tag, *rest)

if __name__ == "__main__":"""
NO_GROUP = "if Path(%r).exists(): raise PermissionError(1, 'Operation not permitted')\n                "

class UpdateSafetyTests(Project):
    """Every stopped update must leave the project as it was, or say exactly how to get there."""

    def setUp(self):
        super().setUp()
        self.audit = self.ready()
        self.flag = self.root / "fault"
        self.flag.touch()
        self.cmd("git", "add", "game.txt", cwd=self.project)
        os.chmod(self.project / "Tools/usage.py", 0o700)
        self.before = self.state()

    def state(self):
        modes = {n: (self.project / n).stat().st_mode & 0o7777 for n in self.snapshot()}
        local = (self.project / ".git/gamekit-local.json").read_bytes()
        return self.snapshot(), modes, local, self.cmd("git", "status", "--porcelain", "-uall", cwd=self.project)

    def offer(self, edits=None, version="9.0.0"):
        """Preview a release whose audit chapter and hooks differ from the installed one."""
        edits = dict({"Core/AUDIT.md": self.audit + "New check\n", "Tools/run.py": (KIT / "Tools/run.py").read_text("utf-8") + "# new\n",
                      "Tools/workflow.py": (KIT / "Tools/workflow.py").read_text("utf-8") + "# new\n"}, **(edits or {}))
        self.kit("preview", "--zip", self.release(version, edits))

    def fault(self, name, action, edits=None, version="9.0.0"):
        """A release that fails while it writes one file, for as long as the flag file exists."""
        text = (KIT / "update.py").read_text("utf-8")
        self.assertEqual(text.count('\nif __name__ == "__main__":'), 1)
        text = text.replace('\nif __name__ == "__main__":', FAULT % (str(self.flag), name, action))
        self.offer(dict({"update.py": text}, **(edits or {})), version)

    def backup(self):
        folder, = (self.root / ".gamekit-data/New Game/updates/backups").iterdir()
        return folder

    def recovery(self, *args, ok=True):
        proc = subprocess.run([sys.executable, "-B", str(self.backup() / "recover.py"), *args], cwd=self.root, env=self.env,
                              text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        return proc.stdout + proc.stderr

    def assert_untouched(self):
        self.assertEqual(self.state(), self.before)
        self.assertFalse((self.project / ".git/gamekit-writer").exists())

    def test_failure_from_before_the_update_stops_it_until_accepted(self):
        (self.project / "Tools/test_update_probe.py").write_text(
            "import unittest\nclass Probe(unittest.TestCase):\n    def test_it(self): self.fail('mine')\n")
        self.before = self.state()
        self.offer()
        self.assertIn("test_update_probe.Probe.test_it", self.stopped("apply"))
        self.assert_untouched()
        self.assertFalse((self.root / ".gamekit-data/New Game/updates/backups").exists())
        self.assertIn("Known failures from before the update: test_update_probe.Probe.test_it", self.kit("apply", "--accept-failures"))
        self.assertTrue((self.project / "AUDIT.md").read_text("utf-8").endswith("New check\n"))
        self.kit("undo")
        self.assert_untouched()

    def test_new_failure_puts_everything_back(self):
        (self.project / "Tools/test_probe.py").write_text(
            "import pathlib, unittest\nclass Probe(unittest.TestCase):\n"
            "    def test_it(self): self.assertNotIn('New check', pathlib.Path('AUDIT.md').read_text('utf-8'))\n")
        self.before = self.state()
        self.offer()
        message = self.stopped("apply", "--accept-failures")
        self.assertIn("New failures after the update: test_probe.Probe.test_it", message)
        self.assertIn("was put back and checked", message)
        self.assert_untouched()
        self.assertIn("No update to undo", self.stopped("undo"))
        self.assertIn("already put back", self.recovery())

    def test_broken_release_is_caught_in_the_trial_copy(self):
        self.offer({"Tools/test_workflow.py": "raise RuntimeError('broken release')\n"})
        self.assertIn("trial run", self.stopped("apply"))
        self.assert_untouched()
        self.assertFalse((self.root / ".gamekit-data/New Game/updates/backups").exists())

    def test_power_cut_is_reported_and_recovered(self):
        for name in ("Tools/run.py", ".gamekit/managed.json"):
            with self.subTest(name):
                self.flag.touch()
                self.fault(name, "os._exit(9)")
                self.stopped("apply")
                self.assertNotEqual(self.snapshot(), self.before[0])
                self.assertIn("recover", self.stopped("preview"))
                proc = subprocess.run([sys.executable, "-B", "Tools/workflow.py", "check"], cwd=self.project,
                                      capture_output=True, text=True, env=self.env)
                self.assertNotEqual(proc.returncode, 0)
                self.flag.unlink()
                self.assertIn("Back on", self.kit("recover"))
                self.assert_untouched()
                self.assertIn("No unfinished update", self.kit("recover"))
                self.assertIn("already put back", self.recovery())
                shutil.rmtree(self.root / ".gamekit-data/New Game/updates/backups")
                for made in self.root.glob("kit-9*"):
                    shutil.rmtree(made)
                (self.root / "AI-Game-Dev-Kit-9.0.0.zip").unlink()

    def test_power_cut_before_a_new_kit_file_is_written(self):
        """The new workflow.py is written first, so for a moment it stands beside an older kit."""
        self.earlier()
        self.before = self.state()
        self.fault(ADDED, "os._exit(9)", {"Tools/workflow.py": (KIT / "Tools/workflow.py").read_text("utf-8")})
        self.stopped("apply")
        self.assertFalse((self.project / ADDED).exists())
        proc = subprocess.run([sys.executable, "-B", "Tools/workflow.py", "check"], cwd=self.project,
                              capture_output=True, text=True, encoding="utf-8", env=self.env)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("Kit update. Files and backup: ", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.recovery()
        self.assert_untouched()

    @unittest.skipIf(os.name == "nt", "Windows keeps no such permissions")
    def test_recovery_asks_about_a_changed_file_the_update_added(self):
        self.earlier()
        self.before = self.state()
        self.fault(".gamekit/managed.json", "os._exit(9)")
        self.stopped("apply")
        self.assertEqual(self.unfinished_state(), "writing")
        added = self.everything()[f"New Game/{ADDED}"][0]
        os.chmod(self.project / ADDED, 0o600)
        self.refuse(f"{ADDED} (only its permissions)")
        (self.project / ADDED).write_text("mine")
        self.refuse(ADDED, absent=["only its permissions"])
        self.recovery("--replace", ADDED)
        self.assertNotIn(added, self.everything().values())
        self.assertIn((b"mine", 0o600), self.everything().values())
        self.assert_untouched()

    def test_recovery_works_without_the_project_tools(self):
        tools = {n: (KIT / n).read_text("utf-8") + "# new\n" for n in ("Tools/update_kit.py", "Tools/project.py")}
        self.fault(".gamekit/managed.json", "os._exit(9)", tools)
        self.stopped("apply")
        for name in ("update_kit.py", "project.py"):
            (self.project / "Tools" / name).write_text("damaged (")
        self.assertIn("nothing was put back", self.recovery(ok=False))
        self.recovery("--replace", "Tools/update_kit.py", "--replace", "Tools/project.py")
        self.assert_untouched()
        self.assertEqual({p.read_text() for p in (self.backup() / "edited").rglob("*.py")}, {"damaged ("})

    def test_later_edit_is_never_overwritten(self):
        self.fault(".gamekit/managed.json", "os._exit(9)")
        self.stopped("apply")
        mine = self.project / "AUDIT.md"
        mine.write_text("my later work")
        half = self.snapshot()
        self.assertIn("AUDIT.md", self.recovery(ok=False))
        self.assertEqual(self.snapshot(), half)
        self.assertIn("Not part of this update", self.recovery("--keep", "game.txt", ok=False))
        self.recovery("--keep", "AUDIT.md")
        self.assertEqual(mine.read_text(), "my later work")
        mine.write_bytes(self.before[0]["AUDIT.md"])
        self.assert_untouched()

    def half_done(self):
        """Stop an update at its last file, then let the owner edit two of the new files and delete a third."""
        self.fault(".gamekit/managed.json", "os._exit(9)")
        self.stopped("apply")
        for name, text, mode in (("AUDIT.md", "my audit", 0o640), ("Tools/run.py", "my run", 0o750)):
            (self.project / name).write_text(text)
            os.chmod(self.project / name, mode)
        (self.project / "Tools/workflow.py").unlink()

    def everything(self):
        """Every project file and the whole backup. Git data, the lock and the freed disk reserve are not the owner's work."""
        found = [p for p in self.project.rglob("*") if ".git" not in p.parts] + [p for p in self.backup().rglob("*") if p.name not in ("reserve", "running")]
        return {p.relative_to(self.root).as_posix(): (p.read_bytes(), p.stat().st_mode & 0o7777) for p in found if p.is_file() and not p.is_symlink()}

    def rewind(self, wanted):
        now = self.everything()
        for name in now.keys() - wanted.keys():
            (self.root / name).unlink()
        for name, (data, mode) in wanted.items():
            if now.get(name) != (data, mode):
                (self.root / name).write_bytes(data)
                os.chmod(self.root / name, mode)

    def assert_same(self, one, other):
        """Name the files that differ instead of printing their contents."""
        self.assertEqual(sorted(name for name in one.keys() | other.keys() if one.get(name) != other.get(name)), [])

    def test_every_recovery_choice_stays_with_its_file(self):
        self.half_done()
        half = self.everything()
        audit, run, gone = ("--file", "AUDIT.md", "--keep", "mine"), ("--file", "Tools/run.py", "--keep", "new"), ("--file", "Tools/workflow.py", "--keep", "new")
        def first(part):
            return part[2:] + part[:2]
        for refused in (audit + run[:2], run[2:] + run[:2] + audit[:2], audit[:2] + run, audit[:2] + run[:2] + audit[2:] + run[2:], run + ("--file", "Tools/run.py", "--keep", "mine"),
                        audit + first(run), audit[2:], ("--file", "AUDIT.md", "--keep", "combined"), audit + run,
                        audit[:2], run[:2], audit[:2] + run[:2] + gone[:2], ("--file", "Tools/project.py")):
            with self.subTest(refused=refused):
                message = self.stopped("recover", *refused)
                self.assertIn("nothing was put back: Tools/workflow.py" if refused == audit + run else "Nothing was changed", message)
                self.assert_same(self.everything(), half)
        safe = ("--keep", "AUDIT.md", "--replace", "Tools/run.py", "--replace", "Tools/workflow.py")
        for refused in (safe + ("--replace", "AUDIT.md"), ("--keep", "AUDIT.md"), ()):
            with self.subTest(refused=refused):
                self.recovery(*refused, ok=False)
                self.assert_same(self.everything(), half)
        for way, args in ((self.kit, audit + run + gone), (self.kit, gone + run + audit), (self.kit, first(run) + first(audit) + first(gone)),
                          (self.kit, audit + audit + run + gone), (self.recovery, safe), (self.recovery, safe[2:] + safe[:2])):
            with self.subTest(args):
                self.rewind(half)
                self.assert_same(self.everything(), half)
                way(*(("recover",) if way == self.kit else ()), *args)
                now, backup = self.everything(), self.backup().relative_to(self.root).as_posix()
                files, modes = self.before[0], self.before[1]
                self.assertEqual(now["New Game/AUDIT.md"], (b"my audit", 0o640 if os.name != "nt" else 0o666))
                for name in ("Tools/run.py", "Tools/workflow.py", ".gamekit/managed.json"):
                    self.assertEqual(now[f"New Game/{name}"], (files[name], modes[name]))
                self.assertEqual({re.sub(r"/edited/\d+/", "/edited/", n): v for n, v in now.items() if "/edited/" in n},
                                 {f"{backup}/edited/Tools/run.py": (b"my run", 0o750 if os.name != "nt" else 0o666)})
                self.assertEqual({n: v for n, v in now.items() if n.startswith(f"{backup}/files/")},
                                 {n: v for n, v in half.items() if n.startswith(f"{backup}/files/")})
                self.assertEqual(json.loads(now[f"{backup}/index.json"][0])["state"], "restored")
                self.assertFalse((self.project / ".git/gamekit-writer").exists())
                self.assertIn("already put back", self.recovery())
                self.assertIn("No unfinished update", self.kit("recover"))
                self.assert_same(self.everything(), now)

    def unfinished_state(self):
        """Every safety test starts from an update that really is unfinished, never from a completed recovery."""
        index = json.loads((self.backup() / "index.json").read_text())
        self.assertNotIn("undone", index)
        return index["state"]

    def refuse(self, *expected, kit=(), direct=(), absent=()):
        """Both commands must refuse, name the files and change nothing, in the project or in the backup."""
        before, state = self.everything(), self.unfinished_state()
        for message in (self.stopped("recover", *kit), self.recovery(*direct, ok=False)):
            for text in expected:
                self.assertIn(text, message)
            for text in absent:
                self.assertNotIn(text, message)
            self.assert_same(self.everything(), before)
            self.assertEqual(self.unfinished_state(), state)

    @unittest.skipIf(os.name == "nt", "Windows keeps no such permissions")
    def test_changed_permissions_need_a_decision(self):
        """Permissions alone, permissions with content, a file the update never reached, and files without a choice."""
        self.fault(".gamekit/managed.json", "os._exit(9)")
        self.stopped("apply")
        self.assertEqual(self.unfinished_state(), "writing")
        run, audit, record = "Tools/run.py", "AUDIT.md", ".gamekit/managed.json"
        start, backup = self.everything(), self.backup().relative_to(self.root).as_posix()
        new = start[f"New Game/{run}"][0]
        self.assertNotEqual(new, self.before[0][run])
        os.chmod(self.project / run, 0o600)
        self.refuse("nothing was put back: Tools/run.py (only its permissions).", absent=["AUDIT.md"])
        (self.project / audit).write_text("my audit")
        os.chmod(self.project / audit, 0o640)
        os.chmod(self.project / record, 0o600)  # The old file is still there, but these permissions are newer than the update.
        self.refuse("AUDIT.md", "Tools/run.py (only its permissions)", ".gamekit/managed.json (only its permissions)", absent=["AUDIT.md (only"])
        self.refuse("Tools/run.py (only", ".gamekit/managed.json (only", kit=("--file", audit, "--keep", "mine"), direct=("--keep", audit), absent=["AUDIT.md"])
        half = self.everything()
        self.flag.unlink()  # The next writes are the recovery's own.
        for way in (self.kit, self.recovery):
            for order in (1, -1):
                with self.subTest((way.__name__, order)):
                    self.rewind(half)
                    shutil.rmtree(self.backup() / "edited", ignore_errors=True)
                    self.assertEqual(self.unfinished_state(), "writing")
                    choices = [(run, "mine"), (audit, "new"), (record, "new")][::order]
                    way(*(["recover", *(part for name, choice in choices for part in ("--file", name, "--keep", choice))] if way == self.kit else
                          [part for name, choice in choices for part in ("--keep" if choice == "mine" else "--replace", name)]))
                    now = self.everything()
                    self.assertEqual(now[f"New Game/{run}"], (new, 0o600))
                    for name in (audit, record):
                        self.assertEqual(now[f"New Game/{name}"], (self.before[0][name], self.before[1][name]))
                    self.assertEqual({re.sub(r"/edited/\d+/", "/edited/", n): v for n, v in now.items() if "/edited/" in n},
                                     {f"{backup}/edited/{audit}": (b"my audit", 0o640), f"{backup}/edited/{record}": (self.before[0][record], 0o600)})
                    self.assert_same({n: v for n, v in now.items() if "/files/" in n}, {n: v for n, v in start.items() if "/files/" in n})
                    self.assertIn("already put back", self.recovery())
                    self.assert_same(self.everything(), now)
        self.rewind(half)
        self.recovery("--replace", run, "--replace", audit, "--replace", record)
        self.assert_untouched()
        self.assertIn((new, 0o600), self.everything().values())

    @unittest.skipIf(os.name == "nt", "Windows keeps no such permissions")
    def test_interrupted_recovery_asks_again_and_loses_nothing(self):
        """The power goes a second time, in the middle of the recovery itself."""
        again = "FLAG.with_name('again').touch(); os._exit(9)"
        text = (FAULT % (str(self.flag), ".gamekit/managed.json", again)).replace(
            "    _put(path", "    if path.name == 'run.py' and Path(__file__).name == 'recover.py' and FLAG.with_name('again').exists():\n        os._exit(9)\n    _put(path")
        self.offer({"update.py": (KIT / "update.py").read_text("utf-8").replace('\nif __name__ == "__main__":', text)})
        self.stopped("apply")
        self.assertEqual(self.unfinished_state(), "writing")
        (self.project / "AUDIT.md").write_text("my audit")
        os.chmod(self.project / "Tools/workflow.py", 0o600)
        files = {n: v for n, v in self.everything().items() if "/files/" in n}
        self.recovery("--keep", "AUDIT.md", "--keep", "Tools/workflow.py", ok=False)
        self.assertEqual(self.unfinished_state(), "restoring")
        self.assertEqual((self.project / "AUDIT.md").read_text(), "my audit")
        os.chmod(self.project / "Tools/run.py", 0o640)
        self.refuse("AUDIT.md", "Tools/run.py (only its permissions)", "Tools/workflow.py (only its permissions)")
        (self.root / "again").unlink()
        self.kit("recover", "--file", "Tools/workflow.py", "--keep", "mine", "--file", "AUDIT.md", "--keep", "mine", "--file", "Tools/run.py", "--keep", "new")
        self.assertEqual((self.project / "AUDIT.md").read_text(), "my audit")
        self.assertEqual((self.project / "Tools/workflow.py").stat().st_mode & 0o7777, 0o600)
        self.assert_same({n: v for n, v in self.everything().items() if "/files/" in n}, files)
        for name in ("AUDIT.md", "Tools/workflow.py"):
            (self.project / name).write_bytes(self.before[0][name])
            os.chmod(self.project / name, self.before[1][name])
        self.assert_untouched()

    def test_recovery_on_a_disk_without_permissions(self):
        """Such a disk reports the same permissions for every file. That must not look like an edit by the owner."""
        text = (KIT / "update.py").read_text("utf-8")
        for real, made in (("    return stat.S_IMODE(path.stat().st_mode)\n", "    return 0o700\n"),):
            self.assertEqual(text.count(real), 1)
            text = text.replace(real, made)
        self.offer({"update.py": text.replace('\nif __name__ == "__main__":', FAULT % (str(self.flag), ".gamekit/managed.json", "raise OSError('stopped')"))})
        self.assertIn("was put back and checked", self.stopped("apply"))
        self.assertEqual(self.snapshot(), self.before[0])

    def test_messages_lead_to_the_backup_and_the_right_command(self):
        self.half_done()
        for args in (["Tools/update_kit.py", "preview"],):
            proc = subprocess.run([sys.executable, "-B", *args], cwd=self.project, env=self.env, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 1)
            self.assertIn(f"Its backup folder is {self.backup()}", proc.stderr)
        shown = self.recovery(ok=False)
        self.assertIn("so nothing was put back: AUDIT.md, Tools/run.py", shown)
        self.assertNotIn("--undo", shown)
        shown = self.recovery("--keep", "AUDIT.md", "--keep", "Tools/workflow.py", ok=False)
        self.assertIn("so nothing was put back: Tools/run.py.", shown)
        self.recovery("--replace", "AUDIT.md", "--replace", "Tools/run.py", "--replace", "Tools/workflow.py")
        self.assert_untouched()
        shutil.rmtree(self.root / ".gamekit-data/New Game/updates/backups")
        self.offer(version="9.0.1")
        self.kit("apply")
        (self.project / "AUDIT.md").write_text("my later work")
        self.assertIn("--undo", self.stopped("undo"))
        self.recovery("--undo", "--replace", "AUDIT.md")
        self.assert_untouched()

    def cut_inside_a_write(self):
        """A release that really stops between writing its temporary file and replacing the project file named in the flag."""
        text, line = (KIT / "update.py").read_text("utf-8"), "        os.replace(made, path)\n"
        self.assertEqual(text.count(line), 1)
        cut = f"        flag = Path({str(self.flag)!r})\n        if 'updates/backups' not in path.as_posix() and flag.exists() and flag.read_text() == path.name:\n            os._exit(9)\n"
        self.offer({"update.py": text.replace(line, cut + line)})
        self.flag.write_text("AUDIT.md")
        self.stopped("apply")
        self.assertEqual(self.unfinished_state(), "writing")
        return self.temporary("AUDIT.md")

    def temporary(self, name):
        made, = (self.project / name).parent.glob(f".{Path(name).name}.{self.backup().name}*")
        return made

    def test_owner_files_named_like_temporary_files_survive(self):
        """The owner adds them after the update was cut off, so the update never knew them."""
        self.fault(".gamekit/managed.json", "os._exit(9)")
        self.stopped("apply")
        self.assertEqual(self.unfinished_state(), "writing")
        half, tag = self.everything(), self.backup().name
        for way in (self.recovery, lambda: self.kit("recover")):
            self.rewind(half)
            self.assertEqual(self.unfinished_state(), "writing")
            mine = {self.project / f".AUDIT.md.{tag}": b"owner notes\n", self.project / f"Tools/.run.py.{tag}": b"",
                    self.project / f".AUDIT.md.{tag}.mine": self.before[0]["AUDIT.md"], self.project / ".AUDIT.md.new": b"draft"}
            for path, data in mine.items():
                path.write_bytes(data)
            shown = way()
            self.assertEqual({path.name: path.read_bytes() for path in mine if path.exists()}, {path.name: data for path, data in mine.items()})
            self.assertIn(f"may be yours. Check these files: .AUDIT.md.{tag}.mine", shown)
            for path in mine:
                path.unlink()
            self.assert_untouched()

    def test_cut_inside_a_write_leaves_nothing_behind(self):
        made = self.cut_inside_a_write()
        self.assertTrue(made.read_text("utf-8").endswith("New check\n"))
        self.flag.write_text("workflow.py")  # The power goes again, inside a write of the recovery.
        self.recovery(ok=False)
        self.assertEqual(self.unfinished_state(), "restoring")
        self.assertFalse(made.exists())
        again = self.temporary("Tools/workflow.py")
        self.flag.unlink()
        self.assertNotIn("may be yours", self.recovery())
        self.assertFalse(again.exists())
        self.assert_untouched()

    def test_owner_file_in_place_of_a_temporary_file_survives(self):
        made = self.cut_inside_a_write()
        name, half, same = made.relative_to(self.project).as_posix(), self.everything(), made.read_bytes()
        self.flag.unlink()
        def edit():
            with made.open("ab") as file:
                file.write(b"owner notes")
        def swap():
            other = self.project / "other"
            other.write_bytes(same)
            os.replace(other, made)
        for change in (edit, swap):  # swap comes last, since rewinding cannot bring the original file back.
            with self.subTest(change.__name__):
                self.rewind(half)
                change()
                wanted = made.read_bytes()
                shown = self.recovery()
                self.assertTrue(made.exists(), "recovery deleted the owner's file")
                self.assertEqual(made.read_bytes(), wanted)
                self.assertIn(f"may be yours. Check these files: {name}", shown)
        made.unlink()
        self.assert_untouched()

    @unittest.skipIf(os.name == "nt", "Windows keeps no such permissions")
    def test_every_permission_bit_survives_update_undo_and_recovery(self):
        bits = {"AUDIT.md": 0o1600, "Tools/run.py": 0o4700, "Tools/workflow.py": 0o1755}
        for name, wanted in bits.items():
            os.chmod(self.project / name, wanted)
        self.before = self.state()
        self.assertEqual({n: self.before[1][n] for n in bits}, bits)
        self.offer()
        self.kit("apply")
        self.assertIn("New check", (self.project / "AUDIT.md").read_text("utf-8"))
        self.assertEqual(self.state()[1], self.before[1])
        self.kit("undo")
        self.assert_untouched()
        shutil.rmtree(self.backup())
        self.fault(".gamekit/managed.json", "os._exit(9)", version="9.0.1")
        self.stopped("apply")
        self.assertEqual(self.unfinished_state(), "writing")
        self.assertEqual(self.state()[1], self.before[1])
        os.chmod(self.project / "AUDIT.md", 0o600)
        self.refuse("nothing was put back: AUDIT.md (only its permissions).")
        os.chmod(self.project / "AUDIT.md", 0o1600)
        self.recovery()
        self.assert_untouched()

    @unittest.skipIf(os.name == "nt", "Windows keeps no such permissions")
    def test_update_stops_if_the_disk_cannot_keep_a_permission_bit(self):
        os.chmod(self.project / "AUDIT.md", 0o1600)
        self.before = self.state()
        text, line = (KIT / "update.py").read_text("utf-8"), "        made.chmod(mode)\n"
        self.assertEqual(text.count(line), 1)
        self.offer({"update.py": text.replace(line, "        made.chmod(mode & 0o777)\n")})
        message = self.stopped("apply")
        self.assertIn("cannot keep the permissions 1600 of AUDIT.md", message)
        self.assertIn("was put back and checked", message)
        self.assert_untouched()

    def regroup(self, *names):
        """Give these files, or all three, a group that a new file beside them would not get. Return every file's group and permissions."""
        probe, usable = self.root / "probe", []
        probe.touch()
        own = probe.stat().st_gid
        for number in sorted({*os.getgroups(), *((1, 2) if os.geteuid() == 0 else ())} - {own, os.getegid()}):
            try:
                os.chown(probe, -1, number)
            except OSError:
                continue
            if probe.stat().st_gid == number:
                usable.append(number)
        if not usable:
            self.skipTest("This account belongs to only one group")
        modes = {"AUDIT.md": 0o2750, "Tools/run.py": 0o750, "Tools/workflow.py": 0o640}
        for name, wanted in ((name, modes[name]) for name in names or modes):
            os.chown(self.project / name, -1, usable[0])
            os.chmod(self.project / name, wanted)
            self.assertNotEqual((self.project / name).stat().st_gid, (self.project / name).parent.stat().st_gid)
            self.assertEqual(self.rights()[name], (usable[0], wanted))
        self.before = self.state()
        return self.rights()

    def rights(self):
        found = {n: (self.project / n).stat() for n in self.snapshot()}
        return {n: (s.st_gid, s.st_mode & 0o7777) for n, s in found.items()}

    def stuck_group(self, name, line):
        """The text of a tool that may not change a group for as long as the file self.stuck exists."""
        self.stuck = self.root / "stuck"
        text = (KIT / name).read_text("utf-8")
        self.assertEqual(text.count(line), 1)
        return text.replace(line, NO_GROUP % str(self.stuck) + line)

    @unittest.skipIf(os.name == "nt", "Windows has no such groups")
    def test_group_and_permissions_survive_update_undo_and_recovery(self):
        wanted = self.regroup()
        self.offer()
        self.kit("apply")
        for name in ("AUDIT.md", "Tools/run.py", "Tools/workflow.py"):
            self.assertNotEqual(self.snapshot()[name], self.before[0][name])
        self.assertEqual(self.rights(), wanted)
        self.kit("undo")
        self.assertEqual(self.rights(), wanted)
        self.assert_untouched()
        shutil.rmtree(self.backup())
        self.fault(".gamekit/managed.json", "os._exit(9)", version="9.0.1")
        self.stopped("apply")
        self.assertEqual(self.unfinished_state(), "writing")
        self.assertIn("recover", self.stopped("preview"))
        self.assertNotEqual(self.snapshot()["AUDIT.md"], self.before[0]["AUDIT.md"])
        self.assertEqual(self.rights(), wanted)
        self.recovery()
        self.assertEqual(self.rights(), wanted)
        self.assert_untouched()

    @unittest.skipIf(os.name == "nt", "Windows has no such groups")
    def test_a_group_changed_after_the_cut_needs_a_decision(self):
        """It is the owner's edit, for a file the update replaced and for one it added."""
        self.earlier()
        wanted = self.regroup()
        self.fault(".gamekit/managed.json", "os._exit(9)")
        self.stopped("apply")
        self.assertEqual(self.unfinished_state(), "writing")
        mine, other = wanted["AUDIT.md"][0], (self.project / "game.txt").stat().st_gid
        os.chown(self.project / "Tools/run.py", -1, other)
        os.chown(self.project / ADDED, -1, mine)
        self.assertEqual(self.rights()["Tools/run.py"], (other, 0o750))
        self.refuse("Tools/run.py (only its group)", f"{ADDED} (only its group)", absent=["AUDIT.md"])
        self.assertEqual(self.rights()["Tools/run.py"], (other, 0o750))
        self.recovery("--replace", "Tools/run.py", "--replace", ADDED)
        self.assertEqual(self.rights(), wanted)
        self.assert_untouched()
        saved = {p.name: p.stat().st_gid for p in (self.backup() / "edited").rglob("*.py")}
        self.assertEqual(saved, {"run.py": other, Path(ADDED).name: mine})

    @unittest.skipIf(os.name == "nt", "Windows has no such groups")
    def test_a_group_that_cannot_be_kept_stops_before_the_file_is_replaced(self):
        wanted = self.regroup("AUDIT.md")
        text = self.stuck_group("update.py", "os.chown(made, -1, owners)")
        same = (self.project / "AUDIT.md").stat().st_ino
        self.stuck.touch()
        self.offer({"update.py": text})
        message = self.stopped("apply")
        self.assertIn(f"cannot keep the group {wanted['AUDIT.md'][0]} of AUDIT.md", message)
        self.assertIn("was put back and checked", message)
        self.assertEqual((self.project / "AUDIT.md").stat().st_ino, same)
        self.assertEqual(self.rights(), wanted)
        self.assert_untouched()
        shutil.rmtree(self.backup())
        self.stuck.unlink()  # The update can keep the group, but the later recovery cannot.
        cut = text.replace('\nif __name__ == "__main__":', FAULT % (str(self.flag), ".gamekit/managed.json", "os._exit(9)"))
        self.offer({"update.py": cut}, "9.0.1")
        self.stopped("apply")
        self.assertEqual(self.unfinished_state(), "writing")
        now, same = self.snapshot()["AUDIT.md"], (self.project / "AUDIT.md").stat().st_ino
        self.stuck.touch()
        self.assertIn("of AUDIT.md", self.recovery(ok=False))
        self.assertEqual(self.unfinished_state(), "restoring")
        self.assertEqual((self.snapshot()["AUDIT.md"], (self.project / "AUDIT.md").stat().st_ino), (now, same))
        self.assertEqual(self.rights(), wanted)
        self.stuck.unlink()
        self.recovery()
        self.assertEqual(self.rights(), wanted)
        self.assert_untouched()

    @unittest.skipIf(os.name == "nt", "Windows has no such groups")
    def test_undo_from_an_older_backup_keeps_the_group_or_changes_nothing(self):
        """Backups made before 1.10.0 have no recover.py, so update_kit.py puts their files back itself."""
        wanted = self.regroup("Tools/workflow.py")  # The last file, so a late refusal would leave the undo half done.
        self.offer({"Tools/update_kit.py": self.stuck_group("Tools/update_kit.py", "os.chown(made, -1, old.st_gid)")})
        self.kit("apply")
        (self.backup() / "recover.py").unlink()
        index = json.loads((self.backup() / "index.json").read_text())
        (self.backup() / "index.json").write_text(json.dumps({key: index[key] for key in ("kind", "version", "changes")}))
        after, rights = self.everything(), self.rights()
        self.stuck.touch()
        self.assertIn("so it was not replaced", self.stopped("undo"))
        self.assert_same(self.everything(), after)
        self.assertEqual(self.rights(), rights)
        self.stuck.unlink()
        self.kit("undo")
        self.assertEqual(self.rights(), wanted)
        self.assert_untouched()

    def test_edit_during_the_update_survives(self):
        self.fault("Tools/run.py", "path.write_text('edited meanwhile'); FLAG.unlink(); raise OSError('stopped')")
        message = self.stopped("apply")
        self.assertIn("--keep NAME", message)
        self.assertIn(str(self.backup() / "recover.py"), message)
        self.assertEqual((self.project / "Tools/run.py").read_text(), "edited meanwhile")
        self.assertIn("Back on", self.kit("recover", "--file", "Tools/run.py", "--keep", "mine"))
        self.assertEqual((self.project / "Tools/run.py").read_text(), "edited meanwhile")
        (self.project / "Tools/run.py").write_bytes(self.before[0]["Tools/run.py"])
        self.assert_untouched()

    def test_full_disk_and_repeated_recovery(self):
        self.fault("Tools/run.py", "raise OSError(28, 'No space left on device')")
        self.assertIn("No space left on device", self.stopped("apply"))
        self.assert_untouched()
        shutil.rmtree(self.backup())
        full = "FLAG2 = FLAG.with_name('full'); FLAG2.touch(); raise OSError(28, 'No space left on device')"
        text = FAULT % (str(self.flag), ".gamekit/managed.json", full)
        text = text.replace("    _put(path", "    if path.name == 'AUDIT.md' and FLAG.with_name('full').exists():\n"
                            "        raise OSError(28, 'Still full')\n    _put(path")
        self.offer({"update.py": (KIT / "update.py").read_text("utf-8").replace('\nif __name__ == "__main__":', text)}, "9.0.1")
        message = self.stopped("apply")
        self.assertIn("could not all be put back", message)
        self.assertIn(str(self.backup() / "recover.py"), message)
        self.assertIn("Still full", self.recovery(ok=False))
        (self.root / "full").unlink()
        self.recovery()
        self.assert_untouched()

    def test_space_permission_engine_and_version_checks_come_first(self):
        text = (KIT / "update.py").read_text("utf-8").replace("MARGIN = 32 * 1024 * 1024", "MARGIN = 2 ** 70")
        self.offer({"update.py": text})
        self.assertIn("MB free", self.stopped("apply"))
        self.assert_untouched()
        full = (KIT / "update.py").read_text("utf-8").replace("def check_copies(", "def check_copies(*_):\n    raise OSError('full')\n\ndef unused(")
        self.offer({"update.py": full}, "9.0.2")
        self.assertIn("Nothing was changed. The backup could not be saved", self.stopped("apply"))
        self.assert_untouched()
        self.offer(version="9.0.1")
        config, record = self.project / "gamekit.json", self.project / ".gamekit/managed.json"
        for path, old, new, message in ((config, '"generic"', '"godot"', "Engine changes"),
                                        (record, re.search('"version": "[0-9.]+"', record.read_text())[0], '"version": "0.9.0"', "start from version")):
            saved = path.read_bytes()
            path.write_text(saved.decode().replace(old, new))
            self.assertIn(message, self.stopped("apply"))
            path.write_bytes(saved)
        self.assert_untouched()
        if os.name == "nt" or os.geteuid() == 0:
            return
        os.chmod(self.project / "Tools", 0o500)
        try:
            self.assertIn("No permission to write", self.stopped("apply"))
        finally:
            os.chmod(self.project / "Tools", 0o755)
        self.assert_untouched()

    def test_running_update_cannot_be_recovered(self):
        self.fault("Tools/run.py", "os._exit(9)")
        self.stopped("apply")
        import update
        with update.running(self.backup()):
            self.assertIn("still running", self.recovery(ok=False))
        lock = self.project / ".git/gamekit-writer"
        (lock / "owner").write_text("someone-else\nwork\n")
        self.assertIn("Another session is writing", self.recovery(ok=False))
        shutil.rmtree(lock)
        self.recovery()
        self.assert_untouched()

    def test_backup_from_an_older_client_is_reused(self):
        """Clients from 1.7.0 to 1.9.0 save a backup first, then start the new release's update.py."""
        self.offer()
        work = self.root / ".gamekit-data/New Game/updates"
        kit = work / json.loads((work / "current.json").read_text())["folder"] / "kit/update.py"
        final = self.root / "final.json"
        self.cmd(sys.executable, "-B", kit, self.project, "--report", final)
        changes = json.loads(final.read_text())["changes"]
        folder = work / "backups/20260101-000000-000000001"
        for change in changes:
            if change["before"]:
                (folder / "files" / change["name"]).parent.mkdir(parents=True, exist_ok=True)
                (folder / "files" / change["name"]).write_bytes((self.project / change["name"]).read_bytes())
        (folder / "index.json").write_text(json.dumps(dict(kind="update", version="1.9.0", changes=changes)))
        self.cmd(sys.executable, "-B", kit, self.project, "--apply")
        self.assertEqual(self.backup(), folder)
        self.assertIn("Back on", self.kit("undo"))
        self.assert_untouched()
        self.assertIn("No update to undo", self.stopped("undo"))

    def test_single_assistant_project_updates(self):
        for deleted in (".codex/hooks.json", ".claude/settings.json"):
            with self.subTest(deleted):
                self.project = self.root / deleted.split("/")[0].strip(".")
                self.install("--tracking", "--apply")
                self.pin()
                (self.project / deleted).unlink()
                self.kit("preview", "--zip", self.release("9.0." + str(len(deleted)), {"Core/AUDIT.md": self.audit + "New check\n"}))
                self.kit("choose", "--file", deleted, "--keep", "mine")
                self.kit("apply")
                self.assertFalse((self.project / deleted).exists())
                self.assertIn("New check", (self.project / "AUDIT.md").read_text("utf-8"))

    @unittest.skipIf(os.name == "nt", "Windows keeps no such permissions")
    def test_undo_asks_about_permissions_changed_after_the_update(self):
        self.offer()
        self.kit("apply")
        os.chmod(self.project / "Tools/run.py", 0o600)
        after = self.everything()
        self.assertIn("Tools/run.py (only its permissions)", self.stopped("undo"))
        self.assert_same(self.everything(), after)
        self.recovery("--undo", "--replace", "Tools/run.py")
        self.assert_untouched()

    def test_undo_restores_modes_and_keeps_preferences_and_hooks(self):
        self.install("--tracking", "--language", "uk", "--apply")
        hooks = self.project / ".claude/settings.json"
        hooks.write_text(json.dumps(dict(json.loads(hooks.read_text()), permissions={"allow": ["Read"]})))
        self.before = self.state()
        self.offer()
        self.kit("apply")
        self.assertEqual(self.state()[2], self.before[2])
        self.assertEqual(hooks.read_bytes(), self.before[0][".claude/settings.json"])
        self.kit("undo")
        self.assert_untouched()

if __name__ == "__main__":
    unittest.main()
