#!/usr/bin/env python3
"""Regression fixtures for local usage accounting; no assistant calls."""
import json
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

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

if __name__ == "__main__":
    unittest.main()
