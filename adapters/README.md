# Harness adapters

When an agent's context is compacted, the skill instructions it loaded are usually summarised away, and it may forget what happened mid-attempt. `learnloop resume` rebuilds everything from the workspace files. These adapters make each harness run it automatically at session start and after every compaction, so the agent does not have to choose to.

```
adapters/
  learnloop-resume-hook.sh   shared script, used by all four adapters
  claude-code/               settings snippet + notes
  codex/                     hooks.json + notes
  pi/                        extension (one TypeScript file)
  opencode/                  plugin (one TypeScript file)
  tests/                     unit tests for the shared script
```

Run the tests with `python3 -m unittest discover -s adapters/tests`.

## The shared script

`learnloop-resume-hook.sh [directory]` prints a one-line header and then the output of `learnloop resume`, if and only if the directory is inside a teaching workspace (a `state/items.json` at or above it). Otherwise it prints nothing. So a global install is invisible outside workspaces.

- Directory: the first argument; else the `cwd` field of a JSON object on stdin (Claude Code and Codex send hook input that way; stdin is parsed with `python3` and waited on for at most 2 seconds); else `$PWD`.
- CLI: `learnloop` on `PATH`, else `../skill/learnloop/scripts/learnloop.py` relative to the script's real location (symlinks are resolved).
- It never breaks a session: every failure prints nothing on stdout and the exit status is always 0. stderr is discarded.
- Timeout: macOS has no `timeout`, so `python3` caps the CLI call at 10 seconds (`subprocess.run(..., timeout=10)`). A test with a CLI that sleeps for 30 seconds checks it.

## Install by hand

In every case below, `REPO` is the absolute path of this repository, for example `/Users/you/Code/learnloop`. The script must stay executable (`chmod +x adapters/learnloop-resume-hook.sh`; it is already executable in this checkout).

### Claude Code

1. Open `~/.claude/settings.json` (all projects) or `.claude/settings.json` (one project).
2. Merge the `hooks` object from `adapters/claude-code/settings-snippet.json`. If `SessionStart` already exists, add the entry to its array.
3. Replace `/ABSOLUTE/PATH/TO/learnloop` with `REPO`.
4. Start Claude Code in a workspace and run `/hooks` to see the entry.

### Codex CLI

1. Copy `adapters/codex/hooks.json` to `~/.codex/hooks.json`, or merge its `SessionStart` entry into the file you already have.
2. Replace `/ABSOLUTE/PATH/TO/learnloop` with `REPO`.
3. Start `codex` interactively once and approve the hook in the startup review. Codex does not run a hook you have not approved.

See `adapters/codex/NOTES.md` for details.

### pi

Either run `./install.sh --pi-extension` (symlinks the file into `~/.pi/agent/extensions/learnloop-resume.ts`; `./install.sh --uninstall` removes it), or do it by hand:

```bash
mkdir -p ~/.pi/agent/extensions
ln -s REPO/adapters/pi/learnloop-resume.ts ~/.pi/agent/extensions/learnloop-resume.ts
```

Try it without installing: `pi -e REPO/adapters/pi/learnloop-resume.ts` in a workspace. The extension finds the shared script from its own real location. Set `LEARNLOOP_RESUME_HOOK` to a different script path if you copy the file instead of linking it.

### opencode

```bash
mkdir -p ~/.config/opencode/plugins
ln -s REPO/adapters/opencode/learnloop-resume.ts ~/.config/opencode/plugins/learnloop-resume.ts
```

For one project only, use `.opencode/plugins/` in that project instead. If your opencode does not follow the symlink, copy the file and set `LEARNLOOP_RESUME_HOOK=REPO/adapters/learnloop-resume-hook.sh` in the environment that starts opencode.

## How each adapter injects the briefing

