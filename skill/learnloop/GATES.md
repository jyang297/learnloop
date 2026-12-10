# Gates

`learnloop` derives an item's level from its evidence each time it is asked. You supply honest evidence; you do not set levels.

## Levels

| Level | Reached when |
|---|---|
| `planned` | The item is on the map but has not been taught. Whatever evidence it holds, it stays `planned` until a placement pass. |
| `assumed` | A planned item the learner is taken to know, with a reason and no evidence. It satisfies prerequisites but is never `independent` or `mastered`. |
| `taught` | The item is registered. The user has seen the lesson. |
| `guided` | Any passing attempt exists, however much help it took. |
| `independent` | A passing `independent` attempt with at most 1 hint. |
| `mastered` | `independent`, plus a passing `transfer` attempt with at most 1 hint, plus a passing `retrieval` with no hints at least 7 days after the independent pass. |

A failed delayed retrieval marks the item `DECAYED` and withdraws retention until a later retrieval passes. That is the system working. Repair the gap, then let the schedule bring it back.

## Placement

A cold attempt on a planned item is how placement works. Use the same commands as for any attempt: `start`, `hint`, `submit`, `grade`, `record`. If the result would make the item `independent` under the usual rules (a passing attempt, at most 1 hint, graded by the grader when one is configured), the item stops being planned. Its schedule starts and it needs retrieval prompts, since no lesson was built. Otherwise it stays `planned` and keeps the evidence, and a failed placement attempt does not count against it later. A planned item never shows `guided`. Placing out of an item does not change its prerequisites; use `assume` on those where it is fair.

A probe is not a cold attempt. It is an ungraded oral question recorded with `learnloop probe record`. A probe that holds sets `assumed` on the item and on its prerequisites. It never makes an item `placed` or `independent`, and the item still needs a graded attempt to earn a level.

A prerequisite is satisfied when it is `assumed`, `independent` or `mastered`. `guided` is not enough.

## Graduation

A target is one thing the learner wants to be able to do. It links the items that serve it, names the level each must reach (`independent` by default, or `mastered`), and may name a capstone: an ordinary map item whose task is the whole target. The capstone counts as met at `independent` or `mastered`, under the same rules as any item, so with a grader configured it needs a grader-judged pass. It need not be one of the linked items, and a target may have a capstone and no linked items.

An `assumed` item meets a target whose level is `independent`: `learnloop assume` is the learner's stated waiver, with its reason on record. The graduation report lists it as assumed, with no evidence. It does not meet a `mastered` target, and an assumed capstone does not count.

A target is `open` until every linked item meets the level, no linked item is `DECAYED`, and the capstone is met. Then it is `ready`. `learnloop graduate <id>` records the graduation and writes `graduations/<id>.md` with the evidence behind it. A graduated target never reverts. If a linked item later falls below the level or decays, the target shows `graduated, N item(s) slipped since` and lists them. The learner may graduate a target that is not ready: `learnloop graduate <id> --force "<their reason>"`. Use it only when the learner asks for it. The report and the target list then say it was graduated by the learner's decision and list what was not met. Graduating one target does not end the workspace: the others stay open, and the review schedule keeps running.

A target may carry a deadline (`--deadline YYYY-MM-DD`). Its pace assumes one item a day: it is `behind` when more items are left than days, and `overdue` once the date has passed, and `stage`, `next` and `today` say so. The graduation report states the deadline and whether it was met.

After a target graduates, its items are in maintenance: every target they serve is graduated. A passing review of such an item is scheduled at least `learnloop config maintenance-interval` days out (default 30), whatever the normal interval would be. Graduating pushes items that have passed a retrieval out to that interval at once, except decayed ones. A failed review of a maintenance item resets it as for any item, and its target shows it as slipped.

## Evidence kinds

- `guided`: the user worked with you alongside: worked examples, step hints, in-lesson quizzes taken straight after reading.
- `independent`: the user produced the result alone, on a task they had not just been shown the answer to.
- `transfer`: the same skill on a task that differs in a way that matters: new context, new constraint, or an inverted question. A reworded copy of the lesson's example is not transfer.
- `retrieval`: a scheduled review answered from memory before anything was shown. Only this kind moves the review schedule.

## Reviews

`learnloop due` asks one prompt per item, the one asked least recently, so a pass is not the memory of a single question. An item whose last two retrievals both passed with no hints and neither a variant is due for a variant: the agent writes a task that tests the same skill on a different surface and opens it with `learnloop start <id> --kind retrieval --variant-of <n> --task ..`. The grader judges a variant against the base prompt and its reference answer. A variant is a retrieval. It moves the schedule like any other, and a failed one decays the item like any failed delayed retrieval.

