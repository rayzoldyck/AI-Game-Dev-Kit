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

    def test_privacy_patterns(self):
        for value in ("/" + "Users/" + "owner/game", "person" + "@" + "mail.invalid",
                      "sk-" + "test" * 6, "api_key" + '="value"'):
            self.assertIsNotNone(bundle.PRIVATE.search(value))

if __name__ == "__main__":
    unittest.main()
