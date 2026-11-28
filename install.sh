#!/usr/bin/env bash
# Install learnloop for every agent harness on this machine by symlinking.
#   ./install.sh              skill -> ~/.agents/skills (pi, Codex CLI, opencode), CLI -> ~/.local/bin
#   ./install.sh --claude     also link into ~/.claude/skills
#   ./install.sh --pi-extension  also link the pi extension adapters/pi/learnloop-resume.ts into
#                             ~/.pi/agent/extensions (briefing at session start and after compaction)
#   ./install.sh --uninstall  remove the links this script created
set -euo pipefail
repo="$(cd "$(dirname "$0")" && pwd)"
skill="$repo/skill/learnloop"
cli="$skill/scripts/learnloop.py"
bindir="${LEARNLOOP_BIN:-$HOME/.local/bin}"
pi_ext_dir="${LEARNLOOP_PI_EXTENSIONS:-$HOME/.pi/agent/extensions}"
pi_ext="$repo/adapters/pi/learnloop-resume.ts"
want_pi_ext=0
targets=("${LEARNLOOP_SKILLS:-$HOME/.agents/skills}")
mode=install
for arg in "$@"; do
  case "$arg" in
    --claude) targets+=("$HOME/.claude/skills") ;;
    --pi-extension) want_pi_ext=1 ;;
    --uninstall) mode=uninstall; targets+=("$HOME/.claude/skills") ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

link() { # link <source> <destination>; refuses to replace anything that is not our own symlink
  local src="$1" dst="$2"
  if [ -L "$dst" ]; then
    [ "$(readlink "$dst")" = "$src" ] && { echo "ok       $dst"; return; }
    echo "skipped  $dst (a different symlink is already there)" >&2; return
  fi
  [ -e "$dst" ] && { echo "skipped  $dst (exists and is not a symlink)" >&2; return; }
  mkdir -p "$(dirname "$dst")"
  ln -s "$src" "$dst"
  echo "linked   $dst"
}
unlink_ours() {
  local src="$1" dst="$2"
  if [ -L "$dst" ] && [ "$(readlink "$dst")" = "$src" ]; then rm "$dst"; echo "removed  $dst"; fi
}

chmod +x "$cli"
for t in "${targets[@]}"; do
  if [ "$mode" = install ]; then link "$skill" "$t/learnloop"; else unlink_ours "$skill" "$t/learnloop"; fi
done
if [ "$mode" = install ]; then
  link "$cli" "$bindir/learnloop"
  case ":$PATH:" in *":$bindir:"*) ;; *) echo "note: $bindir is not on PATH" >&2 ;; esac
else
  unlink_ours "$cli" "$bindir/learnloop"
fi
if [ "$mode" = install ]; then
  if [ "$want_pi_ext" = 1 ]; then link "$pi_ext" "$pi_ext_dir/learnloop-resume.ts"; fi
else
  unlink_ours "$pi_ext" "$pi_ext_dir/learnloop-resume.ts"
fi