`due` lists decayed items first, then the most overdue, and shows at most the daily cap (`learnloop config review-cap <n>`, default 20, 0 for none) minus the retrievals already recorded today. The rest stay due and nothing is rescheduled. The stage stays `review` while anything is due. After a failed review, `learnloop repair <id>` prints what to fix.

## Grades

- `again`: wrong, or could not produce it.
- `hard`: right, with real effort or a slip the user caught themselves.
- `good`: right.
- `easy`: right, immediate, and could explain why.

## Hints

A hint is anything you gave the user that they needed to proceed: a nudge, a pointer to the lesson, a partial step, confirming they are on the right track.

Do not count hints from memory. Open the attempt with `learnloop start <id> --kind .. --task ..`, and run `learnloop hint <id> --note ".."` at the moment you give each one. `learnloop record` then uses the logged count, and takes the kind and task from the attempt. If your context is compacted mid-attempt, `learnloop resume` shows the attempt and its hints so far. An attempt started on an earlier day that has no submitted answer is closed by `resume` and `due`: no evidence is recorded and the journal notes it. An attempt with a submitted answer stays open until you record it.

More than one hint means the attempt cannot pass the `independent` or `transfer` gate, whatever the task was meant to be. Any hint means a `retrieval` cannot prove retention.

Scheduled reviews straight from `learnloop due` need no `start`; record them directly. If you do end up hinting, `learnloop hint` opens an attempt for you.

## Independent grading

The agent that teaches should not also be the only judge of the answer. With a grader configured, the pass or fail judgement comes from a separate process that sees only the task, a rubric and the learner's verbatim answer.

1. `learnloop start <id> --kind independent --task ".." --rubric ".."`. The rubric says what a correct answer must show. It is fixed here, before the learner answers, and there is no command to change it. The only way to replace it is `start --replace`, which discards the whole attempt. A `retrieval` attempt may omit it; the item's prompts and reference answers are used instead. Any other kind needs a rubric.
2. `learnloop submit <id>` with the learner's answer, verbatim. Submitting again replaces the answer and discards any grading. If the discarded grading was a `fail`, the resubmission is logged as a hint ("resubmitted after grader feedback"), because a retry after feedback is not an independent attempt. Likewise `start --replace` on an attempt with a `fail` grading first records that attempt as `again` evidence, so a failed attempt cannot be erased by replacing it.
3. `learnloop grade <id>` runs the grader and stores its verdict, `pass` or `fail`, with reasons and what was missing. A partially correct answer is a fail.
4. `learnloop record <id> --grade ..`. After a `fail` verdict the grade must be `again`. After a `pass` verdict it must not be `again`. Among `hard`, `good` and `easy` you choose by effort, which the grader cannot see.

`--override "<reason>"` on `record` lets you record a grade that contradicts the verdict. Use it only when the grader is plainly wrong, for example it misread the task. The reason is stored in the evidence. An overridden attempt is teacher-graded, so when a grader is configured it does not count toward `independent` or `transfer`. The learner can then attempt the task again.

When a grader is configured, `independent` and `transfer` evidence counts only if someone other than the teacher graded it. `guided` and `retrieval` evidence are unaffected. If a teacher-graded pass exists that cannot count, `learnloop status` says so under what the item still needs. With no grader configured, nothing changes and levels are teacher-graded.

If the harness has no headless model command, there are two manual modes:

- `learnloop grade <id> --packet` prints the grading prompt and changes nothing. Give it to a fresh, isolated examiner that has no other context.
- `learnloop grade <id> --verdict-json <path or -> --by "<who graded it>"` stores a verdict produced that way. It is labelled `manual:<who>`. It is refused when a grader is configured (config file or `LEARNLOOP_GRADER`); run `learnloop grade <id>` instead.

## Misconceptions

A misconception is a specific wrong belief the user holds, such as "a closure copies the variable's value". A gap in knowledge, such as not knowing what a closure is, is not one; teach it instead. Record one with `learnloop misconception add <id> "<belief>"` as soon as you see it.

An open misconception blocks `mastered`. The item stays at the level its evidence gives, and `learnloop status` lists the misconception as still needed.

`due` asks for a variant built around the item's oldest open misconception, and that request replaces the stored prompt and the ordinary variant rule. Open it with `--variant-of <n> --misconception <k>`. The grader fails an answer consistent with the wrong belief. A hint-free pass is observed evidence against the belief, and `record` says so, but it never resolves the misconception.

Resolve it with `learnloop misconception resolve <id> <n> --note ".."` only after you have seen the user act correctly where the belief would have led them wrong, without being prompted. The user saying they understand now does not count. Put what they did in the note.

## What does not count

- The user saying they understand.
- A quiz passed immediately after reading the lesson: record it as `guided`.
- Work you did and the user approved.
- Recognition, such as picking the right option, where the skill is production.

## Notes

Put what the user actually did in `--note`: the task, and the observable result. A later session, possibly a different agent, will read it to decide what to teach next.
