# Lessons

Read this before you write a lesson. `learnloop lint` enforces most of it.

## The rule

If a qualifying source covers the skill, the learner reads the source. The lesson is a guide to it. A source written by the subject's own authors or by an expert is more complete and better illustrated than anything you will paraphrase from it, and a close paraphrase sends the learner to a worse copy.

A lesson does only what a source cannot:

- say what to read and what to look for
- work one example, from the source, from recorded facts about the learner, or hypothetical
- address this learner's open misconceptions
- give practice with feedback

You write exposition yourself only for a recorded gap (see Authored lessons).

## Find the source first

Look in this order and stop at the first source that covers the skill:

1. Official documentation, specification or standard.
2. The field's canonical book or reference.
3. An experienced practitioner's write-up.

Ingest it with `learnloop ingest <url>`. Then propose a tier to the learner with one sentence of reasoning, for example: "This is the project's own manual, so I would call it official." Set it with `learnloop source tier <slug> <tier> --reason "<why>"` once they agree.

| Tier | Meaning |
|---|---|
| `official` | The subject's own documentation, specification or standard |
| `canonical` | A widely used textbook or reference for the field |
| `practitioner` | A write-up by an experienced practitioner |
| `unvetted` | Not judged yet. The default at ingest |

The learner's confirmation is required for `canonical` and `practitioner`. "Widely used" and "experienced" are judgements a script cannot make and you should not make alone. `official` is usually plain from the origin, but say so and let the learner object.

A guide lesson can only name a source with a qualifying tier (`official`, `canonical` or `practitioner`). Add the source to `RESOURCES.md` as `teach` describes.

## The guide lesson

```html
<main data-mode="guide" data-source="pro-git-rebasing">
  <h1>Rebasing your feature branch</h1>
  <section class="read-first">
    <a href="https://git-scm.com/book/en/v2/Git-Branching-Rebasing">Pro Git 3.6, "The Basic Rebase"</a>
    <p class="time">8 minutes</p>
    <ol class="look-for">
      <li>What happens to the original commits?</li>
      <li>Which branch moves, and which stays put?</li>
    </ol>
  </section>
  <section class="example" data-scenario="source">...</section>
  <section class="practice">...quizzes or tasks...</section>
  <blockquote cite="sources/pro-git-rebasing.md ¶125">exact words from that paragraph</blockquote>
</main>
```

`data-source` may name several slugs separated by spaces. Every part has a job:

- **`section.read-first`** sends the learner to the source: an external `http(s)` link, a `.time` estimate, and a `.look-for` list of at least two questions. The questions make the reading active, because the learner reads to answer them. Write questions the reading answers, not questions that restate the title.
- **`section.example`** works one example. It declares whose facts it uses (see The example rule). Prefer the source's own example when it has one.
- **`section.practice`** holds at least one `fieldset.quiz` (markup in SKILL.md) or an element with class `task`. This is where the learner's open misconceptions are targeted: run `learnloop misconception list` and write the practice so that each wrong belief gives a wrong answer.
- **`blockquote`** holds a verbatim quotation (next section).

Everything else is your own prose, and a guide may carry at most 150 words of it. Use it for a one-line bridge between parts, not for explanation. A guide is under 600 visible words in all.

## The example rule

Never write an invented detail as a fact about the learner. Every `section.example` carries `data-scenario`, and lint checks it:

| `data-scenario` | The example uses | Lint requires |
|---|---|---|
| `learner` | Facts the learner stated and `learnloop context add` recorded | `data-context="1,3"`, and every id exists in `learnloop context list` |
| `source` | The source's own example | A `sources/<slug>.md ¶N` reference inside the section |
| `hypothetical` | A scenario stated as invented, in the third person ("suppose a team ...") | No "your", "you're" or "you are" in the section |

Prefer the source's example when it has one. Use `learner` only for facts that are recorded. The practice task is where the learner brings their own situation: ask for it there instead of guessing it in the example.

## Quote, do not paraphrase

When a sentence from the source must appear in the lesson, quote it exactly, with its citation:

```html
<blockquote cite="sources/<slug>.md ¶N">the exact sentence</blockquote>
```

The lint check compares the quotation with that paragraph. Curly and straight quotation marks, dashes and line breaks do not matter. A changed word does. Do not add quotation marks around the text: the check compares them too.

Keep each quotation short, under 40 words, and use at most three per lesson. Quote the sentence that matters and send the learner to the source for the rest.

Experience and judgement from practitioners ("in my projects I never...") appear in their own words with their name and a citation. Never blend them into unattributed prose.

## Authored lessons

```html
<main data-mode="authored" data-gap="no official or canonical text covers our internal build tool">
```

Write an authored lesson only when no qualifying source covers the skill. Then:

- State the gap in `data-gap`, and record it in `RESOURCES.md` under `## Gaps` with the date and what you searched.
- Run `learnloop lint lessons/<file> --verify`. Every claim you author needs a source paragraph that supports it, and `--verify` checks that.
- If the lesson cites three or more paragraphs of an `official` or `canonical` source, lint refuses it: the source exists, so write a guide.

A lesson with no `data-mode` is checked as authored and gets a warning.

## Density

Anything you write must pass these rules:

- Every sentence is something the learner needs in order to do the practice. If the practice does not need it, cut it.
- No commentary about the lesson itself: not what it covers, not what came before, not a wrap-up.
- No hedging about what is or is not provable. State what the source says, or say nothing.
- One worked example beats three paragraphs.

`learnloop lint` rejects a list of stock phrases that break these rules. Passing the list does not make a lesson dense. Read the draft as the learner and delete every sentence they would skip.

## When verify rejects a claim

`learnloop lint --verify` says a cited paragraph does not support your claim. There are two fixes:

1. Delete the claim.
2. Replace it with a direct quotation from the source.

Do not soften the wording until the check passes. A weaker claim that the paragraph still does not state is still unsupported, and a vaguer one teaches less.

## Checklist before showing a lesson

1. The source is ingested, tiered with the learner's agreement, and named in `data-source`.
2. The example is the source's, or uses recorded context, or is a stated hypothetical (see The example rule).
3. The practice targets the learner's open misconceptions.
4. `learnloop lint lessons/<file> --verify` reports no errors.
