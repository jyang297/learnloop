"""Tests for think-aloud and confidence on attempts, and for `learnloop probe`. Every case drives the
real CLI in a throwaway workspace (see Workspace.setUp in test_learnloop.py)."""
import json
import unittest

import test_learnloop as base

THINK = "I figured n stays alive because the inner function still points at it"


class ThinkingTests(base.ReviewWorkspace):
    def attempt(self, *extra, kind="retrieval", day="2026-01-02", answer="it copies n"):
        self.add3()
        rubric = ["--rubric", "Says the inner function keeps n alive."] if kind == "independent" else []
        self.run_cli("start", "closures", "--kind", kind, "--task", "Q two?", *rubric, day=day)
        return self.run_cli("submit", "closures", "--answer", answer, *extra, day=day)

    def test_thinking_and_confidence_are_stored_on_the_open_attempt(self):
        self.attempt("--thinking", THINK, "--confidence", "85")
        att = self.item()["attempt"]
        self.assertEqual(att["thinking"], THINK)
        self.assertEqual(att["confidence"], 85)

    def test_both_are_optional(self):
        self.attempt()
        att = self.item()["attempt"]
        self.assertNotIn("thinking", att)
        self.assertNotIn("confidence", att)

    def test_a_resubmit_replaces_them_and_omitting_clears_them(self):
        self.attempt("--thinking", THINK, "--confidence", "85")
        self.run_cli("submit", "closures", "--answer", "again", "--thinking", "second thought",
                     "--confidence", "20", day="2026-01-02")
        att = self.item()["attempt"]
        self.assertEqual((att["thinking"], att["confidence"]), ("second thought", 20))
        self.run_cli("submit", "closures", "--answer", "third", day="2026-01-02")
        att = self.item()["attempt"]
        self.assertNotIn("thinking", att)
        self.assertNotIn("confidence", att)

    def test_invalid_confidence_is_rejected_and_nothing_is_stored(self):
        self.add3()
        self.run_cli("start", "closures", "--kind", "retrieval", "--task", "Q two?", day="2026-01-02")
        for bad in ("101", "-1", "abc", "50.5", "", "1e2"):
            r = self.run_cli("submit", "closures", "--answer", "x", "--confidence", bad, ok=False, day="2026-01-02")
            self.assertEqual(r.returncode, 1, bad)
            self.assertIn("--confidence", r.stderr)
        self.assertNotIn("answer", self.item()["attempt"])
        for good in ("0", "100"):
            self.run_cli("submit", "closures", "--answer", "x", "--confidence", good, day="2026-01-02")

    def test_record_carries_them_into_the_evidence_only_when_present(self):
        self.attempt("--thinking", THINK, "--confidence", "90")
        self.review("closures", "again", "2026-01-02")
        e = self.evidence()[-1]
        self.assertEqual((e["answer"], e["thinking"], e["confidence"]), ("it copies n", THINK, 90))
        self.run_cli("start", "closures", "--kind", "retrieval", "--task", "Q one?", day="2026-01-03")
        self.run_cli("submit", "closures", "--answer", "plain", day="2026-01-03")
        self.review("closures", "good", "2026-01-03")
        e = self.evidence()[-1]
        self.assertNotIn("thinking", e)
        self.assertNotIn("confidence", e)

    def test_the_grader_packet_never_holds_them(self):
        self.attempt("--thinking", THINK, "--confidence", "87", kind="independent")
        out = self.run_cli("grade", "closures", "--packet", day="2026-01-02").stdout
        self.assertIn("it copies n", out)
        self.assertNotIn(THINK, out)
        self.assertNotIn("87", out)
        self.assertNotIn("confidence", out.lower().replace("do not reward effort, confidence", ""))

    def test_the_packet_is_identical_with_and_without_them(self):
        self.attempt(kind="independent")
        plain = self.run_cli("grade", "closures", "--packet", day="2026-01-02").stdout
        self.run_cli("submit", "closures", "--answer", "it copies n", "--thinking", THINK,
                     "--confidence", "87", day="2026-01-02")
        self.assertEqual(self.run_cli("grade", "closures", "--packet", day="2026-01-02").stdout, plain)

    def test_repair_shows_the_reasoning_and_confidence_after_the_answer(self):
        self.add3()
        self.run_cli("record", "closures", "--kind", "independent", "--grade", "good", day="2026-01-01")
        self.run_cli("start", "closures", "--kind", "retrieval", "--task", "Q two?", day="2026-01-09")
        self.run_cli("submit", "closures", "--answer", "it copies n", "--thinking", THINK,
                     "--confidence", "90", day="2026-01-09")
        self.run_cli("record", "closures", "--grade", "again", "--prompt", "2", day="2026-01-09")
        out = self.run_cli("repair", "closures", day="2026-01-09").stdout
        i = out.index("learner's answer, verbatim:")
        self.assertLess(i, out.index("learner's reasoning, verbatim:\n" + THINK))
        self.assertLess(out.index(THINK), out.index("stated confidence: 90%"))

    def test_repair_prints_neither_line_when_absent(self):
        self.add3()
        self.run_cli("record", "closures", "--kind", "independent", "--grade", "good", day="2026-01-01")
        self.review("closures", "again", "2026-01-09")
        out = self.run_cli("repair", "closures", day="2026-01-09").stdout
        self.assertNotIn("reasoning", out)
        self.assertNotIn("stated confidence", out)

    def test_show_carries_confidence_on_the_evidence(self):
        self.attempt("--thinking", THINK, "--confidence", "70")
        self.review("closures", "good", "2026-01-02")
        e = self.item()["evidence"][-1]
        self.assertEqual((e["confidence"], e["thinking"]), (70, THINK))

    def test_stats_calibration_is_hidden_without_confidence(self):
        self.add3()
        self.review("closures", "good", "2026-01-02")
        self.assertNotIn("Calibration", self.run_cli("stats", day="2026-01-03").stdout)

    def test_stats_calibration_lists_confident_and_wrong_and_counts_unsure_and_right(self):
        self.add3()
        self.add3("sure-wrong")
        self.add3("shaky-right")
        for item, grade, conf, day in (("closures", "again", "85", "2026-01-02"),
                                       ("sure-wrong", "good", "95", "2026-01-02"),
                                       ("shaky-right", "good", "30", "2026-01-03")):
            self.run_cli("start", item, "--kind", "retrieval", "--task", "Q", day=day)
            self.run_cli("submit", item, "--answer", "a", "--confidence", conf, day=day)
            self.review(item, grade, day)
        out = self.run_cli("stats", day="2026-01-04").stdout
        self.assertIn("## Calibration", out)
        self.assertIn("Answers with a stated confidence: 3", out)
        self.assertIn("Confident (80+) and wrong: closures (2026-01-02)", out)
        self.assertNotIn("sure-wrong (", out)
        self.assertIn("Unsure (40 or less) and right: 1", out)
        cal = json.loads(self.run_cli("stats", "--json", day="2026-01-04").stdout)["calibration"]
        self.assertEqual(cal["answers"], 3)
        self.assertEqual([w["item"] for w in cal["confident_and_wrong"]], ["closures"])
        self.assertEqual(cal["unsure_and_right"], 1)