| Harness | Session start | After compaction |
|---|---|---|
| Claude Code | `SessionStart` hook, source `startup` / `resume` / `clear`; stdout is added to context | `SessionStart` hook, source `compact` |
| Codex CLI | `SessionStart` hook, queued at session creation and run at the start of the first turn; stdout becomes a developer message | after a compaction a `compact` source is queued and the hook runs at the start of the next turn |
| pi | `session_start` event (not for `reload`): `pi.sendMessage` appends a custom message, no model call | `session_compact` event: same. If the compaction is an overflow retry, it waits and attaches the message in `before_agent_start` of the next prompt |
| opencode | `experimental.chat.system.transform` appends the briefing to the system prompt; computed once per session | `session.compacted` event clears the cache, so the next step recomputes it; `experimental.session.compacting` also hands the briefing to the model that writes the summary |

## What was verified

"Live" means I ran it. "Source" and "docs" mean I read it and did not run it. Nothing below is rounded up.

| Harness | Verified | How | Not verified |
|---|---|---|---|
| Shared script | Briefing via argument, stdin JSON, `$PWD`; subdirectory; precedence argument > stdin > `$PWD`; silent outside a workspace and for a missing directory; malformed or odd stdin; CLI missing; `learnloop` on `PATH` preferred; failing CLI prints nothing; hanging CLI cut off after about 10 s; symlinked script; hint count and hint text reach the output | Live: 16 unit tests in `adapters/tests/test_resume_hook.py`, `python3 -m unittest discover -s adapters/tests` | Not tested on Linux, with `dash` as `sh`, or with a `python3` older than 3.8. Uses only `sh`, `python3` standard library, `dirname` and `pwd -P` |
| Claude Code | `SessionStart` accepts `type: "command"` hooks. Matcher values `startup`, `resume`, `clear`, `compact`, `fork` exist, and a value made of names joined by `\|` is an exact list. Hook input is JSON on stdin with `cwd`. Plain-text stdout of a `SessionStart` hook is added to Claude's context. `timeout` is in seconds. Settings location `~/.claude/settings.json` | Docs: https://code.claude.com/docs/en/hooks, sections "Matcher patterns", "SessionStart", "SessionStart input", "SessionStart decision control" and the exit-code section ("On these events, your plain-text stdout reaches Claude", fetched 2026-11-28) | No live run. Not checked: that the installed `claude` build matches that page, and that the briefing actually reaches the model after `/compact` |
| Codex CLI 0.159.3 | Hooks are on by default. `~/.codex/hooks.json` with `{"hooks": {"SessionStart": [{"matcher", "hooks": [{"type": "command", "command", "timeout", "statusMessage"}]}]}}` parses. Matcher `a\|b` is an exact list against the source (`startup`, `resume`, `clear`, `compact`, `fork`). Compaction queues a `compact` source. Plain non-JSON stdout on exit 0 becomes model context, recorded as a developer message. Input JSON has `cwd`. An unapproved hook does not run | Source, tag-matching clone (version 0.159.3 in `Cargo.toml:161`): `features/src/lib.rs:1220-1225` (default on); `config/src/hook_config.rs:12` (`HooksFile`), `:154` (`MatcherGroup`), `:165` (`Command`); `hooks/src/engine/discovery.rs:339` (`hooks.json` loader), `:160` (warning when TOML and JSON both define hooks), `:794` (trust status), `:714` (only trusted or managed hooks become handlers); `hooks/src/events/common.rs:137-173` (matcher); `hooks/src/events/session_start.rs:24` (sources), `:305` (plain stdout as context); `core/src/session/mod.rs:4207` (queue `compact`); `core/src/session/session.rs:1895-1917` (startup, resume, clear sources queued); `core/src/hook_runtime.rs:127` (run pending at turn start), `:849-873` (stored as developer messages); `cli/src/main.rs:3516` (bypass flag) | No live run (the account rejects the configured model, and `~/.codex/config.toml` was not touched). Not checked: that the installed binary's startup review actually lists a `~/.codex/hooks.json` entry; how `codex exec` treats an unapproved hook; that the source clone is exactly the installed build (versions match, commit not compared) |
| pi 0.84.2 | Extension loads with no error through pi's own loader. At session start the briefing is in the model's context: a real model, with no tools and no context files, answered the in-progress attempt and hint count correctly with the extension and could not without it. Outside a workspace nothing is injected. `session_compact` handler injects a message, and does not when `willRetry` is true; the pending message then comes out of `before_agent_start` | Live, 2 model calls (see below) plus a no-model script using pi's SDK (`DefaultResourceLoader`, `bindExtensions`, `extensionRunner.emit`). API from `docs/extensions.md` lines 117-118 (global extensions dir), 281-333 (lifecycle), 451-480 (`session_compact`), 521-550 (`before_agent_start`), 1389-1410 (`sendMessage`), 1641 (`exec`); `dist/core/agent-session.js:1068` (`sendCustomMessage`), `:1441-1470` and `:1679-1700` (`session_compact` is emitted after the messages are rebuilt) | Compaction itself was not triggered: it needs a model call to summarise and a long session, and `-p` mode has no way to run `/compact`. The `session_compact` path was only tested by emitting the event by hand. The `before_agent_start` branch was only checked to return a message, not run in a full model turn. `./install.sh --pi-extension` was not run (not allowed), and pi's discovery of the symlink was not run live; `dist/core/extensions/loader.js:522` accepts symbolic links |
| opencode 1.19.x | Hook names and signatures `experimental.chat.system.transform`, `experimental.session.compacting`, `event`; the `session.compacted` event and its `sessionID`; system prompt rebuilt on each step with the transform; `{plugin,plugins}/*.{ts,js}` discovery that follows symlinks; any non-function export makes loading fail | Source at tag `v1.19.6` (commit `f4e363c8295fa90a03dddc451882fffe8fbce357`) of github.com/anomalyco/opencode (the repository formerly known as sst/opencode): `packages/plugin/src/index.ts:224` (`event`), `:291` (system transform), `:305` (compacting); `packages/opencode/src/session/llm/request.ts:69` (transform call with `sessionID`); `packages/opencode/src/agent/agent.ts:381` (a call without `sessionID`); `packages/opencode/src/session/compaction.ts:374` (compacting hook, `context` appended to the summary prompt), `:554` (`Compacted` published); `packages/schema/src/session-compaction-event.ts:7`; `packages/opencode/src/plugin/index.ts:259` (event delivery), `:107` (non-function export); `packages/opencode/src/config/plugin.ts:21-26` (discovery) | opencode is not installed, so the plugin was never loaded by it or by Bun. Only the logic was run: `node --experimental-strip-types` called the three hooks with fake arguments and checked the system entry, the compaction context and the cache reset. Not checked: that the briefing stays in the model's view after a real compaction; that a symlinked plugin path loads under Bun; whether versions other than 1.19.6 (for example 2.x) keep these hook names |

