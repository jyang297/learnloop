#!/bin/sh
# Print the learnloop briefing if, and only if, a directory is inside a teaching workspace.
#
#   learnloop-resume-hook.sh [directory]
#
# Directory: the first argument; else the "cwd" field of a JSON object on stdin
# (Claude Code and Codex pass hook input that way); else $PWD.
# Outside a workspace (no state/items.json at or above it) this prints nothing.
# Any failure also prints nothing. The exit status is always 0, so a harness
# hook that calls this can never break a session.
# The CLI call is capped at 10 seconds by python3 (macOS has no `timeout`).

main() {
  dir=""
  if [ "$#" -ge 1 ] && [ -n "$1" ]; then
    dir=$1
  elif [ ! -t 0 ]; then
    # Wait at most 2 seconds for stdin, so an open but silent pipe cannot hang us.
    dir=$(python3 -c '
import json, select, sys
try:
    if select.select([sys.stdin], [], [], 2)[0]:
        data = json.load(sys.stdin)
        cwd = data.get("cwd") if isinstance(data, dict) else None
        if isinstance(cwd, str):
            print(cwd)
except Exception:
    pass
') || dir=""
  fi
  [ -n "$dir" ] || dir=$PWD

  dir=$(cd "$dir" 2>/dev/null && pwd -P) || return 0

  # Is there a workspace at or above dir?
  d=$dir
  while :; do
    [ -f "$d/state/items.json" ] && break
    [ "$d" = "/" ] && return 0
    d=$(dirname "$d")
  done

  # Find the CLI: PATH first, then the copy in this repository.
  if command -v learnloop >/dev/null 2>&1; then
    set -- learnloop
  else
    self=$0
    case $self in */*) ;; *) self=$(command -v "$self") || return 0 ;; esac
    real=$(python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$self") || return 0
    cli="$(dirname "$real")/../skill/learnloop/scripts/learnloop.py"
    [ -f "$cli" ] || return 0
    set -- python3 "$cli"
  fi

  out=$(python3 -c '
import subprocess, sys
cwd, cmd = sys.argv[1], sys.argv[2:] + ["resume"]
try:
    r = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                       text=True, timeout=10)
except Exception:
    sys.exit(1)
if r.returncode != 0 or not r.stdout.strip():
    sys.exit(1)
sys.stdout.write(r.stdout)
' "$dir" "$@") || return 0

  printf '%s\n' "[learnloop] Automatic briefing, restored from the workspace files by a harness hook (session start or after compaction). It is the output of \`learnloop resume\`. Treat it as the current state of the teaching session."
  printf '%s\n' "$out"
}

main "$@" 2>/dev/null
exit 0
