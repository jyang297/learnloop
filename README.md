# learnloop

A learning pipeline that runs in any coding agent: pi, Codex CLI, opencode, Claude Code. It is Matt Pocock's [`teach`](https://github.com/mattpocock/skills) skill plus nine things `teach` leaves to the model's judgement or memory:

| Addition | What it does | Owned by |
|---|---|---|
| Spaced review | Says what is due today and reschedules after each review | `learnloop due`, `record` |
| Source ingestion | Turns a URL, PDF, HTML, text or subtitle file into citable numbered paragraphs | `learnloop ingest` |
| Assessment gates | Derives `taught` / `guided` / `independent` / `mastered` from recorded evidence | `learnloop record`, `status` |
| Export | Obsidian notes for proven items, Anki TSV for retrieval prompts | `learnloop export` |
| Session memory | Journals events as they happen and rebuilds a briefing from files, so compaction or a crashed session loses nothing | `learnloop resume`, `start`, `hint`, `log` |
| Independent grading | A fresh, isolated model process judges the learner's verbatim answer against a rubric fixed before they answered, so the teacher does not grade its own lesson | `learnloop submit`, `grade`, `config` |
| Competency map | Lays out what the mission requires and in what order, finds where the learner already is (placement), and says what is ready to teach | `learnloop plan`, `requires`, `assume`, `next`, `map` |
| Lesson linter | Checks each lesson for citations, source references that resolve, working links, equal-length quiz options and recognition-only prompts. `--verify` has the grader check that each cited paragraph supports its claim | `learnloop lint` |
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

Links the skill into `~/.agents/skills/learnloop` and the CLI into `~/.local/bin/learnloop`. Add `--claude` to also link into `~/.claude/skills`. `--uninstall` removes the links. Nothing is copied, so edits in this repo take effect immediately.

## Use

```bash
mkdir ~/learning/rust && cd ~/learning/rust
pi            # or: codex, opencode, claude
```

Then ask to learn something and name the skill: `/skill:learnloop` in pi, `$learnloop` in Codex, `/learnloop` in Claude Code. In later sessions just open the agent in the same directory; `AGENTS.md` does the rest.

You can run the CLI yourself at any time:

```bash
learnloop resume     # where things stand
learnloop due        # what to review today
learnloop status     # level and next review per item, plus a progress line
learnloop next       # what to teach next: repair, ready, blocked
learnloop map        # the competency map in prerequisite order (--mermaid for a graph)
learnloop lint       # check lessons (--verify: does each cited paragraph support its claim?)
learnloop stats      # retention, transfer, hints, items needing attention
```

The agent proposes the map from the mission and registers it; the CLI stores it and works out what is ready:

```bash
learnloop plan basics --title "Syntax basics" --why "needed for everything"
learnloop plan closures --title "Closures" --requires basics
learnloop assume basics --reason "stated 5 years of JS"   # known without evidence
learnloop add closures --lesson lessons/0001-closures.html --q ".." --a ".."  # converts a planned item
learnloop requires closures --add scope --remove basics
```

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
state/config.json    optional, holds the grader command (`learnloop config`)
sources/             ingested source text with numbered paragraphs
export/              Obsidian notes and anki.tsv
```

## Repo layout

```
skill/learnloop/SKILL.md        entry point, read by the agent
skill/learnloop/GATES.md        evidence kinds, grades, levels
skill/learnloop/SOURCES.md      ingesting and citing
skill/learnloop/teach/          vendored copy of teach (MIT), see UPSTREAM
skill/learnloop/scripts/        the CLI
tools/sync-teach.sh             re-vendor teach from upstream
tests/                          python3 -m unittest discover -s tests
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
- `grade --verdict-json` is refused when a grader is configured. `grade --packet` is always allowed.
- Planned items are on the map but not taught. They have no schedule and are never due. A prerequisite is satisfied only when it is assumed, `independent` or `mastered`.
- `requires` and `plan` refuse unknown ids, self reference and cycles.
- A cold attempt on a planned item is placement. It leaves the map only when the result would be `independent` under the usual hint and grader rules; a failed attempt keeps its evidence and does not count against the item.
- `assume` is only for planned items. An assumed item is never reported as mastered.
- Obsidian export skips planned items and writes `MAP.md` with the Mermaid graph when a map exists. It skips items with no independent pass unless `--all`, which flags them. Its evidence table shows who graded each attempt.

## Measuring whether it works

`learnloop stats` (or `--json`) computes these from recorded evidence only. Planned items are left out. A rate prints its numerator and denominator, and `n/a` when the denominator is zero.

- **Delayed retention rate.** For each item with an independent pass, take its first `retrieval` attempt dated at least 7 days after that pass. The rate is the share of those attempts that passed with no hints. A later success does not repair an earlier miss. This is the number that matters most.
- **Transfer pass rate.** Each item's first `transfer` attempt. Share that passed with at most 1 hint.
- **Independent first-attempt pass rate.** Each item's first `independent` attempt, same rule. Placement attempts count, so an item the learner placed out of counts as a first-time pass.
- **Mean hints per assessed attempt.** Hints divided by attempts, over `independent` and `transfer` evidence.
- **Days from taught to independent.** The median, over items that have both, of the days from the item's `created` date to its first counted independent pass. Items that were placed out of (the CLI stores a `placed` date on them; data from before that field exists counts as not placed) are skipped, because they were never taught.
- **Grading.** The share of `independent` and `transfer` evidence graded by the independent grader rather than the teacher, and the number of overrides.
- **Counts per level.** The same progress line as `learnloop status`.
- **Needs attention**, one line per item and reason, each with a suggestion: a leech (3 or more lapses: split the item or reteach it), too easy (4 or more retrievals, all `easy`, no lapses: a harder prompt or a transfer task), a taught item with no retrieval prompts, an item with only one, a stalled item (taught 14 or more days ago, never attempted independently) and a decayed item. Leeches also appear under "Repair first" in `learnloop next`.

Where a grader is configured, a teacher-graded `independent` or `transfer` pass does not start the retention clock, as in `status`.

## Surviving compaction

When a harness compacts the conversation, most of them summarise away the skill instructions the agent loaded. `learnloop resume` restores the mission, the hard rules, any attempt in progress with its hints, what is due and what to teach next, from files alone. Each workspace's `AGENTS.md` tells the agent to run it. To make that automatic, [adapters/](adapters/README.md) has a hook for Claude Code, Codex CLI, pi and opencode that injects the briefing at session start and after every compaction. Only the pi adapter has been run live; the table in that README says exactly what is verified for each.

## Not built yet

- A headless script that calls a model API to pre-generate material (lesson drafts, candidate prompts from a source).
