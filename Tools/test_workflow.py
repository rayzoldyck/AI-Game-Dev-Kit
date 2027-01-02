#!/usr/bin/env python3
"""Exercise the shared runner, context selector and workflow commands without opening Unity."""
import io
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

import context
import run
import workflow

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_open_unity_project_is_found_for_every_path_spelling(self):
        project = self.root / "My Game"
        path = project.as_posix()
        def blocked(argument):
            listing = subprocess.CompletedProcess([], 0, f"Unity -projectPath {argument}\n", "")
            with patch.object(workflow.subprocess, "run", return_value=listing), redirect_stdout(io.StringIO()):
                try:
                    workflow.closed(project)
                except ValueError:
                    return True
            return False
        for argument in (path, path + "/", path + " -batchmode", path + "/ -batchmode",
                         f'"{path}"', f'"{path}/"', f'"{path}" -batchmode'):
            self.assertTrue(blocked(argument), argument)
        for argument in (path + "-2", path + "2", path + "/Sub", f'"{path}/Sub"'):
            self.assertFalse(blocked(argument), argument)

    def test_heading_range_keeps_children_and_skips_fenced_headings(self):
        lines = ["# Parent", "## Child", "~~~", "# Parent", "~~~", "body", "# Next"]
        self.assertEqual(context.heading_range(lines, "Parent"), range(6))
        for title in ("Missing", "Parent"):
            with self.assertRaises(ValueError):
                context.heading_range(lines + ["# Parent"], title)

    def test_overlapping_selections_preserve_line_numbers(self):
        doc = self.root / "Doc.md"
        doc.write_text("# Title\n## Part\none\ntwo\n## Next\nthree\nfour\n")
        output = io.StringIO()
        with patch.object(context, "PROJECT", self.root), redirect_stdout(output):
            context.extract([str(doc), "--heading", "Part", "--lines", "1:2",
                             "--find", "two", "--around", "1"])
        self.assertEqual(output.getvalue().splitlines(),
                         ["1: # Title", "2: ## Part", "3: one", "4: two", "5: ## Next"])

    def test_invalid_selectors_and_outside_paths_fail(self):
        source = self.root / "file.cs"
        source.write_text("one\n")
        with patch.object(context, "PROJECT", self.root), redirect_stderr(io.StringIO()):
            for args in (["--lines", "0:1"], ["--lines", "1:2"], ["--find", "none"], []):
                with self.assertRaises(SystemExit):
                    context.extract([str(source)] + args)
            with self.assertRaises(SystemExit):
                context.extract([__file__, "--lines", "1:1"])

    def command(self, *args):
        """Run one workflow action inside the temporary folder and return what it prints."""
        output = io.StringIO()
        with patch.object(workflow, "ROOT", self.root), patch.object(workflow, "lock", return_value=self.root / "lock"), \
                patch.object(sys, "argv", ["workflow.py", *args]), redirect_stdout(output):
            workflow.main()
        return output.getvalue()

    def test_no_work_starts_under_a_lock_of_someone_else(self):
        """Later lock checks would also stop these actions, but only after their work was done."""
        for owner in (None, "other\ntheir task\n", "s-2\ntheir task\n"):
            if owner:
                (self.root / "lock").mkdir(exist_ok=True)
                (self.root / "lock/owner").write_text(owner)
            for args in (["review"], ["run", "--job", "test"], ["notes"], ["release"]):
                for session in ([], ["--session", "s"]):
                    with self.subTest((owner, args, session)):
                        work = [patch.object(workflow, name) for name in ("status", "git", "settings", "closed", "handover", "local", "subprocess")]
                        calls = [item.start() for item in work]
                        try:
                            with self.assertRaisesRegex(ValueError, "Acquire the writer lock"):
                                self.command(*args, *session)
                        finally:
                            patch.stopall()
                        self.assertEqual([call.mock_calls for call in calls], [[]] * len(calls))
            if owner:
                self.assertEqual((self.root / "lock/owner").read_text(), owner)

    def test_review_notices_a_lock_lost_during_the_work(self):
        (self.root / "lock").mkdir()
        (self.root / "lock/owner").write_text("s\n")
        def lose(_):
            (self.root / "lock/owner").write_text("other\n")
        with patch.object(workflow, "status", return_value=""), patch.object(workflow, "git", return_value="none"), \
                patch.object(workflow.subprocess, "run"), patch.object(workflow, "settings", return_value=dict(engine="generic")), \
                patch.object(workflow, "handover", side_effect=lose) as handover, self.assertRaisesRegex(ValueError, "Acquire the writer lock"):
            self.command("review", "--session", "s")
        handover.assert_called_once()

    def test_handover_shows_the_status_and_judges_nothing(self):
        with patch.object(workflow, "status", return_value=""):
            for text in ("M0 is current.\n\nNext action: Blocked by QA.", "Наступна дія: намалювати мапу.", ""):
                (self.root / "STATUS.md").write_text(text, encoding="utf-8")
                with self.subTest(text):
                    self.assertEqual(self.command("handover").strip(), text)
            (self.root / "STATUS.md").unlink()
            with self.assertRaises(OSError):
                self.command("handover")

    def test_damaged_settings_and_paths_are_named_without_private_folders(self):
        for text in ("{", "[]", '{"engine": 5}', "{}"):
            (self.root / "gamekit.json").write_text(text)
            with self.subTest(text), patch.object(workflow, "settings", lambda: json.loads((self.root / "gamekit.json").read_text())), \
                    self.assertRaisesRegex(ValueError, "^gamekit.json "):
                workflow.engine(workflow.configuration())
        with patch.object(workflow, "ROOT", self.root):
            for name, shown in ((self.root / "docs/gone.md", "docs/gone.md: "), (self.root.parent / "gone.md", "gone.md: ")):
                with self.assertRaises(OSError) as caught:
                    name.read_text()
                self.assertTrue(workflow.explain(caught.exception).startswith(shown))
                self.assertNotIn(str(self.root.parent), workflow.explain(caught.exception))

    def launch(self, *jobs):
        args = ["run.py", "--parallel", "2"]
        for job in jobs:
            args.extend(["--job", shlex.join([sys.executable, "-c", job])])
        output = io.StringIO()
        with patch.object(run, "LOGS", self.root), patch.object(sys, "argv", args), redirect_stdout(output):
            status = run.main()
        return status, output.getvalue()

    def test_waits_for_both_jobs_and_keeps_failure_log(self):
        status, summary = self.launch("import sys; print('warning here', file=sys.stderr); sys.exit(7)",
                                      "import time; time.sleep(.05); print('x'*5000); print('finished')")
        self.assertEqual(status, 1)
        self.assertIn("exit=7", summary)
        self.assertIn("diagnostic_lines=1", summary)
        self.assertIn("finished", summary)
        self.assertLess(len(summary), 600)
        folder, = self.root.iterdir()
        self.assertEqual((folder / "1.log").read_text(), "warning here\n")
        self.assertEqual((folder / "2.log").read_text(), "x"*5000 + "\nfinished\n")

    def test_unique_logs_and_missing_executable(self):
        for _ in range(2):
            self.assertEqual(self.launch("print('hello world')")[0], 0)
        self.assertEqual(len(list(self.root.iterdir())), 2)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(run.run((["/missing-gamekit-executable"], self.root / "failed.log")), 127)

if __name__ == "__main__":
    unittest.main()
