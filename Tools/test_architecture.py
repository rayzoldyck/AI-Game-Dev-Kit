"""Exercise the quality gate on temporary source and Git indexes."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import architecture
from pathlib import Path

TOOL = Path(__file__).with_name("architecture.py").resolve()


class CycleTests(unittest.TestCase):
    def test_direct_and_indirect_cycles(self):
        self.assertEqual(architecture.cycles([("X", "Y"), ("Y", "Z")]), [])
        self.assertEqual(architecture.cycles([("X", "Y"), ("Y", "Z"), ("Z", "X")]),
                         [("X", "Y", "Z", "X")])
        self.assertEqual(architecture.cycles([("B", "A"), ("A", "B")]), [("A", "B", "A")])

    def test_external_sources_excluded(self):
        self.assertFalse(architecture.eligible(Path("src/node_modules/vendor.ts")))
        self.assertFalse(architecture.eligible(Path("Assets/ThirdParty/Tool.cs")))
        self.assertTrue(architecture.eligible(Path("src/menu.ts")))


class DiscoveryTests(unittest.TestCase):
    """Synthetic editor folders. These run on machines without Unity."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        project = self.home / "project"
        project.mkdir()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(project)
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("UNITY_SCRIPTING", None)
        # Look only in the temporary home, never in editors installed on this machine.
        hub = mock.patch.object(architecture, "editor_roots", create=True,
                                return_value=[self.home / "Editor"])
        hub.start()
        self.addCleanup(hub.stop)

    def pin(self, version):
        path = Path("ProjectSettings/ProjectVersion.txt")
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"m_EditorVersion: {version}\n")

    def editor(self, version, folder="Unity.app/Contents/Resources/Scripting"):
        path = self.home / "Editor" / version / folder
        path.mkdir(parents=True)
        return path

    def write(self, path, text=""):
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text)

    def roslyn(self, folder, runtime):
        for name in ("csc.dll", "Microsoft.CodeAnalysis.dll", "Microsoft.CodeAnalysis.CSharp.dll"):
            self.write(folder / name)
        config = {"runtimeOptions": {"framework": {"name": "Microsoft.NETCore.App", "version": runtime}}}
        self.write(folder / "csc.runtimeconfig.json", json.dumps(config))

    def host(self, folder, *runtimes):
        self.write(folder / ("dotnet.exe" if os.name == "nt" else "dotnet"))
        for runtime in runtimes:
            self.write(folder / "shared/Microsoft.NETCore.App" / runtime / "System.Runtime.dll")

    def legacy(self, folder):
        self.host(folder / "NetCoreRuntime", "6.0.21")
        self.roslyn(folder / "DotNetSdkRoslyn", "6.0.21")

    def modern(self, folder, *sdks):
        self.host(folder / "DotNetSdk", "10.0.11")
        for sdk in sdks:
            self.roslyn(folder / "DotNetSdk/sdk" / sdk / "Roslyn/bincore", "10.0.11")

    def test_legacy_layout(self):
        self.pin("6000.3.1f1")
        folder = self.editor("6000.3.1f1")
        self.legacy(folder)
        self.assertEqual(architecture.scripting(), folder)
        dotnet, roslyn, framework = architecture.toolchain(folder)
        self.assertEqual(dotnet.parent, folder / "NetCoreRuntime")
        self.assertEqual(roslyn, folder / "DotNetSdkRoslyn")
        self.assertEqual(framework.name, "6.0.21")

    def test_sdk_layout_on_each_platform(self):
        for version, place in (("6000.7.1f1", "Unity.app/Contents/Resources/Scripting"),
                               ("6000.7.2f1", "Editor/Data/Resources/Scripting")):
            with self.subTest(place):
                self.pin(version)
                folder = self.editor(version, place)
                self.modern(folder, "10.0.303")
                self.assertEqual(architecture.scripting(), folder)
                dotnet, roslyn, framework = architecture.toolchain(folder)
                self.assertEqual(dotnet.parent, folder / "DotNetSdk")
                self.assertEqual(roslyn, folder / "DotNetSdk/sdk/10.0.303/Roslyn/bincore")
                self.assertEqual(framework, folder / "DotNetSdk/shared/Microsoft.NETCore.App/10.0.11")

    def test_newest_complete_sdk_wins(self):
        folder = self.editor("6000.7.1f1")
        self.modern(folder, "10.0.99", "10.0.303", "10.0.303-rc.1", "9.0.400", "notes")
        self.assertEqual(architecture.toolchain(folder)[1].parents[1].name, "10.0.303")
        (folder / "DotNetSdk/sdk/10.0.303/Roslyn/bincore/csc.dll").unlink()
        self.assertEqual(architecture.toolchain(folder)[1].parents[1].name, "10.0.303-rc.1")

    def test_runtime_matches_the_compiler(self):
        folder = self.editor("6000.7.1f1")
        self.modern(folder, "10.0.303")
        self.host(folder / "DotNetSdk", "9.0.90", "10.0.2", "10.0.12", "11.0.1")
        self.assertEqual(architecture.toolchain(folder)[2].name, "10.0.12")

    def test_runtime_older_than_the_compiler_is_reported(self):
        folder = self.editor("6000.7.1f1")
        self.host(folder / "DotNetSdk", "9.0.90")
        self.roslyn(folder / "DotNetSdk/sdk/10.0.303/Roslyn/bincore", "10.0.11")
        with self.assertRaisesRegex(ValueError, "10.0.11"):
            architecture.toolchain(folder)

    def test_override_wins_and_is_never_replaced(self):
        self.pin("6000.7.1f1")
        self.modern(self.editor("6000.7.1f1"), "10.0.303")
        for layout in (self.legacy, lambda path: self.modern(path, "10.0.100")):
            custom = Path(tempfile.mkdtemp(dir=self.home))
            layout(custom)
            os.environ["UNITY_SCRIPTING"] = str(custom)
            self.assertEqual(architecture.scripting(), custom)
            self.assertTrue(architecture.toolchain(custom)[1].is_relative_to(custom))
        os.environ["UNITY_SCRIPTING"] = str(self.home / "empty")
        with self.assertRaisesRegex(ValueError, "empty"):
            architecture.toolchain(architecture.scripting())

    def test_each_missing_component_is_named(self):
        self.pin("6000.7.1f1")
        folder = self.editor("6000.7.1f1")
        self.modern(folder, "10.0.303")
        # A complete neighbour must not be borrowed for a project pinned to another version.
        self.legacy(self.editor("6000.3.1f1"))
        sdk = folder / "DotNetSdk/sdk/10.0.303/Roslyn/bincore"
        for path in (architecture.toolchain(folder)[0], *sorted(sdk.iterdir()),
                     folder / "DotNetSdk/shared/Microsoft.NETCore.App/10.0.11/System.Runtime.dll"):
            with self.subTest(path.name):
                hidden = path.with_name("hidden")
                path.rename(hidden)
                expected = "runtime" if path.name == "System.Runtime.dll" else path.name
                with self.assertRaisesRegex(ValueError, expected) as caught:
                    architecture.scripting()
                self.assertNotIsInstance(caught.exception, architecture.NoEditor)
                hidden.rename(path)
        self.assertEqual(architecture.scripting(), folder)

    def test_absent_editor_is_not_an_incomplete_one(self):
        self.pin("6000.7.1f1")
        self.legacy(self.editor("6000.3.1f1"))
        with self.assertRaisesRegex(architecture.NoEditor, "6000.7.1f1"):
            architecture.scripting()


class ArchitectureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # An installed editor this tool cannot use is a failure. Only a missing one is a skip.
        try:
            architecture.scripting()
        except architecture.NoEditor as error:
            raise unittest.SkipTest(str(error))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        (self.root / "Assets").mkdir()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True)

    def source(self, name, text):
        path = self.root / "Assets" / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text)

    def check(self, *args, code=0):
        result = subprocess.run([sys.executable, "-B", str(TOOL), "--json", *args],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        if code == 2:
            self.assertIn("Architecture check incomplete", result.stderr)
            return
        return json.loads(result.stdout)

    def test_real_type_edges_and_long_cycles(self):
        self.source("A.cs", "namespace N { class A { B partner; } }")
        self.source("B.cs", "namespace N { class B { void Use() { C.Call(); } } }")
        self.source("C.cs", "namespace N { class C { public static void Call() {} A[] items; } }")
        data = self.check(code=1)
        self.assertIn(["N.A", "N.B", "N.C", "N.A"], data["cycles"])

    def test_comments_literals_shadowing_and_vendor_files(self):
        self.source("A.cs", 'class A { B partner; }')
        self.source("B.cs", 'class B { int A; string s = "A"; /* A */ int X() => A; }')
        self.source("Other.cs", "namespace Other { class A { } }")
        self.source("Generated.cs", "// <auto-generated>\nclass Generated {}")
        self.source("ThirdParty/Bad.cs", "not valid code")
        self.assertEqual(self.check()["files"], 3)

    def test_staged_cycle_cannot_hide_behind_unstaged_fix(self):
        self.source("A.cs", "class A { B partner; }")
        self.source("B.cs", "class B { A partner; }")
        self.git("add", "Assets")
        self.source("B.cs", "class B {}")
        self.assertEqual(self.check()["cycles"], [])
        self.assertEqual(self.check("--staged", code=1)["cycles"], [["A", "B", "A"]])

    def test_known_pair_does_not_allow_longer_cycle(self):
        (self.root / "ARCHITECTURE.md").write_text("- Known cycle: A <-> B\n")
        self.source("A.cs", "class A { B partner; }")
        self.source("B.cs", "class B { A partner; }")
        self.assertEqual(self.check()["known"], [["A", "B", "A"]])
        self.source("B.cs", "class B { A partner; C other; }")
        self.source("C.cs", "class C { A partner; }")
        self.assertIn(["A", "B", "C", "A"], self.check(code=1)["cycles"])

    def test_review_thresholds_only_warn_and_diff(self):
        self.source("A.cs", "class A { void Walk() {\n" + "\n" * 48 + "} }\n" + "// line\n"*250)
        first = self.check()
        self.assertFalse(first["warnings"])
        baseline = self.root / "base.json"
        baseline.write_text(json.dumps(first))
        self.source("A.cs", "class A { void Walk() {\n" + "\n" * 49 + "} }\n" + "// line\n"*250)
        data = self.check("--compare", str(baseline))
        self.assertEqual(len(data["warnings"]), 2)
        self.assertEqual(len(data["added"]), 2)
        self.assertFalse(data["resolved"])

    def test_hook_preserves_custom_hook(self):
        hook = self.root / ".git/hooks/pre-commit"
        hook.write_text("# existing")
        result = subprocess.run([sys.executable, "-B", str(TOOL), "--install-hook"],
                                cwd=self.root, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(hook.read_text(), "# existing")

    def test_precommit_blocks_cycle_even_if_patch_adds_its_own_exemption(self):
        self.source("A.cs", "class A { B other; }")
        self.source("B.cs", "class B { A other; }")
        (self.root / "ARCHITECTURE.md").write_text("- Known cycle: A <-> B\n")
        self.git("add", ".")
        subprocess.run([sys.executable, "-B", str(TOOL), "--install-hook"], cwd=self.root,
                       check=True, capture_output=True)
        result = subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@localhost",
                                 "commit", "-qm", "fixture"], cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("BLOCK A -> B -> A", result.stderr)

    def test_invalid_syntax_and_empty_input_are_not_success(self):
        self.check(code=2)
        self.source("Bad.cs", "class Bad {")
        self.check(code=2)
