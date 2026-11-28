# Codex CLI adapter

Save `hooks.json` as `~/.codex/hooks.json` (or merge its `SessionStart` entry into an existing one). Replace `/ABSOLUTE/PATH/TO/learnloop` with the real path of this repository. Do not also define the same hook in `config.toml`; Codex warns when one layer has hooks in both places.

How it works:

- Hooks are on by default (`hooks` feature, stable). The older key `codex_hooks` is an alias.
- Codex runs `SessionStart` hooks with a `source` of `startup`, `resume`, `clear`, `compact` or `fork`. The matcher is checked against that source. After a compaction Codex queues a `compact` source and runs the hook at the start of the next turn, so the briefing arrives with the first turn after compaction, not during the compaction itself.
- Hook input is JSON on stdin with a `cwd` field. The shared script reads it.
- On exit 0, plain stdout that is not JSON becomes additional context for the model, recorded as a developer message in the history.
- Hooks you add yourself are untrusted until you approve them, and an untrusted hook does not run. The interactive `codex` shows a startup review where you approve it. How `codex exec` treats an unapproved hook was not checked, so approve it in an interactive session first. The flag `--dangerously-bypass-hook-trust` skips the check; do not use it for this.
- The context limit for a hook defaults to about 2500 tokens and longer output is spilled to a file. A normal `learnloop resume` is far below that.
