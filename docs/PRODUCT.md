# Product modules

learnloop takes a learner from a one-line request to a demonstrated outcome. The work falls into four stages. Each stage has one goal, a small set of modules, and a contract: the files it needs on entry and the files it leaves on exit.

Modules inside a stage may share code and assumptions freely. Stages talk to each other only through workspace files, so a stage can be rebuilt, or run by a different agent or runtime, without touching the others.

Status marks what exists today: **built**, **partial** (works, with a known hole) or **missing**.

## Stage flow

```
cold start ──► continue ◄──► review ──► graduate
                  ▲                        │
                  └──── mission revised ───┘
```

A session never picks its stage. The stage is derived from the workspace:

| Stage | The workspace is in this stage when |
|---|---|
| Cold start | No mission, or no map, or placement has not been run or skipped (`learnloop placement skip`) |
| Review | Any item is due or `DECAYED` |
| Continue | Nothing is due and at least one item is ready or in repair |
| Graduate | At least one target is ready: every linked item meets the target's level and its capstone, if any, is met |
| Maintain | Every target is graduated |

`learnloop stage` derives this, and `resume` prints it as its first line. Review takes priority over Continue inside a session. Graduate is checked at session close with `learnloop graduate`. A ready target is reported whatever the stage.

## 1. Cold start

**Goal.** Reach the first useful lesson in one session from very little input. The learner may give one sentence and no detail about their environment. Nothing in this stage may depend on details they did not give.

**Entry.** An empty directory and a request.
**Exit.** `MISSION.md`, `sources/` with tiers, a registered map, placement results, a grader configuration or a recorded decision to go without.

| Module | Goal | Status | How to measure | How to improve |
|---|---|---|---|---|
| Intake | A mission with success criteria that can each pass or fail | built | Questions asked before the mission exists; criteria that turned out untestable at Graduate | The skill caps the interview at three questions and fills the rest with stated defaults the learner can strike. Each criterion becomes a target with an id (`learnloop target add`). A date the learner names becomes the target's `--deadline`. Following the cap is up to the agent |
| Learner context | A record of facts the learner stated, and nothing else, plus how they want to be taught | built | Sentences in lessons that assert a fact about the learner with no record behind it; sessions that ignore a recorded preference | `learnloop context add` writes `state/context.json` from the learner's words only. A `fact` may appear in lessons, with an explicitly hypothetical scenario or the source's own example, and lint enforces it. A `preference` (`--kind preference`) is an instruction for how to teach: `resume` prints it in full and lint refuses it as a fact in an example |
| Source acquisition | The best existing material is in the workspace before anything is written | built | Share of map items covered by a qualifying source (`learnloop source coverage`) | The skill says where to look first: the subject's own documentation, then a standard reference, then a practitioner write-up. It records why each source was chosen. `ingest` is built; the search itself is left to the agent |
| Source tiering | One decision per source on whether lessons may lean on it | built | Tier changes after the first lesson; lessons rewritten because a tier was wrong | Propose tiers in one batch, with one sentence each |
| Decomposition | A map of 8 to 20 items, each one short lesson, with prerequisites | built | Map edits after teaching starts; items never taught; items with no source; items that serve no target (`learnloop retro` and `source coverage` report these) | Items link to the target they serve (`learnloop target link`) and to the sources that cover them (`--sources`, `learnloop source link`). The link stops at the source, not at its paragraphs. After the first lesson, `plan`, `requires` and `target link` need `--because`; `learnloop changes` lists each change with its reason and `resume` repeats the last session's, so the learner is told what changed in their path and why |
| Placement | The real starting point, in three to five cold tasks | built | Placed-out items that later fail a retrieval; lessons passed first time with no hints | Start from the most advanced claimed item and move down on failure |
| Probe | Where the learner's understanding ends, found with about five oral questions before any teaching | built | Probe questions asked per workspace; items probed as holds that are later found weak | Bisection order: `learnloop probe` asks the middle of the longest chain of undetermined items, so a `holds` settles what is below and a `partial` or `missing` settles what is above |

