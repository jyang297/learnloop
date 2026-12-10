# learnloop

A learning pipeline that runs in any coding agent: pi, Codex CLI, opencode, Claude Code. It is Matt Pocock's [`teach`](https://github.com/mattpocock/skills) skill plus the following things `teach` leaves to the model's judgement or memory:

| Addition | What it does | Owned by |
|---|---|---|
| Spaced review | Says what is due today and reschedules after each review. Rotates prompts, asks for variants, caps the daily load and packs a repair for failed reviews | `learnloop due`, `record`, `repair`, `config review-cap` |
| Source ingestion | Turns a URL, PDF, HTML, text or subtitle file into citable numbered paragraphs | `learnloop ingest` |
| Assessment gates | Derives `taught` / `guided` / `independent` / `mastered` from recorded evidence | `learnloop record`, `status` |
| Export | Obsidian notes for proven items, Anki TSV for retrieval prompts | `learnloop export` |
| Session memory | Journals events as they happen and rebuilds a briefing from files, so compaction or a crashed session loses nothing | `learnloop resume`, `start`, `hint`, `log` |
| Independent grading | A fresh, isolated model process judges the learner's verbatim answer against a rubric fixed before they answered, so the teacher does not grade its own lesson | `learnloop submit`, `grade`, `config` |
| Competency map | Lays out what the mission requires and in what order, finds where the learner already is (placement), and says what is ready to teach | `learnloop plan`, `requires`, `assume`, `probe`, `next`, `map` |
| Targets and graduation | One target per thing the learner wants to be able to do, graduated one at a time against evidence, with an optional capstone task | `learnloop target`, `graduate` |
| Learner context | Facts the learner stated, so lessons assert nothing about the learner that is not recorded | `learnloop context`, `lint` |
| Prepared lessons | A lesson and its prompts written ahead and delivered later | `learnloop prepare`, `add` |
| Stage | The session stage derived from the workspace, so every runtime starts in the same place | `learnloop stage`, `resume` |
| Lesson linter | Checks each lesson for citations, source references that resolve, verbatim quotations, filler phrases, working links, equal-length quiz options and recognition-only prompts. `--verify` has the grader check that each claim the agent authored is supported by the paragraph it cites | `learnloop lint` |
| Source tiers and lesson modes | Labels each source `official`, `canonical`, `practitioner` or `unvetted`, and holds lessons to a mode: a guide to a qualifying source, or an authored lesson with a stated gap | `learnloop source`, `ingest`, `lint` |
| Changes with reasons | After the first lesson, every change to the map says why. `changes` lists them for the learner and `resume` repeats the last session's | `learnloop plan`, `requires`, `target link` (`--because`), `changes` |
| Deadlines | A target can carry a date and reports its pace: items left, days left, on-track, behind or overdue | `learnloop target --deadline`, `stage`, `next`, `today` |
| Teaching preferences | How the learner wants to be taught, kept apart from facts about them and printed in full at session start | `learnloop context add --kind preference`, `resume` |
| Misconception-targeted reviews | An item with an open misconception is reviewed with a variant built so that the belief gives a wrong answer | `learnloop due`, `start --misconception`, `record` |
| Daily summary and transcript | What is due, done, missed and behind across every workspace, a daily notification, and a record of what the learner can do | `learnloop today`, `notify`, `transcript`, `workspaces` |
| Outcome statistics | Delayed retention, transfer and first-attempt pass rates, hints, time to independence and items that need attention, all computed from recorded evidence | `learnloop stats` |

## Why it is portable

Nothing depends on a particular harness.

