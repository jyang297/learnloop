# Claude Code adapter

Merge `settings-snippet.json` into the `hooks` object of `~/.claude/settings.json` (all projects) or `.claude/settings.json` (one project). Replace `/ABSOLUTE/PATH/TO/learnloop` with the real path of this repository. If you already have a `SessionStart` array, add the object to it instead of replacing it.

How it works:

- Claude Code runs the command when a session starts, resumes, is cleared or is compacted. It sends hook input as JSON on stdin; the shared script reads the `cwd` field from it.
- A `SessionStart` hook's plain-text stdout is added to Claude's context. No JSON wrapper is needed.
- The matcher `startup|resume|clear|compact` is a list of exact source names. `clear` is included because `/clear` also drops the conversation. `fork` is left out because a fork keeps its history.
- Outside a teaching workspace the script prints nothing, so the hook is invisible in other projects.
- `timeout` is in seconds. The script caps the CLI call at 10 seconds itself.

Run `/hooks` inside Claude Code to confirm the hook is registered.
