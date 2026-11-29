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
| Intake | A mission with success criteria that can each pass or fail | partial | Questions asked before the mission exists; criteria that turned out untestable at Graduate | Cap the interview at three questions. Fill the rest with stated defaults the learner can strike. Each criterion becomes a target with an id (`learnloop target add`) |
| Learner context | A record of facts the learner stated, and nothing else | built | Sentences in lessons that assert a fact about the learner with no record behind it | `learnloop context add` writes `state/context.json` from the learner's words only. Lessons may use these facts, or an explicitly hypothetical scenario, or the source's own example, and lint enforces it |
| Source acquisition | The best existing material is in the workspace before anything is written | partial | Share of map items covered by a qualifying source | Search for the subject's own documentation first. Record why each source was chosen. `ingest` is built; discovery is left to the agent |
| Source tiering | One decision per source on whether lessons may lean on it | built | Tier changes after the first lesson; lessons rewritten because a tier was wrong | Propose tiers in one batch, with one sentence each |
| Decomposition | A map of 8 to 20 items, each one short lesson, with prerequisites | partial | Map edits after teaching starts; items never taught; items with no source; items that serve no target | Items link to the target they serve (`learnloop target link`). The link to source paragraphs is missing |
| Placement | The real starting point, in three to five cold tasks | built | Placed-out items that later fail a retrieval; lessons passed first time with no hints | Start from the most advanced claimed item and move down on failure |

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
| Assessment | Evidence that the teacher did not grade alone | built | Grader overrides; attempts recorded without `start` | Rubric fixed before the answer. Resubmission after a fail counts as a hint |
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
| Prompt variation | A review tests the skill, not the memory of one question | built | Pass on a familiar prompt followed by a fail on a new one (`stats` lists these items) | `due` rotates the stored prompts and asks for an agent-written variant after two clean passes. `start --variant-of` has the grader judge it against the base prompt. The variant is only as good as the agent's writing |
| Decay repair | A failed review leads to a targeted fix, not a repeat of the lesson | built | Reviews needed to recover a decayed item | `DECAYED`, repair-first selection and `learnloop repair <id>` are built. The packet names the failed prompt and the cited source paragraphs. The agent still carries out the repair |
| Load control | A backlog does not end the habit | built | Days with more reviews due than the learner finishes | Daily cap (`config review-cap`, default 20), decayed first, then most overdue. Deferred items stay due |
| Reminders | The learner knows a review is due | missing, low priority | | |

**Coupling inside the stage.** All five modules read and write the same schedule and evidence records. Prompt variation reuses the grader from Assessment through the workspace's grader configuration, not through shared code paths in a session.

## 4. Graduate

**Goal.** Establish that each target was met, with evidence, and leave the learner with something that lasts after the workspace is closed. Graduation is per target, not once for the workspace. A target is a section of a topic or the whole topic, depending on what the learner wants to be able to do.

**Entry.** At least one target with its items at the required level.
**Exit.** A graduation report for each graduated target, exported notes, and a maintenance schedule or an archived workspace.

| Module | Goal | Status | How to measure | How to improve |
|---|---|---|---|---|
| Gates | `mastered` means independent, transferred and retained | built | Mastered items that later decay | Derived from evidence on every call |
| Target graduation | Each target is shown met, or shown not met | built | Targets with no linked item; targets met on paper that the learner cannot do; items that slipped after graduation | `learnloop target` and `graduate`. One optional capstone task per target, graded independently. `graduations/<id>.md` holds the evidence |
| Outcome report | Honest numbers on what happened | partial | | `stats` exists. Its first-attempt rate counts placed-out items, which inflates it |
| Export | Notes and cards outside the workspace | built | Exports the learner opens again | Obsidian and Anki |
| Maintenance | Retention after graduation at a much lower cost | missing | Retention at 90 days | Longer intervals, mission-critical items only |
| Retrospective | The next workspace starts better | missing | | Which items were never needed, which sources carried the most lessons, where placement was wrong |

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

Done: targets with item links and capstones, `graduate`, learner context with the example rule, `prepare`, `learnloop stage`, and the Review stage (prompt rotation, variants, the daily cap and `learnloop repair`).

1. **Maintenance and retrospective** (Graduate). Long intervals for graduated targets, and what the next workspace should do differently.
2. **Source links on items** (Decomposition). Link each item to the source paragraphs that cover it.
3. **Discovery of sources** (Source acquisition). Today it is left to the agent.
4. **Reminders** (Review, low priority).