- **Instructions** are one [Agent Skills](https://agentskills.io/specification) folder, `skill/learnloop/`. pi, Codex CLI and opencode all load skills from `~/.agents/skills/`.
- **State** is plain files in the teaching workspace. Any agent, or you, can read them.
- **Anything that must be exact** is computed by `scripts/learnloop.py` (Python 3 standard library, no dependencies), so a small model and a large one get the same due list and the same mastery level.
- **Each workspace carries an `AGENTS.md`** that tells whichever agent opens it to load the skill and run `learnloop resume`.
- **No reliance on the harness's own memory or compaction.** The agent's context is treated as disposable. Hints are logged when given, not recalled at the end, and `learnloop resume` restores the session from the workspace alone.

## Install

```bash
./install.sh
```

Links the skill into `~/.agents/skills/learnloop` and the CLI into `~/.local/bin/learnloop`. Add `--claude` to also link into `~/.claude/skills`, and `--daily-reminder HH:MM` for the daily notification (see Daily summary and reminder). `--uninstall` removes the links and the reminder. Nothing is copied, so edits in this repo take effect immediately.

### If you do not know which agent you will use

learnloop needs two things from an agent: it can read files, and it can run shell commands. A chat window with no shell cannot run it.

1. Install `python3` (3.9 or later) and `git`. Clone this repo and run `./install.sh`. On Windows, run it inside WSL or Git Bash.
2. Make an empty directory, open your agent in it, and say what you want to learn and that it should use the learnloop skill.
3. If the agent says it has no such skill, tell it to read `skill/learnloop/SKILL.md` in the clone and follow it. From the second session on this is not needed: `learnloop init` writes an `AGENTS.md` into the directory that names that file, and most agents read `AGENTS.md` on their own.

| Agent | Finds the skill by itself |
|---|---|
| pi, Codex CLI, opencode | Yes, from `~/.agents/skills` |
| Claude Code | After `./install.sh --claude` |
| Anything else that can run commands | Through the workspace `AGENTS.md`, or by being told the path once |

Independent grading needs one more step, because the command differs per agent. See Configuring a grader. Without it everything works and the teaching agent grades alone.

## Use

```bash
mkdir ~/learning/rust && cd ~/learning/rust
pi            # or: codex, opencode, claude
```

Then ask to learn something and name the skill: `/skill:learnloop` in pi, `$learnloop` in Codex, `/learnloop` in Claude Code. In later sessions just open the agent in the same directory; `AGENTS.md` does the rest.

You can run the CLI yourself at any time:

```bash
learnloop resume     # where things stand, starting with the stage
learnloop stage      # cold-start, review, continue, graduate or maintain, and why
learnloop due        # what to review today: one prompt per item, capped per day (--all, --no-cap)
learnloop repair <id>   # after a failed review: the failed prompt, the cited source paragraphs, the repair steps
learnloop config review-cap 20  # most items `due` presents per day (0 means no cap)
learnloop config maintenance-interval 30  # least days between reviews of graduated items
learnloop status     # level and next review per item, plus a progress line
learnloop next       # what to teach next: repair, assess, ready, blocked
learnloop map        # the competency map in prerequisite order (--mermaid for a graph)
learnloop lint       # check lessons (--verify: does each cited paragraph support its claim?)
learnloop source list  # ingested sources with their tiers (source tier <slug> <tier> --reason "..")
learnloop source link <slug> --items a,b  # which items a source covers (also unlink; plan and add take --sources)
learnloop source coverage  # every item with its sources, then the items with no qualifying source
learnloop stats      # retention, transfer, hints, items needing attention
learnloop target list   # graduation targets with status and counts (target add, link, show, remove)
learnloop graduate      # report on every target; `graduate <id>` graduates a ready one
learnloop retro         # how the workspace went (--write saves RETRO.md)
learnloop context list  # facts the learner stated (context add "<fact>", context remove <n>)
learnloop placement skip --reason ".."  # record that placement is not being run
learnloop probe      # where the learner's understanding ends, and the next question to ask (probe record, probe clear)
learnloop changes    # what changed in the learner's path since a date, with the reasons (--since YYYY-MM-DD)
learnloop today      # across all workspaces: due, done, missed, behind (--line, --json)
learnloop notify     # send that summary as a notification (--dry-run)
learnloop workspaces list  # the registry `today` reads (add, remove, prune)
learnloop transcript # what the learner can do, across workspaces (--write saves TRANSCRIPT.md)
```

The agent proposes the map from the mission and registers it; the CLI stores it and works out what is ready:

```bash
learnloop plan basics --title "Syntax basics" --why "needed for everything"
learnloop plan closures --title "Closures" --requires basics
learnloop assume basics --reason "stated 5 years of JS"   # known without evidence
learnloop add closures --lesson lessons/0001-closures.html --q ".." --a ".."  # converts a planned item
learnloop requires closures --add scope --remove basics
learnloop prepare closures --lesson lessons/0001-closures.html --q ".." --a ".."  # lesson written ahead, still planned
learnloop target add ship-it --title "Ship the site" --items basics,closures --capstone deploy-it --deadline 2026-03-01
learnloop requires closures --add scope --because "the first lesson showed it is needed"   # after teaching starts, a map change needs a reason
learnloop graduate ship-it                                # when `learnloop graduate` says it is ready
```

## Daily summary and reminder

`learnloop today` reads every workspace in the registry and prints, for the current date, what to do (reviews due with a two minute estimate each, and the next item to learn), what was done today, what was missed and which targets are behind their deadline. It changes nothing and runs from any directory. `--line` prints one line for a notification and nothing when there is nothing to report. `--json` prints the same data.

`init` and `resume` add a workspace to the registry, `workspaces add <path>` adds one by hand, and `workspaces prune` drops paths that no longer exist. The registry, and the file `learnloop transcript --write` saves, live in `LEARNLOOP_HOME`, which defaults to `~/.learnloop`.

`learnloop notify` sends the `--line` summary. It runs `LEARNLOOP_NOTIFY_CMD` with the line as its last argument when that is set, otherwise `osascript` on macOS, otherwise `notify-send`, otherwise it prints the line. `--dry-run` shows what it would send.

```bash
./install.sh --daily-reminder 09:00   # macOS: a launchd agent that runs `learnloop notify` every day at 09:00
```

On other systems the same command prints the equivalent crontab line and changes nothing. `./install.sh --uninstall` removes the agent. `learnloop transcript` lists what the learner can do: each graduated target with its evidence counts (independent passes judged by a grader, transfer passes, items retained after a delayed retrieval, items slipped since), then what is in progress.

## Guide lessons and authored lessons

An AI agent that must back every claim with a citation will paraphrase its source sentence by sentence, because that is the cheapest way to pass the check. The learner then reads a restatement of a book that is free, illustrated, more complete and written by an expert. learnloop splits the work instead. When a qualifying source exists, the source explains and the learner reads it directly. The lesson does what a source cannot: it says what to read and what to look for, works one example in the learner's own situation, targets their open misconceptions, and gives practice with feedback.

Every lesson declares a mode on its root element. A **guide** (`data-mode="guide" data-source="<slug>"`) names a source whose tier is `official`, `canonical` or `practitioner`, and lint holds it to a short length and a small budget of its own prose. An **authored** lesson (`data-mode="authored" data-gap="<why>"`) is for the case where no qualifying source covers the skill, and its claims go through `--verify`. Whether a source is good enough is decided once, by its tier, set with `learnloop source tier` and agreed with the learner. No model call compares a lesson with its source. [LESSONS.md](skill/learnloop/LESSONS.md) has the markup and the density rules.

## Configuring a grader

The agent that teaches has watched the whole lesson and wants the learner to pass, so it grades leniently. `learnloop grade` hands the judgement to a separate process. It receives a prompt containing only the task, the rubric and the learner's answer. It runs with no shell, in an empty temporary directory, with a 300 second timeout (`LEARNLOOP_GRADER_TIMEOUT` sets it in seconds).

Configure the command once per workspace. The prompt goes to the command's stdin, unless an argument contains `{prompt}`, which is replaced by the prompt.

```bash
# pi (verified live, see below)
learnloop config grader -- pi --no-session --no-skills --no-context-files --no-tools -p {prompt}

# Codex CLI (not verified live; reads the prompt from stdin)
learnloop config grader -- codex exec --skip-git-repo-check --ephemeral -s read-only

# Claude Code (not verified live; reads the prompt from stdin)
learnloop config grader -- claude -p
```

Verification status: only the pi command was run against a real model. The Codex CLI and Claude Code commands were not run, so check their flags against your installed version before relying on them. `LEARNLOOP_GRADER` (a command line, split like a shell would) overrides the config file. `learnloop config show` prints the current setting and `learnloop config grader --clear` removes it.

It is better to point the grader at a different model than the one doing the teaching, so the two do not share the same blind spots.

With no headless command, use the manual modes: `learnloop grade <id> --packet` prints the prompt for you to give to a fresh examiner, and `learnloop grade <id> --verdict-json <path or -> --by "<who>"` stores its reply.

## Workspace layout

```
MISSION.md  RESOURCES.md  NOTES.md  GLOSSARY.md     from teach
lessons/  reference/  assets/  learning-records/    from teach
AGENTS.md            tells any agent how to start a session
state/items.json     items, prerequisites, retrieval prompts, evidence, schedule, open attempts (CLI-owned)
state/journal.jsonl  append-only log of what happened, read by `resume` (CLI-owned)
state/config.json    optional, holds the grader command (`learnloop config`) and a skipped placement
state/targets.json   optional, graduation targets and their links (`learnloop target`)
state/context.json   optional, facts the learner stated and how they want to be taught (`learnloop context`)
graduations/         one report per graduated target
sources/             ingested source text with numbered paragraphs, front matter holds the tier
export/              Obsidian notes and anki.tsv
```

Outside any workspace, `LEARNLOOP_HOME` (default `~/.learnloop`) holds `workspaces.json`, the registry of workspaces, and `TRANSCRIPT.md` once `learnloop transcript --write` has run.

## Repo layout

```
skill/learnloop/SKILL.md        entry point, read by the agent
skill/learnloop/GATES.md        evidence kinds, grades, levels
skill/learnloop/LESSONS.md      guide and authored lessons, quoting, density
skill/learnloop/SOURCES.md      ingesting, tiers and citing
skill/learnloop/teach/          vendored copy of teach (MIT), see UPSTREAM
skill/learnloop/scripts/        the CLI
tools/sync-teach.sh             re-vendor teach from upstream
tests/                          python3 -m unittest discover -s tests
adapters/tests/                 python3 -m unittest discover -s adapters/tests (resume hook, install.sh)
```

`teach/TEACH.md` is upstream's `SKILL.md`, renamed so harnesses that scan recursively do not register a second `teach` skill. To pick up upstream changes, update your installed copy and run `tools/sync-teach.sh`, then review the diff.

## Rules the CLI enforces

- A new item is first due the next day. Only `retrieval` evidence moves the schedule (SM-2 style: 3 days, then roughly ×2.5, back to 1 day on a miss).
- `independent` needs a passing independent attempt with at most 1 hint.
- `mastered` needs that, a passing transfer attempt, and a hint-free retrieval at least 7 days after the independent pass.
- A failed delayed retrieval withdraws retention until a later one passes.
- An item with an open misconception (`learnloop misconception add`) cannot be `mastered` until it is resolved with an observed-evidence note.
- Hints logged with `learnloop hint` cannot be under-reported: `record` uses the logged count if it is higher than `--hints`.
- An attempt can carry a rubric, fixed at `start`. `submit` stores the learner's verbatim answer and `grade` has an isolated grader judge it.
- `record` refuses a grade that contradicts the grader's verdict (`fail` needs `again`, `pass` forbids it) unless `--override "<reason>"` is given. An overridden attempt is teacher-graded.
- When a grader is configured, `independent` and `transfer` evidence counts only if it was not graded by the teacher. With none configured, levels are teacher-graded and `status` says so.
- A retry after a `fail` grading is logged as a hint, and `start --replace` records an abandoned `fail`-graded attempt as `again` evidence, so failed attempts cannot be erased.
- `due` asks one prompt per item (the least recently asked) and shows at most the daily review cap (default 20, `learnloop config review-cap <n>`) minus today's reviews, decayed items first. After two clean passes it asks the agent for a variant (`start --variant-of`). Variants and rotation change nothing about the schedule.
- `grade --verdict-json` is refused when a grader is configured. `grade --packet` is always allowed.
- Planned items are on the map but not taught. They have no schedule and are never due. A prerequisite is satisfied only when it is assumed, `independent` or `mastered`.
- `requires` and `plan` refuse unknown ids, self reference and cycles.
- A cold attempt on a planned item is placement. It leaves the map only when the result would be `independent` under the usual hint and grader rules; a failed attempt keeps its evidence and does not count against the item.
- `assume` is only for planned items. An assumed item is never reported as mastered.
- `probe` is an ungraded oral question on a planned item. `probe record` stores what the learner said; `holds` assumes the item and its planned prerequisites, `partial` and `missing` leave it planned and make its unprobed dependents `inferred-missing` in the display. `probe` names the next item to ask by bisection and says `probe complete` when nothing is undetermined. A probe never places an item out.
- `submit` takes `--thinking` and `--confidence` (0-100). They are stored with the attempt and the evidence and never reach the grader. `stats` prints a calibration section when any evidence has a confidence.
- A target links items, a required level (`independent` or `mastered`) and an optional capstone item. It is `open` until every linked item meets the level, none is `DECAYED` and the capstone is `independent` or `mastered`; then `ready`; `graduate <id>` makes it `graduated` and writes `graduations/<id>.md`. A graduated target never reverts: items that fall below the level are reported as slipped.
- Items in maintenance (linked to at least one target, every target graduated) wait at least `maintenance-interval` days (default 30) after a passing review. `graduate <id>` pushes the items that have passed a retrieval out to that interval at once, except decayed ones. `due` lists them after the other items and marks them `(maintenance)`.
- After the first lesson has been delivered, `plan`, `requires` and `target link` (when it changes items, level, capstone or deadline) need `--because "<reason>"`. The reason is stored in the journal, `changes` lists it, and `resume` repeats the last session's changes.
- A target's deadline gives it a pace of one item a day: `behind` when more items are left than days, `overdue` once the date has passed. `target list`, `target show`, `stage`, `next` and `today` report it, and the graduation report says whether the deadline was met.
- `context add --kind preference` records how the learner wants to be taught. `resume` prints preferences in full. A lesson example that says `data-scenario="learner"` may cite facts only.
- An item with an open misconception is reviewed with a variant built so that the belief gives a wrong answer (`start --variant-of <n> --misconception <k>`). The grader fails an answer consistent with the belief. A hint-free pass makes `record` suggest resolving the misconception, and it never resolves it itself.
- `retro` is a read-only report on the map, placement, sources, assessment, review and targets. `--write` saves it as `RETRO.md`.
- An item records the sources that cover it (`sources` on the item). `source coverage` lists the items with no linked source of a qualifying tier, and `next` shows each ready item's sources.
- `prepare` stores a lesson and prompts on a planned item without changing its level. `add` uses them when no `--lesson` or `--q` is given and then removes them.
- Every `section.example` in a lesson declares `data-scenario`. `learner` needs `data-context` ids that exist in `state/context.json`, `source` needs a `sources/<slug>.md ¶N` reference, and `hypothetical` must not say "your", "you're" or "you are" (lint checks 25 to 28).
- `learnloop stage` derives `cold-start` (no `MISSION.md`, no items, or placement not settled), then `review`, `continue`, `graduate` or `maintain`. Placement is settled by any evidence, an assumed or taught item, a probe, or `placement skip`.
- A source has a tier: `official`, `canonical`, `practitioner` or `unvetted` (the default at ingest). A qualifying tier needs a stated reason and sets `trust: reviewed`. Files with no tier count as `practitioner` if `trust: reviewed`, and as `unvetted` otherwise. `source tier` rewrites only the front matter.
- A lesson declares `data-mode`. A guide must name a qualifying source, send the learner to it (`section.read-first` with an external link, a `.time` and at least two `.look-for` questions), end in `section.practice`, and keep its own prose to 150 words and the whole lesson to 600. An authored lesson must state its gap, and three or more references to `official` or `canonical` sources make it an error.
- A `blockquote` with `cite="sources/<slug>.md ¶N"` must be verbatim from that paragraph. Quotations over 40 words, or more than three in a lesson, warn. A list of stock phrases (hedging about proof, throat clearing, a lesson narrating itself, empty emphasis) is an error in prose.
- `lint --verify` sends only claims the agent authored: in a guide, references inside the read-first block and quotations are skipped, and a lesson with nothing left makes no model call. An unsupported claim is fixed by deleting it or quoting the source.
- Obsidian export skips planned items and writes `MAP.md` with the Mermaid graph when a map exists. It skips items with no independent pass unless `--all`, which flags them. Its evidence table shows who graded each attempt.

## Measuring whether it works

`learnloop stats` (or `--json`) computes these from recorded evidence only. Planned items are left out. The first-attempt rate counts taught items only; items the learner placed out of are reported as a separate count. A rate prints its numerator and denominator, and `n/a` when the denominator is zero.

- **Delayed retention rate.** For each item with an independent pass, take its first `retrieval` attempt dated at least 7 days after that pass. The rate is the share of those attempts that passed with no hints. A later success does not repair an earlier miss. This is the number that matters most.
- **Transfer pass rate.** Each item's first `transfer` attempt. Share that passed with at most 1 hint.
- **Independent first-attempt pass rate.** Each item's first `independent` attempt, same rule. Placement attempts count, so an item the learner placed out of counts as a first-time pass.
- **Mean hints per assessed attempt.** Hints divided by attempts, over `independent` and `transfer` evidence.
- **Days from taught to independent.** The median, over items that have both, of the days from the item's `created` date to its first counted independent pass. Items that were placed out of (the CLI stores a `placed` date on them; data from before that field exists counts as not placed) are skipped, because they were never taught.
- **Grading.** The share of `independent` and `transfer` evidence graded by the independent grader rather than the teacher, and the number of overrides.
- **By lesson mode.** The independent first-attempt rate again, split by the mode recorded when the lesson was registered with `learnloop add --lesson` (`guide`, `authored`, or `unknown` for items with no recorded mode). Each prints its own numerator and denominator.
- **Counts per level.** The same progress line as `learnloop status`.
- **Needs attention**, one line per item and reason, each with a suggestion: a leech (3 or more lapses: split the item or reteach it), too easy (4 or more retrievals, all `easy`, no lapses: a harder prompt or a transfer task), a taught item with no retrieval prompts, an item with only one, a stalled item (taught 14 or more days ago, never attempted independently) and a decayed item. Leeches also appear under "Repair first" in `learnloop next`.

Where a grader is configured, a teacher-graded `independent` or `transfer` pass does not start the retention clock, as in `status`.

## Surviving compaction

When a harness compacts the conversation, most of them summarise away the skill instructions the agent loaded. `learnloop resume` restores the mission, the hard rules, any attempt in progress with its hints (an unanswered attempt from an earlier day is closed instead), what is due and what to teach next, from files alone. Each workspace's `AGENTS.md` tells the agent to run it. To make that automatic, [adapters/](adapters/README.md) has a hook for Claude Code, Codex CLI, pi and opencode that injects the briefing at session start and after every compaction. Only the pi adapter has been run live; the table in that README says exactly what is verified for each.

## Not built yet

- A headless script that calls a model API to pre-generate material (lesson drafts, candidate prompts from a source).
