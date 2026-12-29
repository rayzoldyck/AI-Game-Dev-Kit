"""Check the real hook entry point with local transcript fixtures."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import reminders
import usage_collect as usage

class ReminderTests(unittest.TestCase):
    def setUp(self):
        levels = patch.multiple(reminders, local=lambda: {}, THRESHOLDS=(100000, 150000, 200000), WINDOW_PERCENT=85)
        levels.start()
        self.addCleanup(levels.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        self.codex = root / "rollout-example.jsonl"
        self.claude = root / "claude" / "example.jsonl"
        self.claude.parent.mkdir()
        env = patch.multiple(usage, DB=root / "ledger.db", CODEX=root, CLAUDE=self.claude.parent)
        env.start()
        self.addCleanup(env.stop)
        self.append(self.codex,
                    {"type": "session_meta", "payload": {"cwd": str(usage.PROJECT), "id": "example"}},
                    {"type": "event_msg", "payload": {"type": "task_started", "turn_id": "turn"}},
                    {"type": "turn_context", "payload": {"effort": "medium", "model": "sol"}})
        self.append(self.claude, {"type": "user", "promptId": "turn", "message": {"content": "private"}})

    def append(self, path, *rows):
        with path.open("a") as handle:
            for row in rows:
                handle.write(json.dumps({"timestamp": "2026-12-29T03:00:00Z", **row}) + "\n")

    def hook(self, path, kind="Stop", **kwargs):
        event = {"hook_event_name": kind, "session_id": "example", "cwd": str(usage.PROJECT),
                 "transcript_path": str(path), **kwargs}
        output = io.StringIO()
        with patch.object(sys, "stdin", io.StringIO(json.dumps(event))), redirect_stdout(output):
            usage.hook("Codex" if path == self.codex else "Claude Code")
        result = json.loads(output.getvalue() or "{}")
        self.assertFalse(set(result) - {"systemMessage", "hookSpecificOutput"})
        self.assertNotIn("private", str(result))
        return result

    def codex_count(self, tokens):
        self.append(self.codex, {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "last_token_usage": {"input_tokens": tokens}, "total_token_usage": {"input_tokens": 7000000},
            "model_context_window": 300000}}})

    def claude_count(self, cached):
        self.append(self.claude, {"type": "assistant", "perTurnEffort": "high", "message": {
            "model": "opus", "id": "msg", "usage": {"input_tokens": 10, "output_tokens": 20,
                "cache_creation_input_tokens": 90, "cache_read_input_tokens": cached}}})

    def test_level_boundaries(self):
        for size, expected in [(None, 0), (99999, 0), (100000, 1), (149999, 1),
                               (150000, 2), (199999, 2), (200000, 3)]:
            self.assertEqual(reminders.Sample("s", tokens=size).level, expected)
        self.assertEqual(reminders.Sample("s", tokens=84999, window=100000).level, 0)
        self.assertEqual(reminders.Sample("s", tokens=85000, window=100000).level, 3)

    def test_codex_escalates_only_once_per_level_and_resets_after_compaction(self):
        for tokens, expected in [(99999, False), (100000, True), (100001, False), (150000, True),
                                 (110000, False), (200000, True), (250000, False)]:
            self.codex_count(tokens)
            result = self.hook(self.codex)
            self.assertEqual("systemMessage" in result, expected)
            if expected:
                self.assertIn("sol, effort medium", result["systemMessage"])
        self.append(self.codex, {"type": "compacted"})
        self.assertFalse(self.hook(self.codex, "UserPromptSubmit"))
        self.codex_count(100000)
        self.assertIn("systemMessage", self.hook(self.codex))

    def test_prompt_after_stop_supplies_model_guidance_once(self):
        self.codex_count(160000)
        self.append(self.codex, {"type": "event_msg", "payload": {"type": "task_complete"}})
        text = self.hook(self.codex)["systemMessage"]
        self.assertIn("160,000", text)
        self.assertIn("After handover, paste", text)
        self.assertIn("lowering effort to Low", text)
        self.append(self.codex, {"type": "event_msg", "payload": {"type": "task_started", "turn_id": "next"}})
        result = self.hook(self.codex, "UserPromptSubmit")
        self.assertNotIn("systemMessage", result)
        note = result["hookSpecificOutput"]
        self.assertEqual(note["hookEventName"], "UserPromptSubmit")
        self.assertIn("MODELS.md", note["additionalContext"])
        self.assertFalse(self.hook(self.codex, "UserPromptSubmit"))

    def test_no_total_fallback_and_stop_before_completion(self):
        self.append(self.codex, {"type": "token_usage_record", "payload": {
            "turn_token_usage": {"input_tokens": 5000000}}})
        self.assertFalse(self.hook(self.codex))
        self.append(self.codex, {"type": "token_usage_record", "payload": {
            "usage": {"input_tokens": 125000}, "model": "sol"}})
        self.assertIn("125,000", self.hook(self.codex)["systemMessage"])

    def test_claude_capacity_and_reset(self):
        self.claude_count(84900)
        self.append(self.claude, {"type": "system", "subtype": "turn_duration", "durationMs": 1000})
        result = self.hook(self.claude, context_window={"context_window_size": 100000})
        self.assertIn("85.0%", result["systemMessage"])
        self.assertIn("/clear", result["systemMessage"])
        self.assertIn("opus, effort high", result["systemMessage"])
        self.assertIn("lowering effort to Medium", result["systemMessage"])
        note = self.hook(self.claude, "UserPromptSubmit")
        self.assertIn("strong", note["hookSpecificOutput"]["additionalContext"])
        self.append(self.claude, {"type": "system", "subtype": "compact_boundary", "uuid": "reset"})
        self.assertFalse(self.hook(self.claude))
        self.claude_count(150000)
        warning = self.hook(self.claude)["systemMessage"]
        self.assertIn("150,100", warning)
        self.assertNotIn("%", warning)

    def test_exclusions_and_unknown_usage(self):
        self.codex_count(210000)
        for event in ({"agent_id": "other"}, {"session_id": "other"}, {"cwd": "/other"}):
            self.assertFalse(self.hook(self.codex, **event))
        self.assertFalse(self.hook(self.codex, "SessionStart"))
        self.append(self.codex, {"type": "turn_context", "payload": {"model": "codex-auto-review"}})
        self.assertFalse(self.hook(self.codex))
        self.claude_count(None)
        self.assertFalse(self.hook(self.claude))

    def test_native_preview_is_scoped_and_fires_once(self):
        for kind in ("Stop", "UserPromptSubmit"):
            with closing(usage.database(usage.DB)) as con, con:
                con.execute("INSERT INTO codex_reminder_previews VALUES (?)", ("example",))
            self.assertFalse(self.hook(self.codex, kind, session_id="other"))
            self.assertFalse(self.hook(self.claude, kind))
            self.assertTrue(self.hook(self.codex, kind)["systemMessage"].startswith("TEST"))
            self.assertFalse(self.hook(self.codex, kind))
        self.codex_count(160000)
        self.assertIn("160,000", self.hook(self.codex)["systemMessage"])

    def test_claude_preview_is_scoped_and_preserves_real_reminders(self):
        for kind in ("Stop", "UserPromptSubmit"):
            with closing(usage.database(usage.DB)) as con, con:
                con.execute("INSERT INTO claude_reminder_previews VALUES (?)", ("example",))
            self.assertFalse(self.hook(self.codex, kind))
            self.assertFalse(self.hook(self.claude, kind, session_id="other"))
            self.assertFalse(self.hook(self.claude, kind, agent_id="subagent"))
            self.assertTrue(self.hook(self.claude, kind)["systemMessage"].startswith("TEST"))
            self.assertFalse(self.hook(self.claude, kind))
        self.claude_count(160000)
        self.assertIn("160,100", self.hook(self.claude)["systemMessage"])

    def test_new_session_is_independent(self):
        self.claude_count(160000)
        self.assertIn("systemMessage", self.hook(self.claude))
        other = self.claude.parent / "new.jsonl"
        other.write_text(self.claude.read_text())
        self.assertIn("systemMessage", self.hook(other, session_id="new"))
        self.assertFalse(self.hook(self.claude))

    def test_replay_does_not_consume_warnings(self):
        self.codex_count(230000)
        self.append(self.codex, {"type": "event_msg", "payload": {"type": "task_complete"}})
        output = io.StringIO()
        with redirect_stdout(output):
            reminders.replay("Codex")
        self.assertEqual(json.loads(output.getvalue())["strong"], 1)
        self.assertFalse(usage.DB.exists())
        self.assertIn("systemMessage", self.hook(self.codex))

if __name__ == "__main__":
    unittest.main()