class ProbeWorkspace(base.MapWorkspace):
    def chain(self, n=5):
        """c1 <- c2 <- ... <- cn: each item requires the one before it."""
        for k in range(1, n + 1):
            self.plan(f"c{k}", requires=f"c{k - 1}" if k > 1 else None)

    def probe(self, item, result, evidence="the learner said so", *extra, ok=True, day="2026-01-01"):
        return self.run_cli("probe", "record", item, "--result", result, "--evidence", evidence, *extra,
                            ok=ok, day=day)

    def board(self):
        return json.loads(self.run_cli("probe", "--json").stdout)

    def states(self):
        return {r["id"]: r["state"] for r in self.board()["items"]}

    def next_id(self):
        n = self.board()["next"]
        return n and n["id"]


class ProbeRecordTests(ProbeWorkspace):
    def test_only_a_planned_item_can_be_probed(self):
        self.add()
        r = self.probe("closures", "holds", ok=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("not planned", r.stderr)
        self.assertIn("unknown item", self.probe("ghost", "holds", ok=False).stderr)

    def test_evidence_is_required_and_non_empty(self):
        self.plan("a")
        r = self.run_cli("probe", "record", "a", "--result", "holds", ok=False)
        self.assertIn("--evidence is required", r.stderr)
        self.assertIn("--evidence is required", self.probe("a", "holds", "   ", ok=False).stderr)

    def test_result_must_be_one_of_the_three(self):
        self.plan("a")
        self.assertNotEqual(self.probe("a", "maybe", ok=False).returncode, 0)

    def test_gap_is_required_for_partial_and_rejected_for_holds(self):
        self.plan("a")
        self.assertIn("--gap is required", self.probe("a", "partial", ok=False).stderr)
        self.assertIn("--gap", self.probe("a", "holds", "x", "--gap", "y", ok=False).stderr)
        self.probe("a", "missing", "no idea", "--gap", "everything")
        self.assertEqual(self.item("a")["probe"]["gap"], "everything")

    def test_confidence_is_validated_and_stored(self):
        self.plan("a")
        self.assertIn("--confidence", self.probe("a", "holds", "x", "--confidence", "150", ok=False).stderr)
        self.probe("a", "holds", "x", "--confidence", "60")
        p = self.item("a")["probe"]
        self.assertEqual((p["result"], p["evidence"], p["confidence"], p["date"]),
                         ("holds", "x", 60, "2026-01-01"))

    def test_holds_assumes_the_item_and_infers_planned_prerequisites(self):
        self.chain(4)
        out = self.probe("c3", "holds", "it keeps the scope alive").stdout
        self.assertIn("inferred holds for its prerequisites: c1, c2", out)
        self.assertEqual(self.item("c3")["assumed"], "probe: it keeps the scope alive")
        for i in ("c1", "c2"):
            it = self.item(i)
            self.assertEqual(it["assumed"], "inferred from probe of c3")
            self.assertEqual(it["probe"]["result"], "inferred-holds")
            self.assertEqual(it["probe"]["from"], "c3")
        self.assertNotIn("assumed", self.item("c4"))
        self.assertNotIn("probe", self.item("c4"))

    def test_holds_keeps_a_manual_assumption_and_a_direct_probe_on_a_prerequisite(self):
        self.chain(3)
        self.run_cli("assume", "c3", "--reason", "used it for years")
        self.probe("c2", "partial", "half", "--gap", "capture")
        self.probe("c3", "holds", "x")
        self.assertEqual(self.item("c3")["assumed"], "used it for years")
        self.assertEqual(self.item("c2")["probe"]["result"], "partial")
        self.assertNotIn("assumed", self.item("c2"))
        self.assertEqual(self.item("c1")["probe"]["result"], "inferred-holds")

    def test_long_evidence_is_truncated_in_the_assumption_only(self):
        self.plan("a")
        long = "word " * 60
        self.probe("a", "holds", long)
        self.assertEqual(self.item("a")["probe"]["evidence"], long)
        self.assertEqual(len(self.item("a")["assumed"]), len("probe: ") + 120)

    def test_partial_and_missing_leave_the_item_planned_and_unassumed(self):
        self.chain(2)
        self.probe("c2", "holds", "x")
        self.probe("c2", "partial", "less sure now", "--gap", "the scope rule")
        it = self.item("c2")
        self.assertNotIn("assumed", it)
        self.assertTrue(it["planned"])
        self.assertEqual(self.level("c2"), "planned")

    def test_rerecording_overwrites_and_withdraws_stale_inference(self):
        self.chain(3)
        self.probe("c3", "holds", "x")
        self.assertEqual(self.states()["c1"], "inferred-holds")
        r = self.probe("c3", "missing", "forgot")
        self.assertIn("withdrew the inference on: c1, c2", r.stdout)
        self.assertEqual(self.item("c3")["probe"]["result"], "missing")
        self.assertEqual(self.states(), {"c1": "unprobed", "c2": "unprobed", "c3": "missing"})
        self.assertNotIn("assumed", self.item("c1"))

    def test_nothing_is_written_onto_dependents(self):
        self.chain(3)
        self.probe("c1", "missing", "nope")
        self.assertNotIn("probe", self.item("c2"))
        self.assertNotIn("probe", self.item("c3"))

    def test_probe_is_journaled(self):
        self.plan("a")
        self.probe("a", "holds", "e" * 200)
        ev = [e for e in self.journal_events() if e["event"] == "probe"][-1]
        self.assertEqual((ev["item"], ev["text"]), ("a", "holds: " + "e" * 80))


class ProbeStatusTests(ProbeWorkspace):
    def test_nothing_planned(self):
        self.assertIn("nothing is planned", self.run_cli("probe").stdout)
        self.assertEqual(self.board()["items"], [])

    def test_the_table_lists_planned_items_in_prerequisite_order_only(self):
        self.add()
        self.plan("z")
        self.plan("a", requires="z")
        out = self.run_cli("probe").stdout
        self.assertLess(out.index("- z: Z: unprobed"), out.index("- a: A: unprobed"))
        self.assertNotIn("closures", out)
        self.assertEqual(self.run_cli("probe", "status").stdout, out)
        self.assertEqual(json.loads(self.run_cli("probe", "status", "--json").stdout), self.board())

    def test_missing_makes_dependents_inferred_missing(self):
        self.chain(4)
        self.probe("c2", "missing", "no idea")
        self.assertEqual(self.states(), {"c1": "unprobed", "c2": "missing", "c3": "inferred-missing",
                                         "c4": "inferred-missing"})
        out = self.run_cli("probe").stdout
        self.assertIn("c3: C3: inferred-missing (needs c2)", out)

    def test_partial_shows_its_gap_and_makes_dependents_inferred_missing(self):
        self.chain(3)
        self.probe("c2", "partial", "half", "--gap", "the capture rule")
        self.assertEqual(self.states()["c3"], "inferred-missing")
        self.assertIn("c2: C2: partial (missing: the capture rule)", self.run_cli("probe").stdout)

    def test_a_direct_probe_beats_inference_and_a_manual_assumption_is_listed(self):
        self.chain(3)
        self.run_cli("assume", "c1", "--reason", "known")
        self.probe("c2", "missing", "no")
        self.probe("c3", "holds", "yes")
        self.assertEqual(self.states(), {"c1": "assumed", "c2": "missing", "c3": "holds"})

    def test_questions_asked_counts_direct_probes_only(self):
        self.chain(3)
        self.probe("c3", "holds", "x")
        out = self.run_cli("probe").stdout
        self.assertIn("questions asked: 1 (stop at about 5)", out)
        self.assertEqual(self.board()["asked"], 1)


class BisectionTests(ProbeWorkspace):
    def test_a_five_item_chain_is_asked_in_the_middle_first(self):
        self.chain(5)
        self.assertEqual(self.next_id(), "c3")
        self.assertIn("ask next: c3 (C3)", self.run_cli("probe").stdout)

    def test_holds_narrows_to_the_upper_half_until_complete(self):
        self.chain(5)
        self.probe("c3", "holds", "x")
        self.assertEqual(self.next_id(), "c4")
        self.probe("c4", "holds", "x")
        self.assertEqual(self.next_id(), "c5")
        self.probe("c5", "holds", "x")
        b = self.board()
        self.assertTrue(b["complete"])
        self.assertIsNone(b["next"])
        self.assertEqual(b["start_teaching_at"], [])
        out = self.run_cli("probe").stdout
        self.assertIn("probe complete", out)
        self.assertIn("nothing is ready", out)

    def test_missing_narrows_to_the_lower_half_and_names_the_frontier(self):
        self.chain(5)
        self.probe("c3", "missing", "x")
        self.assertEqual(self.next_id(), "c1")
        self.probe("c1", "holds", "x")
        self.assertEqual(self.next_id(), "c2")
        self.probe("c2", "partial", "mostly", "--gap", "the capture rule")
        b = self.board()
        self.assertTrue(b["complete"])
        self.assertEqual(self.states()["c4"], "inferred-missing")
        self.assertEqual(b["start_teaching_at"], [{"id": "c2", "title": "C2", "gap": "the capture rule"}])
        out = self.run_cli("probe").stdout
        self.assertIn("probe complete", out)
        self.assertIn("start teaching at:\n- c2: C2 (start from: the capture rule)", out)
        self.assertNotIn("ask next", out)

    def test_an_even_chain_asks_the_lower_middle(self):
        self.chain(4)
        self.assertEqual(self.next_id(), "c2")

    def test_the_longest_chain_wins_and_ties_break_by_id(self):
        # x <- y <- z is the longest chain; w is alone
        self.plan("x")
        self.plan("y", requires="x")
        self.plan("z", requires="y")
        self.plan("w")
        self.assertEqual(self.next_id(), "y")
        # two chains of equal length: the one that sorts first by id
        self.run_cli("probe", "clear", "y")
        self.plan("p")
        self.plan("q", requires="p")
        self.plan("r", requires="q")
        self.assertEqual(self.next_id(), "q")

    def test_a_chain_passes_through_a_settled_item(self):
        self.chain(5)
        self.run_cli("assume", "c3", "--reason", "known")
        # c3 is settled but still links the rest: c1 <- c2 <- c4 <- c5 is one chain of four, lower middle c2
        self.assertEqual(self.next_id(), "c2")
        self.plan("lone")
        self.assertEqual(self.next_id(), "c2")

    def test_a_branching_graph_always_terminates_with_a_frontier(self):
        self.plan("base")
        self.plan("left", requires="base")
        self.plan("right", requires="base")
        self.plan("top", requires="left,right")
        for _ in range(10):
            n = self.next_id()
            if not n:
                break
            self.probe(n, "holds", "x")
        self.assertTrue(self.board()["complete"])
        self.assertLessEqual(self.board()["asked"], 4)


class ProbeClearTests(ProbeWorkspace):
    def test_clear_undoes_the_probe_its_assumption_and_the_inference(self):
        self.chain(3)
        self.probe("c3", "holds", "x")
        out = self.run_cli("probe", "clear", "c3").stdout
        self.assertIn("inference withdrawn from c1, c2", out)
        self.assertEqual(self.states(), {"c1": "unprobed", "c2": "unprobed", "c3": "unprobed"})
        for i in ("c1", "c2", "c3"):
            self.assertNotIn("assumed", self.item(i))
            self.assertNotIn("probe", self.item(i))
        self.assertEqual(self.board()["asked"], 0)

    def test_clear_keeps_a_manual_assumption(self):
        self.plan("a")
        self.run_cli("assume", "a", "--reason", "used it for years")
        self.probe("a", "holds", "x")
        self.run_cli("probe", "clear", "a")
        self.assertEqual(self.item("a")["assumed"], "used it for years")

    def test_clear_of_an_unprobed_item_is_a_noop(self):
        self.plan("a")
        self.assertIn("has no probe", self.run_cli("probe", "clear", "a").stdout)
        self.assertIn("unknown item", self.run_cli("probe", "clear", "ghost", ok=False).stderr)

    def test_clear_is_journaled(self):
        self.plan("a")
        self.probe("a", "missing", "x")
        self.run_cli("probe", "clear", "a")
        ev = [e for e in self.journal_events() if e["event"] == "probe"][-1]
        self.assertEqual(ev["text"], "cleared")


class ProbeIntegrationTests(ProbeWorkspace):
    def mission(self):
        (self.ws / "MISSION.md").write_text("# Mission\n\n## Why\nTo ship.\n")

    def stage(self):
        return json.loads(self.run_cli("stage", "--json").stdout)

    def test_a_probe_settles_placement_and_leaves_cold_start(self):
        self.mission()
        self.plan("a")
        self.assertEqual(self.stage()["stage"], "cold-start")
        self.probe("a", "missing", "no idea")  # not even a holds: any direct probe settles it
        d = self.stage()
        self.assertNotEqual(d["stage"], "cold-start")
        self.assertTrue(all(c["done"] for c in d["checklist"]))

    def test_the_unsettled_action_leads_with_the_probe(self):
        self.mission()
        self.plan("a")
        out = self.run_cli("stage").stdout
        self.assertIn("[ ] placement is not settled: run `learnloop probe` and ask the item it names, "
                      "or give a cold task (`learnloop start`), or `learnloop placement skip --reason", out)

    def test_next_shows_the_gap_of_a_partial_ready_item(self):
        self.chain(2)
        self.probe("c1", "partial", "half", "--gap", "how capture works")
        out = self.run_cli("next").stdout
        self.assertIn("- c1: C1", out)
        self.assertIn("start from: how capture works", out)
        row = json.loads(self.run_cli("next", "--json").stdout)["ready"][0]
        self.assertEqual(row["gap"], "how capture works")

    def test_next_shows_no_gap_for_holds_or_missing(self):
        self.plan("a")
        self.plan("b")
        self.probe("a", "missing", "x")
        self.assertNotIn("start from", self.run_cli("next").stdout)

    def test_holds_makes_dependents_ready_in_next(self):
        self.chain(2)
        self.probe("c1", "holds", "x")
        ready = [r["id"] for r in json.loads(self.run_cli("next", "--json").stdout)["ready"]]
        self.assertEqual(ready, ["c2"])

    def test_resume_mentions_probe_during_cold_start_only(self):
        self.mission()
        self.plan("a")
        self.plan("b")
        self.assertIn("learnloop probe", self.run_cli("resume").stdout)
        self.probe("a", "holds", "x")
        self.assertNotIn("learnloop probe", self.run_cli("resume").stdout)

    def test_show_prints_the_probe(self):
        self.plan("a")
        self.probe("a", "partial", "it holds the value", "--gap", "the scope", "--confidence", "55")
        p = self.item("a")["probe"]
        self.assertEqual((p["result"], p["evidence"], p["gap"], p["confidence"], p["date"]),
                         ("partial", "it holds the value", "the scope", 55, "2026-01-01"))

    def test_retro_counts_probed_items_by_result_and_inferred_holds(self):
        self.chain(4)
        self.probe("c3", "holds", "x")
        self.probe("c4", "partial", "y", "--gap", "z")
        pl = json.loads(self.run_cli("retro", "--json").stdout)["placement"]
        self.assertEqual(pl["probed"], {"holds": 1, "partial": 1, "missing": 0})
        self.assertEqual(pl["inferred_holds"], 2)
        self.assertIn("placed_out_then_failed", pl)
        text = self.run_cli("retro").stdout
        self.assertIn("probed: 2 (1 holds, 1 partial, 0 missing); inferred holds: 2", text)

    def test_retro_placement_stays_none_without_probes(self):
        self.plan("a")
        self.assertIn("## Placement\nnone", self.run_cli("retro").stdout)

    def test_changes_shows_probe_events_without_needing_a_reason(self):
        self.plan("a")
        self.run_cli("add", "taught", "--title", "T", "--q", "Q?", "--a", "A")  # teaching has started
        self.probe("a", "holds", "it keeps the scope")
        self.run_cli("probe", "clear", "a")
        out = self.run_cli("changes").stdout
        self.assertIn("probed a: holds: it keeps the scope", out)
        self.assertIn("probe cleared on a", out)
        rows = json.loads(self.run_cli("changes", "--json").stdout)
        self.assertEqual([r["event"] for r in rows if r["event"] == "probe"], ["probe", "probe"])


if __name__ == "__main__":
    unittest.main()