**Coupling inside the stage.** Decomposition reads the mission's criteria and the ingested sources. Placement reads the map. Intake, Learner context and Decomposition can run as one conversation.

## 2. Continue

**Goal.** Teach one new item per session so that the learner can produce the result alone, at the lowest cost in the learner's time and in tokens.

**Entry.** Cold start's exit files, and nothing due.
**Exit.** One more item with a lesson, retrieval prompts, evidence, and any misconceptions recorded.

| Module | Goal | Status | How to measure | How to improve |
|---|---|---|---|---|
| Orientation | A fresh or compacted agent knows where the session stands | built | Attempts restarted or questions re-asked after a resume | `resume` (with its stage line) plus runtime hooks. Hooks are untested live on three of four runtimes |
| Selection | The next item is the one that unblocks the most | built | Sessions where the agent taught something `next` did not offer | Repair first, then ready items by unlock count |
| Lesson production | The source teaches; the lesson guides | built | Authored words per lesson; share of guide lessons; unsupported claims at first verify; invented learner facts | Guide mode, lint and verify are built. The example rule is built into lint: an example uses recorded learner facts, a stated hypothetical, or the source's example |
| Lesson stock | Lessons can be prepared ahead and delivered later | built | Time from session start to the lesson | `learnloop prepare` stores the lesson path and prompts on a planned item. `add` uses them |
| Assessment | Evidence that the teacher did not grade alone | built | Grader overrides; attempts recorded without `start` | Rubric fixed before the answer. Resubmission after a fail counts as a hint. The learner's own reasoning and stated confidence ride with the evidence but never reach the grader |
| Misconception tracking | A wrong belief blocks mastery until behaviour shows it is gone | built | Misconceptions resolved without observed evidence | Practice tasks built so that the belief gives a wrong answer |
| Registration | The item, its lesson and two to four production prompts are stored | built | Prompts answerable by recognition | Lint the prompts, not only the lesson |

**Coupling inside the stage.** Lesson production, Lesson stock and Registration share one lesson format and one linter. Assessment and Misconception tracking share the attempt record.

## 3. Review

**Goal.** Keep what was learned, with as few minutes per day as retention allows.

**Entry.** At least one registered item with a schedule.
**Exit.** Each due item has a retrieval result, and decayed items are queued for repair.

| Module | Goal | Status | How to measure | How to improve |
|---|---|---|---|---|
| Scheduler | Each item comes back just before it would be forgotten | built | Pass rate on reviews at 7 days and later; reviews per day | Intervals are fixed SM-2 steps. Fit them to the learner's own results once there is enough data |
| Retrieval session | The learner answers from memory before seeing anything | built | Reviews recorded with a hint; reviews where the answer was shown first | The agent asks, waits, then shows |
| Prompt variation | A review tests the skill, not the memory of one question | built | Pass on a familiar prompt followed by a fail on a new one (`stats` lists these items) | `due` rotates the stored prompts and asks for an agent-written variant after two clean passes. `start --variant-of` has the grader judge it against the base prompt. An item with an open misconception is asked for a variant built so that the belief gives a wrong answer (`--misconception`); the grader fails an answer consistent with it, and a hint-free pass makes `record` suggest resolving it. The variant is only as good as the agent's writing |
| Decay repair | A failed review leads to a targeted fix, not a repeat of the lesson | built | Reviews needed to recover a decayed item | `DECAYED`, repair-first selection and `learnloop repair <id>` are built. The packet names the failed prompt and the cited source paragraphs. The agent still carries out the repair |
| Load control | A backlog does not end the habit | built | Days with more reviews due than the learner finishes | Daily cap (`config review-cap`, default 20), decayed first, then most overdue. Deferred items stay due |
| Reminders | The learner knows a review is due | built | Days with reviews due and no review done; notifications sent and not acted on | `learnloop today` summarises every registered workspace (due, done, missed, behind a deadline), `learnloop notify` sends the one-line form, and `./install.sh --daily-reminder HH:MM` schedules it with launchd on macOS. Other systems get a crontab line to add by hand. Delivery is only as reliable as the operating system's notifications |