### Live pi check

Scratch workspace with one item and an attempt in progress with one hint logged (`learnloop init`, `add borrow`, `start borrow --kind independent`, `hint borrow --note "think about aliasing and who can write"`). pi ran in that directory with the extension loaded by path, no session file, no extension discovery, no skills, no context files (so `AGENTS.md` was not read) and no tools (so the agent could not run `learnloop` itself).

With the extension:

```
pi --no-session -ne -ns -nc -nt -e REPO/adapters/pi/learnloop-resume.ts -p "What attempt is currently in progress, and how many hints have been given so far? Answer in one or two sentences."
The attempt in progress is **borrow** (independent): "Explain why two mutable borrows of one value cannot coexist." **One** hint has been given so far ("think about aliasing and who can write").
```

Control, same command without `-e`:

```
I don’t have any tools or file access in this session, so I can’t inspect the `pws` scratchpad to see which attempt is in progress or how many hints have been given. ...
```

## Design notes and deviations

- The Claude Code and Codex matcher is `startup|resume|clear|compact`, one more value (`clear`) than the minimum, because `/clear` also drops the conversation. `fork` is left out because a fork keeps its history.
- pi injects with `pi.sendMessage` and `display: false`, so the briefing is in the model's context but not printed in the terminal. Change it to `true` to see it.
- opencode puts the briefing in the system prompt on every step instead of only appending it to the compaction prompt. The compaction hook only adds `context` to the summary prompt, which the summariser is free to paraphrase or drop. The system prompt is rebuilt on every step, so it is the dependable place. Both are used.
- Codex runs a compaction hook at the start of the next turn, not during the compaction. The briefing is therefore in context before the model's first reply after compaction, not before the compaction summary is written.
