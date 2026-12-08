"""Tests for the workspace registry, `today`, `notify`, changes with reasons, deadlines, teaching
preferences, misconception-targeted reviews and the transcript. Every CLI call runs with
LEARNLOOP_HOME pointing at a throwaway directory (see Workspace.setUp in test_learnloop.py)."""
import importlib.util
import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import test_learnloop as base

BELIEF = "a closure copies the variable's value"


class DailyWorkspace(base.TargetWorkspace):
    """Two registered workspaces: self.ws (Alpha) and self.b (Beta)."""

    def setUp(self):
        super().setUp()
        (self.ws / "MISSION.md").write_text("# Mission: Alpha\n\n## Why\nTest.\n")
        self.b = self.new_workspace("beta", "Beta")

    def new_workspace(self, name, title):
        d = self.home / "spaces" / name
        self.run_cli("init", str(d))
        (d / "MISSION.md").write_text(f"# Mission: {title}\n\n## Why\nTest.\n")
        return d

    def add_to(self, ws, item, day="2026-01-01"):
        return self.run_cli("add", item, "--title", item.upper(), "--q", f"Q {item}?", "--a", f"A {item}",
                            cwd=ws, day=day)

    def today(self, day, *extra, cwd=None, ok=True):
        return self.run_cli("today", *extra, day=day, cwd=cwd or self.home, ok=ok)

    def snapshot(self, ws):
        return {str(p.relative_to(ws)): p.read_bytes() for p in sorted(ws.rglob("*")) if p.is_file()}


