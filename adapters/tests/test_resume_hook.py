"""Tests for adapters/learnloop-resume-hook.sh. Each case runs the real script in a subprocess."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "adapters" / "learnloop-resume-hook.sh"
CLI = ROOT / "skill" / "learnloop" / "scripts" / "learnloop.py"
MARKER = "# learnloop resume"
HEADER = "[learnloop] Automatic briefing"


def clean_path(*extra):
    """A PATH with python3 and the system tools but no `learnloop`."""
    parts = [*extra, str(Path(sys.executable).parent), "/usr/bin", "/bin"]
    return os.pathsep.join(parts)


class HookTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.ws = self.tmp / "ws"
        self.ws.mkdir()
        self.home = self.tmp / "learnloop-home"  # never the real ~/.learnloop
        r = subprocess.run([sys.executable, str(CLI), "init"], cwd=self.ws,
                           env=dict(os.environ, LEARNLOOP_HOME=str(self.home)),
                           capture_output=True, text=True, input="")
        self.assertEqual(r.returncode, 0, r.stderr)
        (self.ws / "MISSION.md").write_text("# Mission\n\n## Why\nLearn closures.\n")
        self.outside = self.tmp / "outside"
        self.outside.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def run_hook(self, args=(), stdin="", cwd=None, path=None, hook=HOOK, extra_env=None):
        env = {k: v for k, v in os.environ.items() if k not in ("LEARNLOOP_GRADER",)}
        env["PATH"] = path if path is not None else clean_path()
        env["LEARNLOOP_TODAY"] = "2026-01-01"
        env["LEARNLOOP_HOME"] = str(self.home)
        env.update(extra_env or {})
        return subprocess.run([str(hook), *args], cwd=cwd or self.tmp, env=env,
                              capture_output=True, text=True, input=stdin, timeout=60)

    def assertBriefing(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith(HEADER), r.stdout[:200])
        self.assertIn(MARKER, r.stdout)
        self.assertIn(f"workspace: {self.ws}", r.stdout)

    def assertSilent(self, r):
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "")

    def test_argument_inside_workspace(self):
        self.assertBriefing(self.run_hook([str(self.ws)]))

    def test_stdin_json_cwd(self):
        self.assertBriefing(self.run_hook(stdin=json.dumps({"cwd": str(self.ws), "source": "compact"})))

    def test_pwd_fallback(self):
        self.assertBriefing(self.run_hook(cwd=self.ws))

    def test_subdirectory_of_workspace(self):
        sub = self.ws / "lessons" / "deep"
        sub.mkdir(parents=True)
        self.assertBriefing(self.run_hook([str(sub)]))
        self.assertBriefing(self.run_hook(stdin=json.dumps({"cwd": str(sub)})))

    def test_argument_beats_stdin(self):
        r = self.run_hook([str(self.ws)], stdin=json.dumps({"cwd": str(self.outside)}))
        self.assertBriefing(r)

    def test_stdin_beats_pwd(self):
        r = self.run_hook(stdin=json.dumps({"cwd": str(self.ws)}), cwd=self.outside)
        self.assertBriefing(r)

    def test_outside_workspace_is_silent(self):
        self.assertSilent(self.run_hook([str(self.outside)]))
        self.assertSilent(self.run_hook(stdin=json.dumps({"cwd": str(self.outside)})))
        self.assertSilent(self.run_hook(cwd=self.outside))

    def test_nonexistent_directory_is_silent(self):
        self.assertSilent(self.run_hook([str(self.tmp / "nope")]))

    def test_malformed_stdin_json_falls_back_to_pwd(self):
        self.assertSilent(self.run_hook(stdin="{not json", cwd=self.outside))
        self.assertBriefing(self.run_hook(stdin="{not json", cwd=self.ws))

    def test_stdin_json_without_cwd_or_wrong_type(self):
        for body in ('{"source": "startup"}', '{"cwd": 5}', '[1, 2]', '"text"', ''):
            with self.subTest(body=body):
                self.assertSilent(self.run_hook(stdin=body, cwd=self.outside))
                self.assertBriefing(self.run_hook(stdin=body, cwd=self.ws))

    def test_cli_missing_exits_zero_silently(self):
        lone = self.tmp / "relocated"
        lone.mkdir()
        copy = lone / HOOK.name
        shutil.copy2(HOOK, copy)
        r = self.run_hook([str(self.ws)], hook=copy)
        self.assertSilent(r)
        self.assertEqual(r.stderr, "")

    def test_cli_on_path_is_preferred(self):
        bindir = self.tmp / "bin"
        bindir.mkdir()
        stub = bindir / "learnloop"
        stub.write_text("#!/bin/sh\necho STUB-BRIEFING \"$@\"\n")
        stub.chmod(0o755)
        r = self.run_hook([str(self.ws)], path=clean_path(str(bindir)))
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.startswith(HEADER))
        self.assertIn("STUB-BRIEFING resume", r.stdout)

    def test_failing_cli_prints_nothing(self):
        bindir = self.tmp / "bin"
        bindir.mkdir()
        stub = bindir / "learnloop"
        stub.write_text("#!/bin/sh\necho partial output\nexit 3\n")
        stub.chmod(0o755)
        self.assertSilent(self.run_hook([str(self.ws)], path=clean_path(str(bindir))))

    def test_hanging_cli_is_cut_off_after_about_ten_seconds(self):
        bindir = self.tmp / "bin"
        bindir.mkdir()
        stub = bindir / "learnloop"
        stub.write_text("#!/bin/sh\nsleep 30\necho late\n")
        stub.chmod(0o755)
        start = time.monotonic()
        r = self.run_hook([str(self.ws)], path=clean_path(str(bindir)))
        self.assertSilent(r)
        self.assertLess(time.monotonic() - start, 25)

    def test_works_through_a_symlink(self):
        link = self.tmp / "linked-hook"
        link.symlink_to(HOOK)
        self.assertBriefing(self.run_hook([str(self.ws)], hook=link))

    def test_attempt_in_progress_reaches_the_briefing(self):
        env = dict(os.environ, LEARNLOOP_TODAY="2026-01-01", LEARNLOOP_HOME=str(self.home))
        for args in (["add", "closures", "--title", "Closures", "--q", "q?", "--a", "a."],
                     ["start", "closures", "--kind", "independent", "--task", "Explain a closure"],
                     ["hint", "closures", "--note", "think about scope"]):
            r = subprocess.run([sys.executable, str(CLI), *args], cwd=self.ws, env=env,
                               capture_output=True, text=True, input="")
            self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_hook([str(self.ws)])
        self.assertBriefing(r)
        self.assertIn("hints given so far: 1", r.stdout)
        self.assertIn("think about scope", r.stdout)


if __name__ == "__main__":
    unittest.main()
