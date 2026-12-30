#!/usr/bin/env python3
"""Regression fixtures for local usage accounting; no assistant calls."""
import json
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import usage_collect as collect

def write(path, events):
    path.write_text("".join(json.dumps(event) + "\n" for event in events))

def codex_event(kind, **payload):
    return {"timestamp": "2026-12-29T01:00:00Z", "type": "event_msg", "payload": {"type": kind, **payload}}

class UsageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = collect.database(self.root / "usage.sqlite3")
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.db.close)

    def test_codex_cumulative_dedup_and_active_turn(self):
        path = self.root / "rollout.jsonl"
        start = {"type": "session_meta", "payload": {"cwd": str(collect.PROJECT), "id": "session"}}
        counters = {"input_tokens": 100, "cached_input_tokens": 80, "cache_write_input_tokens": 0,
                    "output_tokens": 10, "reasoning_output_tokens": 3}
        def record(turn, value):
            return {"type": "token_usage_record", "payload": {"turn_id": turn, "model": "model",
                    "turn_token_usage": value}}
        events = [start, codex_event("task_started", turn_id="turn"),
                  {"type": "turn_context", "payload": {"turn_id": "turn", "model": "model", "effort": "medium"}},
                  record("turn", counters), record("turn", {**counters, "output_tokens": 12}),
                  codex_event("task_complete", turn_id="turn"),
                  codex_event("task_started", turn_id="active"), record("active", counters)]
        write(path, events)
        for _ in range(2):
            collect.store(self.db, *collect.codex_records(path))
        result = collect.aggregates(self.db)[0]
        self.assertEqual((result["records"], result["input"], result["output"], result["fresh_input"]), (1, 100, 12, 20))
        events.append(codex_event("task_complete", turn_id="active"))
        write(path, events)
        collect.store(self.db, *collect.codex_records(path))
        self.assertEqual(collect.aggregates(self.db)[0]["records"], 2)

    def test_codex_filters_other_project(self):
        path = self.root / "other.jsonl"
        write(path, [{"type": "session_meta", "payload": {"cwd": "/different/project", "id": "other"}}])
        self.assertEqual(collect.codex_records(path), ([], []))

    def test_claude_streaming_blocks_and_cache_categories(self):
        path = self.root / "session.jsonl"
        root = {"sessionId": "session", "cwd": str(collect.PROJECT), "timestamp": "2026-12-29T01:00:00Z"}
        prompt = {**root, "type": "user", "promptId": "prompt", "message": {"content": "fixture"}}
        def response(key, output):
            return {**root, "type": "assistant", "effort": "medium", "message": {"id": key, "model": "model",
                "usage": {"input_tokens": 5, "cache_creation_input_tokens": 30,
                          "cache_read_input_tokens": 60, "output_tokens": output}}}
        tool = {**root, "type": "user", "promptId": "prompt", "toolUseResult": {},
                "message": {"content": [{"type": "tool_result"}]}}
        end = {**root, "type": "system", "subtype": "turn_duration", "durationMs": 1234}
        write(path, [prompt, response("a", 1), response("a", 10), tool, response("b", 20), end])
        for _ in range(2):
            collect.store(self.db, *collect.claude_records(path))
        result = collect.aggregates(self.db)[0]
        self.assertEqual((result["records"], result["turns"], result["input"], result["cached_read"],
                          result["cache_write"], result["fresh_input"], result["output"], result["seconds"]),
                         (2, 1, 190, 120, 60, 10, 30, 1.234))
        self.assertIsNone(result["reasoning"])
        self.assertEqual((result["requests"], result["first_input"], result["peak_cache_write"],
                          result["median_per_turn"]["context_growth"]), (2, 95, 30, 0))
        self.assertEqual(collect.aggregates(self.db, spike=30)[0]["cache_write_spikes"], 2)

    def replay(self, total=210):
        path = self.root / "rollout.jsonl"
        def request(key, inputs, cumulative):
            return {"type": "token_usage_record", "payload": {
                "turn_id": "turn", "response_id": key,
                "usage": {"input_tokens": inputs, "output_tokens": 4},
                "turn_token_usage": {"input_tokens": cumulative, "output_tokens": 8}}}
        write(path, [
            {"type": "session_meta", "payload": {"cwd": str(collect.PROJECT), "id": "session"}},
            codex_event("task_started", turn_id="turn"), request("a", 120, 120),
            request("a", 120, 120), request("b", 90, total), codex_event("task_complete", turn_id="turn"),
            codex_event("task_started", turn_id="active"), {
                "type": "token_usage_record",
                "payload": {"turn_id": "active", "turn_token_usage": {"input_tokens": 1}}}])
        collect.collect(self.db, "Codex", path)
        return collect.aggregates(self.db)[0]

    def test_codex_request_dedup_and_negative_growth(self):
        result = self.replay()
        self.assertEqual(result, self.replay())
        self.assertEqual((result["requests"], result["first_input"], result["last_input"],
                          result["peak_input"], result["mean_request_input"]), (2, 120, 90, 120, 105))
        self.assertEqual(result["median_per_turn"]["context_growth"], -30)
        self.assertIsNone(result["cache_write_spikes"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM codex_profiles").fetchone()[0], 1)

    def test_incomplete_request_detail_preserves_total(self):
        result = self.replay(300)
        self.assertEqual((result["input"], result["profiled_turns"]), (300, 0))
        self.assertIsNone(result["requests"])
        self.assertIsNone(result["median_per_turn"]["context_growth"])
        self.assertIsNone(result["uncached_input"])

    def test_legacy_codex_turn_does_not_fabricate_a_request(self):
        self.replay()
        collect.store(self.db, [("Codex", "session:legacy", "session", "legacy", "model",
                                 "medium", None, "codex_delta", 50, 30, 0, 4, 0)],
                      [("Codex", "session", "legacy", None, None, "completed", 10)])
        result, = collect.aggregates(self.db)
        self.assertEqual((result["input"], result["profiled_turns"], result["observed_requests"]),
                         (260, 1, 2))
        self.assertIsNone(result["requests"])

    def add_turn(self, turn, tokens, model="sonnet", status="completed", phase="implementation"):
        ids = ("Codex" if model == "codex-auto-review" else "Claude Code", "session", turn)
        start, end = "2026-12-29T06:00:00Z", "2026-12-29T06:01:00Z"
        collect.store(self.db, [(ids[0], turn, *ids[1:], model, "medium", end, "claude_message",
                                 tokens, 5, 5, 4, 1)], [(*ids, start, end, status, 60)])
        self.db.execute("INSERT INTO labels VALUES (?,?,?,?,?)", (*ids, turn, phase))

    def test_cohort_and_medians(self):
        self.add_turn("a", 50)
        self.add_turn("b", 100)
        self.add_turn("c", 300, status="completion_unconfirmed")
        self.add_turn("review", 200, model="codex-auto-review")
        filters = dict(completed=True, work=True, effort="medium")
        record, = collect.aggregates(self.db, since="2026-12-29T06:00:00Z", **filters)
        self.assertEqual((record["turns"], record["requests"], record["median_per_turn"]["uncached_input"]),
                         (2, 2, 70))
        self.assertEqual(collect.aggregates(self.db, until="2026-12-29T06:01:00Z", **filters), [])
        self.assertEqual(collect.aggregates(self.db, effort="high"), [])

    def test_comparisons_require_completed_matching_tasks(self):
        self.add_turn("old", 80)
        self.add_turn("new", 40)
        self.add_turn("other", 20, model="opus")
        self.add_turn("plan", 20, phase="plan")
        self.add_turn("interrupted", 20, status="interrupted")
        with redirect_stdout(io.StringIO()):
            result = collect.compare(self.db, "old", "new")
            self.assertEqual(result["baseline_minus_candidate"]["uncached_input"], 40)
            for task in ("other", "plan", "interrupted"):
                self.assertIsNone(collect.compare(self.db, "old", task)["baseline_minus_candidate"])
            self.db.execute("INSERT INTO labels VALUES ('Claude Code','session','active','new','implementation')")
            self.assertIsNone(collect.compare(self.db, "old", "new")["baseline_minus_candidate"])

    def test_missing_values_are_unknown(self):
        self.assertEqual(collect.claude_usage({"input_tokens": 4, "output_tokens": 6}), (None, None, None, 6, None))
        self.assertEqual(collect.codex_usage({"input_tokens": 10}), (10, None, None, None, None))

class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        paths = patch.multiple(collect, DB=root / "ledger.db", CODEX=root / "sessions",
                               CLAUDE=root / "project")
        enabled = patch("project.tracking", return_value=True)
        enabled.start()
        self.addCleanup(enabled.stop)
        paths.start()
        self.addCleanup(paths.stop)
        self.db = collect.database(collect.DB)
        self.addCleanup(self.db.close)
        self.codex = collect.CODEX / "day" / "rollout-child.jsonl"
        self.claude = collect.CLAUDE / "chat.jsonl"
        self.codex.parent.mkdir(parents=True)
        self.claude.parent.mkdir()
        self.events = [
            {"type": "session_meta", "payload": {"cwd": str(collect.PROJECT), "id": "child"}},
            codex_event("task_started", turn_id="turn"),
            codex_event("token_usage_record", turn_id="turn", turn_token_usage={"input_tokens": 20})]
        self.reply = {"type": "assistant", "message": {"id": "msg", "usage": {"output_tokens": 8}}}
        write(self.codex, self.events + [codex_event("turn_aborted", turn_id="turn")])
        write(self.claude, [{"type": "user", "promptId": "p", "message": {"content": "private text"}},
                            self.reply, {"type": "system", "subtype": "turn_duration",
                                         "timestamp": "2026-12-29T01:00:00Z"}])

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.argv", ["usage.py", *args]), redirect_stdout(out), redirect_stderr(err):
            collect.main()
        return out.getvalue(), err.getvalue()

    def test_start_without_transcript_recovers_both_and_skips_unchanged_files(self):
        event = {"hook_event_name": "SessionStart", "cwd": str(collect.PROJECT)}
        out = io.StringIO()
        with patch("sys.stdin", io.StringIO(json.dumps(event))), redirect_stdout(out):
            collect.hook("Claude Code")
        self.assertIn("added=2", out.getvalue())
        self.assertEqual(dict(self.db.execute("SELECT assistant,status FROM turns")),
                         {"Claude Code": "completed", "Codex": "interrupted"})
        with patch.object(collect, "rows", side_effect=AssertionError("unchanged file")):
            out, err = self.cli("report", "--completed")
        self.assertEqual(json.loads(out)["output"], 8)
        self.assertIn("last_success", err)
        self.assertNotIn("private text", str(list(self.db.iterdump())))
        self.assertNotIn(str(self.codex), str(list(self.db.iterdump())))

    def test_late_turn_and_new_child_with_unchanged_parent(self):
        write(self.codex, self.events)
        self.cli("recent")
        self.assertEqual(self.db.execute("SELECT count(*) FROM usage").fetchone()[0], 1)
        self.db.execute("INSERT INTO labels VALUES ('Codex','child','turn','task','plan')")
        self.db.commit()
        child = collect.CLAUDE / "chat" / "subagents" / "worker.jsonl"
        child.parent.mkdir(parents=True)
        response = {"type": "assistant", "timestamp": "2026-12-29T01:00:00Z",
                    "message": {"id": "worker", "usage": {"output_tokens": 3}}}
        write(child, [response, response])
        write(self.codex, self.events + [codex_event("task_complete", turn_id="turn")])
        out, err = self.cli("report", "--task", "task")
        self.assertEqual(json.loads(out)["input"], 20)
        self.assertIn("added=2", err)
        self.assertEqual(self.db.execute("SELECT status FROM turns WHERE turn_id='subagent:worker'").fetchone(),
                         ("completion_unconfirmed",))
        before = collect.aggregates(self.db)
        self.cli("collect")
        self.assertEqual(collect.aggregates(self.db), before)
        self.assertEqual(sum(a["records"] for a in before), 3)

    def test_failed_file_retries_without_advancing_success_or_losing_other_records(self):
        with patch.object(collect, "codex_records", side_effect=PermissionError("private path")):
            out, err = self.cli("report")
        self.assertEqual(json.loads(out)["output"], 8)
        self.assertIn("failed=1", err)
        self.assertIn("last_success=never", err)
        self.assertNotIn("private path", err)
        out, err = self.cli("report")
        self.assertIn("added=1", err)
        self.assertEqual(len(out.splitlines()), 2)
        self.assertNotIn("last_success=never", err)

    def test_explicit_snapshot_stays_isolated(self):
        out, err = self.cli("--db", str(collect.DB.with_name("snapshot.db")), "report")
        self.assertIn("No matching", out)
        self.assertFalse(err)

    def test_late_write_during_scan_is_not_checkpointed(self):
        parse = collect.codex_records
        write(self.codex, self.events)
        def finish(*args):
            result = parse(*args)
            write(self.codex, self.events + [codex_event("task_complete", turn_id="turn")])
            return result
        with patch.object(collect, "codex_records", side_effect=finish):
            self.assertEqual(collect.reconcile(self.db)["failed"], 1)
        retry = collect.reconcile(self.db)
        self.assertEqual((retry["scanned"], retry["added"], retry["failed"]), (1, 1, 0))
        self.assertEqual(collect.reconcile(self.db)["scanned"], 0)

    def test_partial_json_keeps_last_success_and_retries_valid_prefix(self):
        first = collect.reconcile(self.db)
        with self.claude.open("a") as handle:
            handle.write('{"type":')
        for _ in range(2):
            check = collect.reconcile(self.db)
            self.assertEqual(check, dict(scanned=1, added=0, failed=1, last_success=first["last_success"]))
        with self.claude.open("a") as handle:
            handle.write('"assistant","message":{"id":"late","usage":{"output_tokens":3}}}\n')
        self.assertEqual(collect.reconcile(self.db)["added"], 1)
        self.assertEqual(collect.aggregates(self.db, assistant="Claude Code")[0]["output"], 11)

    def test_deadline_and_other_project_do_not_change_totals(self):
        write(self.codex, [{"type": "session_meta", "payload": {"cwd": "/elsewhere", "id": "other"}},
                           *self.events[1:], codex_event("task_complete", turn_id="turn")])
        check = collect.reconcile(self.db, deadline=0)
        self.assertEqual((check["failed"], check["last_success"]), (1, "never"))
        self.assertEqual(collect.reconcile(self.db)["added"], 1)
        self.assertEqual(collect.aggregates(self.db, assistant="Codex"), [])

    def test_disabled_tracking_keeps_reports_offline(self):
        with patch("project.tracking", return_value=False), patch.object(
                collect, "reconcile", side_effect=AssertionError("tracking disabled")):
            for args in [("report",), ("recent",)]:
                out, err = self.cli(*args)
                self.assertFalse(err)
            with self.assertRaises(SystemExit) as empty:
                self.cli("compare", "--baseline", "a", "--candidate", "b")
            self.assertEqual(empty.exception.code, 2)

if __name__ == "__main__":
    unittest.main()