class RegistryTests(DailyWorkspace):
    def registry(self):
        return json.loads((self.home / "workspaces.json").read_text())["workspaces"]

    def test_init_registers_the_workspace_with_the_date(self):
        rows = self.registry()
        self.assertEqual([(r["path"], r["added"]) for r in rows],
                         [(str(self.ws), "2026-01-01"), (str(self.b), "2026-01-01")])

    def test_init_twice_does_not_duplicate(self):
        self.run_cli("resume")
        self.run_cli("resume")
        self.assertEqual(len(self.registry()), 2)

    def test_resume_registers_a_workspace_that_is_absent(self):
        (self.home / "workspaces.json").unlink()
        self.run_cli("resume", day="2026-02-03")
        self.assertEqual([(r["path"], r["added"]) for r in self.registry()], [(str(self.ws), "2026-02-03")])

    def test_a_registry_that_cannot_be_written_never_fails_the_command(self):
        blocker = self.home / "not-a-directory"
        blocker.write_text("x")
        r = self.run_cli("resume", env={"LEARNLOOP_HOME": str(blocker / "home")})
        self.assertIn("Stage:", r.stdout)
        corrupt = self.home / "corrupt"
        corrupt.mkdir()
        (corrupt / "workspaces.json").write_text("{not json")
        r = self.run_cli("resume", env={"LEARNLOOP_HOME": str(corrupt)})
        self.assertIn("Stage:", r.stdout)
        self.assertEqual((corrupt / "workspaces.json").read_text(), "{not json", "a corrupt registry is left alone")

    def test_tests_never_touch_the_real_home(self):
        self.assertNotEqual(self.home, Path.home() / ".learnloop")
        self.assertTrue((self.home / "workspaces.json").is_file(), "init wrote its registry under LEARNLOOP_HOME")

    def test_list_shows_title_and_whether_the_directory_exists(self):
        out = self.run_cli("workspaces", "list", cwd=self.home).stdout
        self.assertIn(f"{self.ws}  Alpha", out)
        self.assertIn(f"{self.b}  Beta", out)
        shutil.rmtree(self.b)
        rows = {r["path"]: r for r in json.loads(self.run_cli("workspaces", "list", "--json").stdout)}
        self.assertEqual((rows[str(self.ws)]["title"], rows[str(self.ws)]["exists"]), ("Alpha", True))
        self.assertEqual(rows[str(self.b)]["exists"], False)
        self.assertIn("[missing", self.run_cli("workspaces", "list").stdout)

    def test_add_needs_a_workspace_and_remove_needs_a_registered_path(self):
        plain = self.home / "plain"
        plain.mkdir()
        r = self.run_cli("workspaces", "add", str(plain), ok=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("not a teaching workspace", r.stderr)
        r = self.run_cli("workspaces", "remove", str(plain), ok=False)
        self.assertIn("is not registered", r.stderr)
        self.run_cli("workspaces", "remove", str(self.b))
        self.assertEqual([r["path"] for r in self.registry()], [str(self.ws)])
        self.assertIn("registered", self.run_cli("workspaces", "add", str(self.b)).stdout)
        self.assertIn("already registered", self.run_cli("workspaces", "add", str(self.b)).stdout)

    def test_prune_drops_paths_that_no_longer_exist(self):
        shutil.rmtree(self.b)
        out = self.run_cli("workspaces", "prune").stdout
        self.assertIn(f"dropped {self.b}", out)
        self.assertEqual([r["path"] for r in self.registry()], [str(self.ws)])
        self.assertIn("pruned 0 workspace(s), 1 left", self.run_cli("workspaces", "prune").stdout)


class TodayTests(DailyWorkspace):
    def setUp(self):
        super().setUp()
        self.add_to(self.ws, "a1")
        self.add_to(self.ws, "a2")
        self.add_to(self.b, "b1")

    def test_to_do_counts_reviews_and_estimates_minutes(self):
        out = self.today("2026-01-02").stdout
        self.assertIn("Today 2026-01-02", out)
        self.assertIn("To do\n- Alpha: 2 reviews due (~4 min); next: assess a1 (A1)", out)
        self.assertIn("- Beta: 1 review due (~2 min); next: assess b1 (B1)", out)

    def test_runs_from_any_directory(self):
        out = self.today("2026-01-02", cwd=self.home).stdout
        self.assertIn("Alpha", out)

    def test_nothing_due_shows_the_next_review_beside_the_next_item_to_learn(self):
        self.plan("later")
        out = self.today("2026-01-01").stdout
        self.assertIn("- Alpha: nothing due, next review 2026-01-02; next: assess a1 (A1)", out)

    def test_decayed_items_are_counted(self):
        self.run_cli("record", "a1", "--kind", "independent", "--grade", "good", day="2026-01-01")
        self.run_cli("record", "a1", "--kind", "retrieval", "--grade", "again", day="2026-01-09")
        out = self.today("2026-01-10").stdout
        self.assertIn("2 reviews due (~4 min), 1 DECAYED", out)

    def test_done_today_counts_reviews_attempts_lessons_and_graduations(self):
        self.run_cli("record", "a1", "--kind", "retrieval", "--grade", "good", day="2026-01-05")
        self.run_cli("record", "a2", "--kind", "retrieval", "--grade", "again", day="2026-01-05")
        self.run_cli("record", "a1", "--kind", "independent", "--grade", "good", day="2026-01-05")
        self.run_cli("record", "a1", "--kind", "guided", "--grade", "good", day="2026-01-05")
        self.add_to(self.ws, "a3", day="2026-01-05")
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a1", day="2026-01-05")
        self.run_cli("graduate", "t", day="2026-01-05")
        out = self.today("2026-01-05").stdout
        self.assertIn("Done today\n- Alpha: 1 review(s) passed, 1 failed; attempts: guided 1, independent 1; "
                      "lessons delivered: a3; graduated: t", out)
        self.assertNotIn("Done today\n- Beta", out)
        self.assertNotIn("Beta: 0", out)
        later = self.today("2026-01-06").stdout
        self.assertNotIn("Done today", later)

    def test_missed_lists_the_most_overdue_first_and_caps_at_five(self):
        for n in range(1, 8):
            self.add_to(self.b, f"m{n}", day=f"2026-01-0{n}")
        out = self.today("2026-01-20").stdout
        missed = out.split("Missed\n")[1]
        beta = next(ln for ln in missed.splitlines() if ln.startswith("- Beta"))
        self.assertIn("b1 (18d overdue), m1 (18d overdue), m2 (17d overdue), m3 (16d overdue), "
                      "m4 (15d overdue), +3 more", beta)
        self.assertEqual(beta.count("overdue"), 5)

    def test_a_reviewed_item_is_not_missed(self):
        self.run_cli("record", "a1", "--kind", "retrieval", "--grade", "good", day="2026-01-04")
        out = self.today("2026-01-04").stdout
        missed = out.split("Missed\n")[1]
        self.assertNotIn("a1", missed)
        self.assertIn("a2 (2d overdue)", missed)

    def test_deadline_lines_appear_for_targets_that_are_behind(self):
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a1,a2", "--deadline", "2026-01-03")
        out = self.today("2026-01-02").stdout
        self.assertIn("Deadlines\n- Alpha: Deadline: target t is behind: 2 item(s) left, 1 day(s) left "
                      "(deadline 2026-01-03)", out)

    def test_line_for_a_notification(self):
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a1,a2", "--deadline", "2026-01-03")
        self.assertEqual(self.today("2026-01-02", "--line").stdout,
                         "3 reviews due (~6 min): Alpha 2, Beta 1 · 1 target behind\n")
        self.assertEqual(self.today("2026-01-05", "--line").stdout,
                         "3 reviews due (~6 min): Alpha 2, Beta 1 · 3 missed · 1 target overdue\n")

    def test_line_is_empty_when_nothing_is_due_missed_or_behind(self):
        r = self.today("2026-01-01", "--line")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_json_carries_the_same_data(self):
        data = json.loads(self.today("2026-01-05", "--json").stdout)
        self.assertEqual(data["date"], "2026-01-05")
        alpha = next(w for w in data["workspaces"] if w["label"] == "Alpha")
        self.assertEqual((alpha["due"], alpha["minutes"], alpha["missed_total"]), (2, 4, 2))
        self.assertEqual(alpha["missed"][0]["days_overdue"], 3)
        self.assertEqual(alpha["next"]["id"], "a1")
        self.assertEqual(data["line"], "3 reviews due (~6 min): Alpha 2, Beta 1 · 3 missed")

    def test_a_workspace_that_fails_to_load_is_skipped_and_the_rest_still_print(self):
        (self.b / "state" / "items.json").write_text("{broken")
        r = self.today("2026-01-02")
        self.assertIn("- Alpha: 2 reviews due", r.stdout)
        self.assertRegex(r.stdout, rf"skipped {self.b}: .+")
        (self.b / "state" / "items.json").unlink()
        self.assertIn(f"skipped {self.b}: state/items.json is missing", self.today("2026-01-02").stdout)

    def test_a_registered_directory_that_is_gone_is_ignored_quietly(self):
        shutil.rmtree(self.b)
        out = self.today("2026-01-02").stdout
        self.assertNotIn("skipped", out)
        self.assertNotIn("Beta", out)

    def test_today_changes_nothing(self):
        self.run_cli("start", "a1", "--kind", "independent", "--task", "explain", day="2026-01-02")
        before = {w: self.snapshot(w) for w in (self.ws, self.b)}
        home_before = self.snapshot(self.home)
        self.today("2026-01-09")
        self.today("2026-01-09", "--json")
        self.today("2026-01-09", "--line")
        self.assertEqual({w: self.snapshot(w) for w in (self.ws, self.b)}, before)
        self.assertEqual(self.snapshot(self.home), home_before)
        self.assertIsNotNone(self.item("a1").get("attempt"), "a stale attempt must stay open")


class EmptyTodayTests(DailyWorkspace):
    def test_nothing_at_all(self):
        r = self.today("2026-01-02")
        self.assertEqual(r.stdout, "Today 2026-01-02\n\nnothing to do today\n")
        self.assertEqual(self.today("2026-01-02", "--line").stdout, "")

    def test_no_registered_workspace_at_all(self):
        (self.home / "workspaces.json").unlink()
        r = self.today("2026-01-02")
        self.assertIn("nothing to do today", r.stdout)
        self.assertEqual(json.loads(self.today("2026-01-02", "--json").stdout)["workspaces"], [])

    def test_a_corrupt_registry_is_reported(self):
        (self.home / "workspaces.json").write_text("{nope")
        r = self.today("2026-01-02", ok=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("workspaces.json is not valid JSON", r.stderr)


class NotifyTests(DailyWorkspace):
    def setUp(self):
        super().setUp()
        self.add_to(self.ws, "a1")
        self.out = self.home / "notified.json"
        script = self.home / "fake-notify.py"
        script.write_text("import json, sys\nopen(%r, 'w').write(json.dumps(sys.argv[1:]))\n" % str(self.out))
        self.cmd = f"{sys.executable} {script} extra"

    def notify(self, day, *extra):
        return self.run_cli("notify", *extra, day=day, cwd=self.home, env={"LEARNLOOP_NOTIFY_CMD": self.cmd})

    def test_runs_the_command_with_the_line_as_the_last_argument(self):
        self.notify("2026-01-02")
        self.assertEqual(json.loads(self.out.read_text()), ["extra", "1 review due (~2 min): Alpha 1"])

    def test_does_nothing_when_the_line_is_empty(self):
        r = self.notify("2026-01-01")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.assertFalse(self.out.exists())

    def test_dry_run_prints_the_command_and_sends_nothing(self):
        r = self.notify("2026-01-02", "--dry-run")
        self.assertIn("would run: ", r.stdout)
        self.assertIn("extra '1 review due (~2 min): Alpha 1'", r.stdout)
        self.assertFalse(self.out.exists())

    def test_dry_run_with_nothing_due_prints_nothing(self):
        self.assertEqual(self.notify("2026-01-01", "--dry-run").stdout, "")

    def test_default_delivery_matches_the_platform(self):
        r = self.run_cli("notify", "--dry-run", day="2026-01-02", cwd=self.home)
        if sys.platform == "darwin":
            self.assertIn("would run: osascript -e", r.stdout)
            self.assertIn("display notification", r.stdout)
        elif shutil.which("notify-send"):
            self.assertIn("would run: notify-send learnloop", r.stdout)
        else:
            self.assertIn("would print: 1 review due (~2 min): Alpha 1", r.stdout)

    def test_a_failing_command_prints_the_line_and_exits_1(self):
        r = self.run_cli("notify", day="2026-01-02", cwd=self.home, ok=False,
                         env={"LEARNLOOP_NOTIFY_CMD": "definitely-not-a-command-xyz"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("1 review due", r.stdout)
        self.assertIn("could not send", r.stderr)

    def test_notify_command_builds_a_safe_argv(self):
        spec = importlib.util.spec_from_file_location("learnloop_cli", base.CLI)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        line = 'say "hi" \\ done'
        with mock.patch.dict(os.environ, {"LEARNLOOP_NOTIFY_CMD": ""}):
            mac = mod.notify_command(line, platform="darwin")
            self.assertEqual(mac, ["osascript", "-e",
                                   'display notification "say \\"hi\\" \\\\ done" with title "learnloop"'])
            self.assertEqual(mod.notify_command(line, platform="linux", which=lambda n: "/usr/bin/" + n),
                             ["notify-send", "learnloop", line])
            self.assertIsNone(mod.notify_command(line, platform="linux", which=lambda n: None))
        with mock.patch.dict(os.environ, {"LEARNLOOP_NOTIFY_CMD": "my-cmd --flag 'a b'"}):
            self.assertEqual(mod.notify_command(line, platform="darwin"), ["my-cmd", "--flag", "a b", line])


class ChangeWorkspace(DailyWorkspace):
    def plan(self, item, because=None, ok=True):
        """Unlike the shared helper, no reason unless one is given."""
        args = ["plan", item, "--title", item.title()] + (["--because", because] if because else [])
        return self.run_cli(*args, ok=ok)

    def teach(self, item="closures", day="2026-01-01"):
        self.add(item, day=day)


class ReasonTests(ChangeWorkspace):
    def test_before_the_first_lesson_a_reason_is_optional(self):
        self.plan("a")
        self.plan("b")
        self.run_cli("requires", "a", "--add", "b")
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a")
        self.run_cli("target", "link", "t", "--add", "b")

    def test_after_the_first_lesson_plan_requires_and_target_link_need_a_reason(self):
        self.plan("a")
        self.plan("b")
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a")
        self.teach()
        for args in (("plan", "c", "--title", "C"), ("requires", "b", "--add", "a"),
                     ("target", "link", "t", "--add", "b"), ("target", "link", "t", "--level", "mastered"),
                     ("target", "link", "t", "--capstone", "b"), ("target", "link", "t", "--deadline", "2026-02-01")):
            r = self.run_cli(*args, ok=False)
            self.assertEqual(r.returncode, 1, args)
            self.assertIn('teaching has started', r.stderr)
            self.assertIn('--because "<why the path changes>"', r.stderr)
        r = self.run_cli("plan", "c", "--title", "C", "--because", "   ", ok=False)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.run_cli("show", "c", ok=False).returncode, 1, "a refused plan changes nothing")

    def test_reads_and_other_commands_need_no_reason(self):
        self.plan("a")
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a")
        self.teach()
        self.assertIn("requires: nothing", self.run_cli("requires", "a").stdout)
        self.assertIn("links:", self.run_cli("target", "link", "t").stdout)
        self.run_cli("target", "add", "u", "--title", "U")
        self.run_cli("assume", "a", "--reason", "already knows it")
        self.run_cli("context", "add", "I use a Mac")

    def test_the_reason_is_stored_in_the_journal_text(self):
        self.teach()
        self.run_cli("plan", "a", "--title", "A", "--because", "the learner asked for it")
        self.run_cli("requires", "a", "--add", "closures", "--because", "a needs closures first")
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a")
        self.run_cli("target", "link", "t", "--add", "closures", "--because", "closures serve it")
        texts = {e["event"]: e["text"] for e in self.journal_events() if e["event"] in ("plan", "requires", "target")}
        self.assertIn("because: the learner asked for it", texts["plan"])
        self.assertIn("because: closures serve it", texts["target"])
        self.assertTrue(any("because: a needs closures first" in e["text"] for e in self.journal_events()))


class ChangesTests(ChangeWorkspace):
    def test_lists_path_changes_oldest_first_with_reasons(self):
        self.plan("a")
        self.run_cli("assume", "a", "--reason", "stated five years of it")
        self.run_cli("placement", "skip", "--reason", "the learner is a beginner")
        self.teach()
        self.run_cli("plan", "b", "--title", "B", "--because", "new goal", day="2026-01-02")
        self.run_cli("misconception", "add", "closures", BELIEF, day="2026-01-02")
        self.run_cli("misconception", "resolve", "closures", "1", "--note", "wrote the counter right", day="2026-01-03")
        out = self.run_cli("changes", "--since", "2026-01-01", day="2026-01-03").stdout.splitlines()
        self.assertEqual(out[0], "- 2026-01-01 planned a: A; no reason recorded")
        self.assertEqual(out[1], "- 2026-01-01 assumed a; because: stated five years of it")
        self.assertEqual(out[2], "- 2026-01-01 placement skipped; because: the learner is a beginner")
        self.assertEqual(out[3], "- 2026-01-01 taught closures: Closures; no reason recorded")
        self.assertEqual(out[4], "- 2026-01-02 planned b: B; because: new goal")
        self.assertTrue(out[5].startswith("- 2026-01-02 misconception recorded on closures #1:"), out[5])
        self.assertEqual(out[6], "- 2026-01-03 misconception 1 of closures resolved; because: wrote the counter right")
        self.assertEqual(len(out), 7)

    def test_default_is_today_and_empty_says_so(self):
        self.plan("a")
        self.assertEqual(self.run_cli("changes", day="2026-01-02").stdout, "no changes since 2026-01-02\n")
        self.assertIn("planned a", self.run_cli("changes", day="2026-01-01").stdout)

    def test_assume_clear_target_source_prepare_and_graduate_are_listed(self):
        self.plan("a")
        self.run_cli("assume", "a", "--reason", "known")
        self.run_cli("assume", "a", "--clear")
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a")
        self.run_cli("target", "remove", "t", "--because", "dropped")
        (self.ws / "sources" / "s.md").write_text("---\ntitle: s\n---\n\n[¶1] x\n")
        self.run_cli("source", "link", "s", "--items", "a")
        self.run_cli("source", "tier", "s", "unvetted")
        (self.ws / "lessons" / "l.html").write_text("<main data-mode=\"authored\"></main>")
        self.run_cli("prepare", "a", "--lesson", "lessons/l.html", "--q", "q?", "--a", "a.")
        self.run_cli("target", "add", "u", "--title", "U")
        self.run_cli("graduate", "u", "--force", "I decided")
        text = self.run_cli("changes", "--json").stdout
        rows = json.loads(text)
        whats = [r["what"] for r in rows]
        self.assertIn("assume cleared on a", whats)
        self.assertIn("target t: removed", whats)
        self.assertTrue(any(w.startswith("source s: link a") for w in whats), whats)
        self.assertFalse(any("tier" in w for w in whats), "a tier change does not change the path")
        self.assertTrue(any(w.startswith("prepared a lesson for a") for w in whats), whats)
        forced = next(r for r in rows if r["event"] == "graduate")
        self.assertEqual((forced["what"], forced["reason"]),
                         ("graduated target u by the learner's decision: U", "I decided"))
        self.assertEqual(next(r for r in rows if r["what"] == "target t: removed")["reason"], "dropped")
        self.assertEqual({"date", "time", "event", "item", "what", "reason"}, set(rows[0]))

    def test_a_bad_date_is_refused(self):
        r = self.run_cli("changes", "--since", "yesterday", ok=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("--since must be a date", r.stderr)


class ResumeChangesTests(ChangeWorkspace):
    def test_resume_shows_the_changes_of_the_most_recent_earlier_day_with_changes(self):
        self.plan("a")
        self.run_cli("plan", "b", "--title", "B", "--because", "needed for the mission", day="2026-01-03")
        earlier = self.run_cli("resume", day="2026-01-03").stdout
        self.assertIn("## Changed last session\n- 2026-01-01 planned a: A; no reason recorded", earlier)
        self.assertNotIn("planned b", earlier)
        out = self.run_cli("resume", day="2026-01-09").stdout
        self.assertIn("## Changed last session\n- 2026-01-03 planned b: B; because: needed for the mission", out)
        self.assertNotIn("2026-01-01 planned a", out)

    def test_resume_omits_the_heading_when_nothing_changed(self):
        self.assertNotIn("Changed last session", self.run_cli("resume", day="2026-01-09").stdout)
        self.plan("a")
        self.assertNotIn("Changed last session", self.run_cli("resume", day="2026-01-01").stdout)

    def test_at_most_eight_lines(self):
        for n in range(1, 11):
            self.plan(f"p{n}")
        out = self.run_cli("resume", day="2026-01-02").stdout
        block = out.split("## Changed last session\n")[1].split("\n\n")[0].splitlines()
        self.assertEqual(len(block), 8)
        self.assertEqual(block[-1], "+3 more: learnloop changes --since 2026-01-01")


class DeadlineTests(DailyWorkspace):
    def three(self):
        for i in ("a", "b", "c"):
            self.plan(i)

    def rows(self, day):
        return {r["id"]: r for r in json.loads(self.run_cli("target", "list", "--json", day=day).stdout)["targets"]}

    def test_dates_are_validated(self):
        for args in (("add", "t", "--title", "T", "--deadline", "soon"),
                     ("add", "t", "--title", "T", "--deadline", "2026-13-01")):
            r = self.run_cli("target", *args, ok=False)
            self.assertEqual(r.returncode, 1)
            self.assertIn("--deadline must be a date", r.stderr)
        self.run_cli("target", "add", "t", "--title", "T")
        r = self.run_cli("target", "link", "t", "--deadline", "31/01/2026", ok=False)
        self.assertIn("--deadline must be a date", r.stderr)
        r = self.run_cli("target", "link", "t", "--deadline", "2026-02-01", "--no-deadline", ok=False)
        self.assertIn("contradict", r.stderr)

    def test_pace_is_behind_when_more_items_are_left_than_days(self):
        self.three()
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a,b,c", "--deadline", "2026-01-03")
        t = self.rows("2026-01-01")["t"]
        self.assertEqual((t["deadline"], t["items_left"], t["days_left"], t["pace"]), ("2026-01-03", 3, 2, "behind"))
        self.pass_independent("a", day="2026-01-01")
        self.assertEqual(self.rows("2026-01-01")["t"]["pace"], "on-track")
        self.assertEqual(self.rows("2026-01-03")["t"]["pace"], "behind")
        t = self.rows("2026-01-03")["t"]
        self.assertEqual((t["items_left"], t["days_left"]), (2, 0))
        self.assertEqual(self.rows("2026-01-04")["t"]["pace"], "overdue")
        self.assertEqual(self.rows("2026-01-04")["t"]["days_left"], -1)

    def test_a_target_without_a_deadline_has_no_pace(self):
        self.three()
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a")
        t = self.rows("2026-01-01")["t"]
        self.assertEqual((t["deadline"], t["items_left"], t["days_left"], t["pace"]), (None, None, None, None))

    def test_capstone_counts_as_an_item_left(self):
        self.three()
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a", "--capstone", "b", "--deadline", "2026-01-02")
        self.assertEqual(self.rows("2026-01-01")["t"]["items_left"], 2)

    def test_list_and_show_print_the_pace(self):
        self.three()
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a,b,c", "--deadline", "2026-01-03")
        self.assertIn("deadline 2026-01-03: 3 item(s) left, 2 day(s) left (behind)",
                      self.run_cli("target", "list").stdout)
        self.assertIn("deadline 2026-01-03: 3 item(s) left, 2 day(s) left (behind)",
                      self.run_cli("target", "show", "t").stdout)
        self.assertIn("the deadline passed 1 day(s) ago (overdue)", self.run_cli("target", "show", "t", day="2026-01-04").stdout)

    def test_link_sets_and_removes_the_deadline(self):
        self.three()
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a")
        self.assertIn("deadline 2026-02-01", self.run_cli("target", "link", "t", "--deadline", "2026-02-01").stdout)
        self.assertEqual(self.rows("2026-01-01")["t"]["deadline"], "2026-02-01")
        self.assertNotIn("deadline", self.run_cli("target", "link", "t", "--no-deadline").stdout)
        self.assertIsNone(self.rows("2026-01-01")["t"]["deadline"])
        self.assertTrue(any("deadline 2026-02-01" in e["text"] for e in self.journal_events() if e["event"] == "target"))

    def test_stage_and_next_print_a_line_for_each_target_that_is_behind(self):
        self.three()
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a,b,c", "--deadline", "2026-01-03")
        self.run_cli("target", "add", "fine", "--title", "F", "--items", "a", "--deadline", "2026-03-01")
        line = "Deadline: target t is behind: 3 item(s) left, 2 day(s) left (deadline 2026-01-03)"
        out = self.run_cli("stage").stdout
        self.assertIn("Stage: cold-start", out)
        self.assertIn(line, out)
        self.assertNotIn("target fine", out)
        self.assertTrue(self.run_cli("next").stdout.rstrip().endswith(line))
        self.assertEqual(json.loads(self.run_cli("stage", "--json").stdout)["deadlines"], [line])
        self.assertEqual(json.loads(self.run_cli("next", "--json").stdout)["deadlines"], [line])
        self.assertIn("is overdue: 3 item(s) left, the deadline passed 1 day(s) ago",
                      self.run_cli("stage", day="2026-01-04").stdout)

    def test_stage_prints_deadline_lines_in_every_stage(self):
        self.add("a")
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a", "--deadline", "2026-01-01")
        out = self.run_cli("stage", day="2026-01-01").stdout
        self.assertIn("Stage: continue", out)
        self.assertIn("Deadline: target t is behind: 1 item(s) left, 0 day(s) left (deadline 2026-01-01)", out)
        out = self.run_cli("stage", day="2026-01-02").stdout
        self.assertIn("Stage: review", out)
        self.assertIn("Deadline: target t is overdue: 1 item(s) left, the deadline passed 1 day(s) ago", out)

    def test_graduation_report_states_whether_the_deadline_was_met(self):
        self.plan("a")
        self.pass_independent("a", day="2026-01-01")
        self.run_cli("target", "add", "early", "--title", "E", "--items", "a", "--deadline", "2026-01-05")
        self.run_cli("target", "add", "late", "--title", "L", "--items", "a", "--deadline", "2026-01-05")
        self.run_cli("target", "add", "none", "--title", "N", "--items", "a")
        out = self.run_cli("graduate", "early", day="2026-01-05").stdout
        self.assertIn("deadline 2026-01-05: met", out)
        self.assertIn("- Deadline: 2026-01-05, met", (self.ws / "graduations" / "early.md").read_text())
        out = self.run_cli("graduate", "late", day="2026-01-08").stdout
        self.assertIn("deadline 2026-01-05: missed by 3 day(s)", out)
        self.assertIn("- Deadline: 2026-01-05, missed by 3 day(s)", (self.ws / "graduations" / "late.md").read_text())
        self.run_cli("graduate", "none")
        self.assertNotIn("Deadline", (self.ws / "graduations" / "none.md").read_text())
        graduated = self.rows("2026-01-09")["early"]
        self.assertEqual((graduated["deadline"], graduated["pace"]), ("2026-01-05", None))
        self.assertIn("deadline 2026-01-05: met", self.run_cli("target", "show", "early").stdout)

    def test_an_old_target_without_the_key_still_works(self):
        self.three()
        self.run_cli("target", "add", "t", "--title", "T", "--items", "a")
        data = json.loads((self.ws / "state" / "targets.json").read_text())
        self.assertNotIn("deadline", data["targets"]["t"])
        self.assertIn("t ", self.run_cli("target", "list").stdout)


class PreferenceTests(base.ModeLintWorkspace):
    def journal_events(self):
        return [json.loads(ln) for ln in (self.ws / "state" / "journal.jsonl").read_text().splitlines()]

    def test_kind_defaults_to_fact_and_is_listed(self):
        self.run_cli("context", "add", "I use a Mac")
        self.assertIn("context 2 recorded as a preference",
                      self.run_cli("context", "add", "--kind", "preference", "Short answers, no preamble").stdout)
        out = self.run_cli("context", "list").stdout
        self.assertIn("1. I use a Mac (fact, recorded 2026-01-01)", out)
        self.assertIn("2. Short answers, no preamble (preference, recorded 2026-01-01)", out)
        self.assertEqual([f["kind"] for f in json.loads(self.run_cli("context", "list", "--json").stdout)],
                         ["fact", "preference"])
        texts = [e["text"] for e in self.journal_events() if e["event"] == "context"]
        self.assertEqual(texts, ["#1: I use a Mac", "#2 (preference): Short answers, no preamble"])

    def test_a_bad_kind_is_refused(self):
        r = self.run_cli("context", "add", "--kind", "rumour", "x", ok=False)
        self.assertEqual(r.returncode, 2)

    def test_old_entries_without_a_kind_are_facts(self):
        (self.ws / "state" / "context.json").write_text(json.dumps(
            {"next": 2, "facts": [{"n": 1, "fact": "I use a Mac", "date": "2025-12-01"}]}))
        self.assertEqual(json.loads(self.run_cli("context", "list", "--json").stdout)[0]["kind"], "fact")
        self.assertIn("Learner context: 1 fact(s) recorded", self.run_cli("resume").stdout)

    def test_resume_prints_preferences_in_full_and_counts_only_facts(self):
        self.run_cli("context", "add", "I use a Mac")
        self.run_cli("context", "add", "--kind", "preference", "Give one example before the rule")
        self.run_cli("context", "add", "--kind", "preference", "Quiz me in Mandarin")
        out = self.run_cli("resume").stdout
        self.assertIn("Learner context: 1 fact(s) recorded", out)
        self.assertIn("## Teaching preferences\n", out)
        self.assertIn("- Give one example before the rule\n- Quiz me in Mandarin", out)
        self.assertNotIn("- I use a Mac", out)

    def test_resume_omits_preferences_when_there_are_none(self):
        self.run_cli("context", "add", "I use a Mac")
        self.assertNotIn("Teaching preferences", self.run_cli("resume").stdout)

    def test_a_learner_example_may_cite_facts_only(self):
        self.run_cli("context", "add", "I run a 12 person team")
        self.run_cli("context", "add", "--kind", "preference", "Short answers")
        ex = lambda ids: ('<section class="example" data-scenario="learner" data-context="%s">'  # noqa: E731
                          "<p>Your team of 12.</p></section>" % ids)
        self.guide(ex=ex("1"))
        self.assertEqual(self.checks(), [])
        self.guide(ex=ex("1,2"))
        errors = self.messages("example-context")
        self.assertEqual(len(errors), 1)
        self.assertIn("context 2, a preference", errors[0])
        self.assertEqual(self.severity("example-context"), ["error"])


class MisconceptionVariantTests(base.ReviewWorkspace):
    def setUp(self):
        super().setUp()
        self.add3()
        self.run_cli("misconception", "add", "closures", BELIEF)

    def test_due_asks_for_a_variant_built_around_the_belief(self):
        out = self.due("2026-01-02")
        self.assertIn("ask prompt 1 of 3 as a variant", out)
        self.assertIn("base Q: Q one?", out)
        self.assertIn(f'ask a variant built so that this belief gives a wrong answer: "{BELIEF}" (misconception 1). '
                      "Open it with: learnloop start closures --kind retrieval --variant-of 1 --misconception 1 "
                      '--task "<your variant>"', out)
        self.assertNotIn("ask a variant: same skill", out)

    def test_it_takes_priority_over_the_ordinary_variant_rule(self):
        self.review("closures", "good", "2026-01-02")
        self.review("closures", "easy", "2026-01-05")
        out = self.due("2026-01-20")
        self.assertIn("misconception 1", out)
        self.assertNotIn("ask a variant: same skill", out)
        self.run_cli("misconception", "resolve", "closures", "1", "--note", "fixed", day="2026-01-20")
        self.assertIn("ask a variant: same skill", self.due("2026-01-20"))

    def test_the_oldest_open_misconception_is_used(self):
        self.run_cli("misconception", "add", "closures", "second belief", day="2026-01-02")
        self.assertIn(f'"{BELIEF}" (misconception 1)', self.due("2026-01-03"))
        self.run_cli("misconception", "resolve", "closures", "1", "--note", "fixed", day="2026-01-03")
        self.assertIn('"second belief" (misconception 2)', self.due("2026-01-03"))

    def test_an_item_without_an_open_misconception_is_asked_as_before(self):
        self.add3("other")
        out = self.due("2026-01-02")
        other = out.split("- other:")[1]
        self.assertNotIn("misconception", other)
        self.assertIn("ask prompt 1 of 3", other)
        self.assertNotIn("as a variant", other)

    def test_json_carries_the_misconception(self):
        self.add3("other")
        rows = {r["id"]: r for r in json.loads(self.due("2026-01-02", "--json"))}
        self.assertEqual(rows["closures"]["misconception"], {"n": 1, "belief": BELIEF})
        self.assertTrue(rows["closures"]["variant"])
        self.assertIsNone(rows["other"]["misconception"])

    def test_start_needs_variant_of_and_an_open_misconception(self):
        r = self.run_cli("start", "closures", "--kind", "retrieval", "--misconception", "1", "--task", "t", ok=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("--misconception needs --variant-of", r.stderr)
        r = self.run_cli("start", "closures", "--kind", "retrieval", "--variant-of", "1", "--misconception", "7",
                         "--task", "t", ok=False)
        self.assertIn("no open misconception 7", r.stderr)
        self.run_cli("misconception", "resolve", "closures", "1", "--note", "fixed")
        r = self.run_cli("start", "closures", "--kind", "retrieval", "--variant-of", "1", "--misconception", "1",
                         "--task", "t", ok=False)
        self.assertIn("no open misconception 1", r.stderr)

    def attempt(self, day="2026-01-02"):
        self.run_cli("start", "closures", "--kind", "retrieval", "--variant-of", "1", "--misconception", "1",
                     "--task", "Two counters are made; what does each capture?", day=day)
        self.submit("Each counter keeps its own n.")

    def test_the_attempt_and_the_evidence_carry_the_misconception(self):
        self.attempt()
        self.assertEqual(self.item()["attempt"]["misconception"], 1)
        self.assertTrue(any("targets misconception 1" in e["text"] for e in self.journal_events()))
        self.run_cli("record", "closures", "--grade", "good", day="2026-01-02")
        last = self.item()["evidence"][-1]
        self.assertEqual((last["misconception"], last["variant"], last["prompt_index"]), (1, True, 1))
        self.assertNotIn("attempt", self.item())

    def test_the_grading_reference_names_the_wrong_belief(self):
        self.attempt()
        packet = self.run_cli("grade", "closures", "--packet").stdout
        self.assertIn(f'The task was built to catch this wrong belief: "{BELIEF}". '
                      "An answer consistent with that belief is a fail.", packet)
        self.assertIn("Reference answer: A one", packet)

    def test_a_clean_pass_suggests_resolving_but_never_resolves(self):
        self.attempt()
        r = self.run_cli("record", "closures", "--grade", "good", day="2026-01-02")
        self.assertIn("this is observed evidence against misconception 1. If the learner was not prompted, "
                      'resolve it: learnloop misconception resolve closures 1 --note ".."', r.stdout)
        miscs = self.item()["misconceptions"]
        self.assertIsNone(miscs[0]["resolved"])

    def test_a_hint_or_a_fail_gives_no_suggestion(self):
        self.attempt()
        self.run_cli("hint", "closures", "--note", "think about scope")
        self.assertNotIn("observed evidence", self.run_cli("record", "closures", "--grade", "good").stdout)
        self.attempt(day="2026-01-03")
        self.assertNotIn("observed evidence",
                         self.run_cli("record", "closures", "--grade", "again", day="2026-01-03").stdout)

    def test_a_plain_retrieval_gives_no_suggestion(self):
        r = self.review("closures", "good", "2026-01-02")
        self.assertNotIn("observed evidence", r.stdout)
        self.assertNotIn("misconception", self.item()["evidence"][-1])


class TranscriptTests(DailyWorkspace):
    def graded(self, item, kind, day, ws=None):
        self.run_cli("start", item, "--kind", kind, "--task", "do it", "--rubric", "does it", day=day)
        self.run_cli("submit", item, "--answer", "done", day=day)
        self.run_cli("grade", item, day=day)
        self.run_cli("record", item, "--grade", "good", day=day)

    def setUp(self):
        super().setUp()
        self.grader("pass")
        for i in ("i1", "i2", "i3"):
            self.add(i)
        self.run_cli("target", "add", "t", "--title", "Ship it", "--items", "i1,i2")
        self.run_cli("target", "add", "u", "--title", "Next goal", "--items", "i3")
        self.graded("i1", "independent", "2026-01-02")
        self.graded("i1", "transfer", "2026-01-03")
        self.run_cli("record", "i1", "--kind", "retrieval", "--grade", "good", day="2026-01-10")
        self.run_cli("graduate", "t", "--force", "the learner decided", day="2026-01-11")

    def test_lists_graduated_targets_with_evidence_counts_and_progress(self):
        out = self.run_cli("transcript", day="2026-01-12", cwd=self.home).stdout
        self.assertIn("## Alpha", out)
        self.assertIn("- Ship it: graduated 2026-01-11, by own decision. Of 2 items: 1 independent pass(es) judged "
                      "by a grader, 1 transfer pass(es), 1 retained after a delayed retrieval, 1 currently slipped", out)
        self.assertIn("## In progress\n\n- Alpha: Next goal, 0/1 items", out)
        self.assertNotIn("Beta", out)

    def test_a_target_graduated_normally_is_not_marked_as_forced(self):
        self.run_cli("target", "add", "w", "--title", "Whole", "--items", "i1")
        self.run_cli("graduate", "w", day="2026-01-12")
        out = self.run_cli("transcript", day="2026-01-12").stdout
        self.assertIn("- Whole: graduated 2026-01-12. Of 1 item: 1 independent", out)

    def test_json(self):
        data = json.loads(self.run_cli("transcript", "--json", day="2026-01-12").stdout)
        t = data["workspaces"][0]["targets"][0]
        self.assertEqual((t["id"], t["by_own_decision"], t["items"], t["independent_graded"], t["transfer"],
                          t["retained"], t["slipped"]), ("t", True, 2, 1, 1, 1, 1))
        self.assertEqual(data["in_progress"][0]["id"], "u")

    def test_write_saves_into_the_home_directory(self):
        self.assertFalse((self.home / "TRANSCRIPT.md").exists())
        r = self.run_cli("transcript", "--write", day="2026-01-12")
        self.assertIn(f"wrote {self.home / 'TRANSCRIPT.md'}", r.stdout)
        self.assertIn("## Alpha", (self.home / "TRANSCRIPT.md").read_text())

    def test_read_only_unless_asked_to_write(self):
        before = (self.snapshot(self.ws), self.snapshot(self.home))
        self.run_cli("transcript", day="2026-01-12")
        self.run_cli("transcript", "--json", day="2026-01-12")
        self.assertEqual((self.snapshot(self.ws), self.snapshot(self.home)), before)

    def test_no_graduated_target_yet(self):
        out = self.run_cli("transcript", cwd=self.b).stdout
        self.assertIn("## Alpha", out)  # the registry is global, so Alpha's graduation shows from Beta too
        self.run_cli("workspaces", "remove", str(self.ws))
        self.assertIn("No target has graduated yet.", self.run_cli("transcript", cwd=self.b).stdout)


if __name__ == "__main__":
    unittest.main()