**Coupling inside the stage.** All five modules read and write the same schedule and evidence records. Prompt variation reuses the grader from Assessment through the workspace's grader configuration, not through shared code paths in a session.

## 4. Graduate

**Goal.** Establish that each target was met, with evidence, and leave the learner with something that lasts after the workspace is closed. Graduation is per target, not once for the workspace. A target is a section of a topic or the whole topic, depending on what the learner wants to be able to do.

**Entry.** At least one target with its items at the required level.
**Exit.** A graduation report for each graduated target, exported notes, and a maintenance schedule or an archived workspace.

| Module | Goal | Status | How to measure | How to improve |
|---|---|---|---|---|
| Gates | `mastered` means independent, transferred and retained | built | Mastered items that later decay | Derived from evidence on every call |
| Target graduation | Each target is shown met, or shown not met | built | Targets with no linked item; targets met on paper that the learner cannot do; items that slipped after graduation | `learnloop target` and `graduate`. One optional capstone task per target, graded independently. `graduations/<id>.md` holds the evidence and says whether the target's deadline was met. A target with a deadline reports its pace (one item a day assumed) as on-track, behind or overdue in `target list`, `stage`, `next` and `today` |
| Outcome report | Honest numbers on what happened | built | | `stats`. Its first-attempt rate counts taught items only; placed-out items are reported as a separate count. A calibration section lists answers the learner was sure of and got wrong |
| Export | Notes and cards outside the workspace | built | Exports the learner opens again | Obsidian and Anki. `learnloop transcript` lists what the learner can do across all registered workspaces: graduated targets with their evidence counts, then what is in progress. `--write` saves `TRANSCRIPT.md` |
| Maintenance | Retention after graduation at a much lower cost | built | Retention at 90 days | Items whose targets are all graduated wait at least `maintenance-interval` days (default 30) after a passing review. Graduating pushes them out at once. Mission-critical selection is not built |
| Retrospective | The next workspace starts better | built | | `learnloop retro [--write]` reports unused items, source use, placement errors, assessment, review and graduation times |

## Shared kernel

Used by every stage and owned by none.

| Part | Role |
|---|---|
| Workspace files | The only memory. `state/items.json`, `state/journal.jsonl`, `sources/`, `lessons/` |
| `learnloop` CLI | Computes everything that must be exact: due dates, levels, hint counts |
| Grader | An isolated process that judges answers and citations |
| Linter | Checks lesson structure, quotations and filler |
| Runtime adapters | The skill, `AGENTS.md`, and the per-runtime resume hooks |

## What to build next, in order

Done: targets, `graduate`, learner context, `prepare`, `learnloop stage`, the Review stage, maintenance, `retro`, source links on items with `source coverage`, the corrected outcome report, the workspace registry with `today` and `notify`, changes with reasons, deadlines, teaching preferences, misconception-targeted reviews and `transcript`.

1. **Live verification of the resume hooks.** The Codex, Claude Code and opencode hooks are untested against the real runtimes.
2. **Live verification of the daily reminder.** `install.sh --daily-reminder` is tested only against throwaway directories with `launchctl` skipped, and notification delivery has not been run through launchd.
3. **Linux and Windows scheduling.** Only macOS is scheduled by `install.sh`; elsewhere the learner adds the crontab line by hand.

## Verified live, and not

A 15-turn run in pi, each turn a fresh session with a model-played learner, covered cold start from one sentence, a graded independent pass, prompt rotation across reviews, a failed review marking the item DECAYED, repair, recovery, a misconception recorded and resolved, graduation by the learner's decision, the retrospective and maintenance.

Covered only by the test suite: variant reviews (the simulated learner never passed two reviews in a row), graduation of a target that is `ready`, the daily cap, and placement.

Probe and think-aloud (reasoning and confidence on attempts) are covered only by the test suite.

Seen in that run and left as is: the grader fails a review answer that omits one point of the reference answer, so retention rates read low. The teacher can record `hard` with `--override` when the omission is a slip.
