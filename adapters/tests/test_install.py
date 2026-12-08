"""Tests for install.sh. Each case runs the real script against throwaway directories: HOME, the bin
directory, the skills directory and the LaunchAgents directory are all overridden, and launchctl is
never called (LEARNLOOP_SKIP_LAUNCHCTL), so nothing on this machine changes."""
import os
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALL = ROOT / "install.sh"


class InstallTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.home = self.tmp / "home"
        self.bin = self.tmp / "bin"
        self.agents = self.tmp / "LaunchAgents"
        self.skills = self.tmp / "skills"
        self.home.mkdir()
        self.plist = self.agents / "com.learnloop.today.plist"

    def tearDown(self):
        self._tmp.cleanup()

    def install(self, *args, os_name="Darwin", env=None):
        full = {k: v for k, v in os.environ.items() if k not in ("LEARNLOOP_HOME",)}
        full.update(HOME=str(self.home), LEARNLOOP_BIN=str(self.bin), LEARNLOOP_SKILLS=str(self.skills),
                    LEARNLOOP_LAUNCH_AGENTS=str(self.agents), LEARNLOOP_SKIP_LAUNCHCTL="1",
                    LEARNLOOP_PI_EXTENSIONS=str(self.tmp / "pi"), LEARNLOOP_OS=os_name, **(env or {}))
        return subprocess.run(["bash", str(INSTALL), *args], env=full, capture_output=True, text=True,
                              input="", timeout=60)

    def test_without_the_flag_no_agent_is_written(self):
        r = self.install()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.agents.exists())
        self.assertTrue((self.bin / "learnloop").is_symlink())

    def test_daily_reminder_writes_a_launchd_agent(self):
        r = self.install("--daily-reminder", "09:05")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"linked   {self.plist} (daily at 09:05)", r.stdout)
        self.assertIn("skipped  launchctl (LEARNLOOP_SKIP_LAUNCHCTL is set", r.stdout)
        data = plistlib.loads(self.plist.read_bytes())
        self.assertEqual(data["Label"], "com.learnloop.today")
        self.assertEqual(data["ProgramArguments"], [str(self.bin / "learnloop"), "notify"])
        self.assertEqual(data["StartCalendarInterval"], {"Hour": 9, "Minute": 5})
        self.assertTrue(data["EnvironmentVariables"]["PATH"].startswith(f"{self.bin}:"))
        self.assertNotIn("LEARNLOOP_HOME", data["EnvironmentVariables"])

    def test_learnloop_home_is_carried_into_the_agent(self):
        self.install("--daily-reminder", "21:30", env={"LEARNLOOP_HOME": str(self.tmp / "lh")})
        data = plistlib.loads(self.plist.read_bytes())
        self.assertEqual(data["EnvironmentVariables"]["LEARNLOOP_HOME"], str(self.tmp / "lh"))
        self.assertEqual(data["StartCalendarInterval"], {"Hour": 21, "Minute": 30})

    def test_running_it_twice_is_ok_and_a_new_time_updates_the_agent(self):
        self.install("--daily-reminder", "09:00")
        r = self.install("--daily-reminder", "09:00")
        self.assertIn(f"ok       {self.plist}", r.stdout)
        r = self.install("--daily-reminder", "18:15")
        self.assertIn(f"linked   {self.plist} (daily at 18:15)", r.stdout)
        self.assertEqual(plistlib.loads(self.plist.read_bytes())["StartCalendarInterval"], {"Hour": 18, "Minute": 15})

    def test_bad_times_are_refused_and_change_nothing(self):
        for bad in ("9", "24:00", "09:60", "9:00", "noon", "09-00"):
            r = self.install("--daily-reminder", bad)
            self.assertEqual(r.returncode, 2, bad)
            self.assertIn("HH:MM", r.stderr)
        r = self.install("--daily-reminder")
        self.assertEqual(r.returncode, 2)
        self.assertFalse(self.agents.exists())
        self.assertFalse(self.bin.exists())

    def test_elsewhere_it_prints_a_crontab_line_and_changes_nothing(self):
        r = self.install("--daily-reminder", "07:45", os_name="Linux")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'45 7 * * * PATH="{self.bin}:/usr/local/bin:/usr/bin:/bin" "{self.bin}/learnloop" notify',
                      r.stdout)
        self.assertFalse(self.agents.exists())

    def test_a_plist_this_script_did_not_create_is_left_alone(self):
        self.agents.mkdir()
        self.plist.write_text("<plist>someone else's</plist>")
        r = self.install("--daily-reminder", "09:00")
        self.assertIn("skipped  ", r.stderr)
        self.assertEqual(self.plist.read_text(), "<plist>someone else's</plist>")
        r = self.install("--uninstall")
        self.assertTrue(self.plist.exists())
        self.assertNotIn("removed  " + str(self.plist), r.stdout)

    def test_uninstall_removes_the_agent_this_script_created(self):
        self.install("--daily-reminder", "09:00")
        self.assertTrue(self.plist.exists())
        r = self.install("--uninstall")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"removed  {self.plist}", r.stdout)
        self.assertFalse(self.plist.exists())
        self.assertFalse((self.bin / "learnloop").exists())
        again = self.install("--uninstall")
        self.assertNotIn("removed  " + str(self.plist), again.stdout)


if __name__ == "__main__":
    unittest.main()
