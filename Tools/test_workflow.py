#!/usr/bin/env python3
"""Exercise the shared runner and context selector without opening Unity."""
import io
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
