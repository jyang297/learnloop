#!/usr/bin/env bash
# Install learnloop for every agent harness on this machine by symlinking.
#   ./install.sh              skill -> ~/.agents/skills (pi, Codex CLI, opencode), CLI -> ~/.local/bin
#   ./install.sh --claude     also link into ~/.claude/skills
#   ./install.sh --pi-extension  also link the pi extension adapters/pi/learnloop-resume.ts into
#                             ~/.pi/agent/extensions (briefing at session start and after compaction)
#   ./install.sh --daily-reminder HH:MM  run `learnloop notify` every day at that time: a launchd agent on
#                             macOS, the equivalent crontab line (nothing is changed) elsewhere
#   ./install.sh --uninstall  remove the links this script created, and the launchd agent if it made one
set -euo pipefail
repo="$(cd "$(dirname "$0")" && pwd)"
skill="$repo/skill/learnloop"
cli="$skill/scripts/learnloop.py"
bindir="${LEARNLOOP_BIN:-$HOME/.local/bin}"
pi_ext_dir="${LEARNLOOP_PI_EXTENSIONS:-$HOME/.pi/agent/extensions}"
pi_ext="$repo/adapters/pi/learnloop-resume.ts"
want_pi_ext=0
reminder=""
launch_agents="${LEARNLOOP_LAUNCH_AGENTS:-$HOME/Library/LaunchAgents}"
plist="$launch_agents/com.learnloop.today.plist"
plist_marker="created by learnloop install.sh"
os="${LEARNLOOP_OS:-$(uname -s)}"
targets=("${LEARNLOOP_SKILLS:-$HOME/.agents/skills}")
mode=install
while [ $# -gt 0 ]; do
  case "$1" in
    --claude) targets+=("$HOME/.claude/skills") ;;
    --pi-extension) want_pi_ext=1 ;;
    --daily-reminder)
      [ $# -ge 2 ] || { echo "--daily-reminder needs a time, HH:MM" >&2; exit 2; }
      reminder="$2"; shift ;;
    --uninstall) mode=uninstall; targets+=("$HOME/.claude/skills") ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done
if [ -n "$reminder" ]; then
  if [[ "$reminder" =~ ^([01][0-9]|2[0-3]):([0-5][0-9])$ ]]; then
    reminder_hour=$((10#${BASH_REMATCH[1]})); reminder_minute=$((10#${BASH_REMATCH[2]}))
  else
    echo "--daily-reminder needs a time as HH:MM, 00:00 to 23:59 (got: $reminder)" >&2; exit 2
  fi
fi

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

xml_escape() { sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g'; }
agent_domain="gui/$(id -u)"
agent_label="com.learnloop.today"
launchctl_run() { # launchctl_run <args..>; a no-op when LEARNLOOP_SKIP_LAUNCHCTL is set
  [ -n "${LEARNLOOP_SKIP_LAUNCHCTL:-}" ] && return 0
  launchctl "$@"
}
write_plist() { # write_plist <file>
  local path_env env_home=""
  path_env="$(printf '%s' "$bindir:/usr/local/bin:/usr/bin:/bin" | xml_escape)"
  if [ -n "${LEARNLOOP_HOME:-}" ]; then
    env_home="    <key>LEARNLOOP_HOME</key><string>$(printf '%s' "$LEARNLOOP_HOME" | xml_escape)</string>"
  fi
  cat > "$1" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<!-- $plist_marker -->
<plist version="1.0">
<dict>
  <key>Label</key><string>$agent_label</string>
  <key>ProgramArguments</key>
  <array>
    <string>$(printf '%s' "$bindir/learnloop" | xml_escape)</string>
    <string>notify</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>$reminder_hour</integer>
    <key>Minute</key><integer>$reminder_minute</integer>
  </dict>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>$path_env</string>
$env_home
  </dict>
</dict>
</plist>
PLIST
}
if [ "$mode" = install ] && [ -n "$reminder" ]; then
  if [ "$os" != Darwin ]; then
    echo "note: the daily reminder is a launchd agent and this is not macOS. Nothing was changed."
    echo "      The equivalent crontab line (add it with crontab -e):"
    echo "$reminder_minute $reminder_hour * * * PATH=\"$bindir:/usr/local/bin:/usr/bin:/bin\" \"$bindir/learnloop\" notify"
  elif [ -e "$plist" ] && ! grep -q "$plist_marker" "$plist"; then
    echo "skipped  $plist (exists and was not created by this script)" >&2
  else
    mkdir -p "$launch_agents"
    new="$(mktemp)"
    write_plist "$new"
    if [ -f "$plist" ] && cmp -s "$new" "$plist"; then
      rm "$new"; echo "ok       $plist"
    else
      launchctl_run bootout "$agent_domain/$agent_label" 2>/dev/null || true
      mv "$new" "$plist"
      echo "linked   $plist (daily at $reminder)"
    fi
    if [ -n "${LEARNLOOP_SKIP_LAUNCHCTL:-}" ]; then
      echo "skipped  launchctl (LEARNLOOP_SKIP_LAUNCHCTL is set; the agent is not loaded)"
    elif launchctl_run bootstrap "$agent_domain" "$plist" 2>/dev/null || launchctl_run load -w "$plist" 2>/dev/null; then
      echo "loaded   $agent_label"
    else
      echo "skipped  launchctl could not load $plist; try: launchctl bootstrap $agent_domain $plist" >&2
    fi
  fi
fi
if [ "$mode" = uninstall ] && [ -f "$plist" ] && grep -q "$plist_marker" "$plist"; then
  if [ -z "${LEARNLOOP_SKIP_LAUNCHCTL:-}" ]; then
    launchctl_run bootout "$agent_domain/$agent_label" 2>/dev/null || launchctl_run unload "$plist" 2>/dev/null || true
  fi
  rm "$plist"; echo "removed  $plist"
fi
