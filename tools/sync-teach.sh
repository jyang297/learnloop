#!/usr/bin/env bash
# Re-vendor Matt Pocock's `teach` skill (MIT, github.com/mattpocock/skills) into skill/learnloop/teach/.
# Usage: tools/sync-teach.sh [path-to-teach-skill]   (default: ~/.agents/skills/teach)
set -euo pipefail
src="${1:-$HOME/.agents/skills/teach}"
dst="$(cd "$(dirname "$0")/.." && pwd)/skill/learnloop/teach"
[ -f "$src/SKILL.md" ] || { echo "no SKILL.md in $src" >&2; exit 1; }
mkdir -p "$dst"
# SKILL.md is renamed to TEACH.md so harnesses that discover skills recursively
# do not register the vendored copy as a second `teach` skill.
cp "$src/SKILL.md" "$dst/TEACH.md"
for f in MISSION-FORMAT.md RESOURCES-FORMAT.md LEARNING-RECORD-FORMAT.md GLOSSARY-FORMAT.md; do
  sed 's#(\./SKILL\.md)#(./TEACH.md)#g' "$src/$f" > "$dst/$f"
done
commit="unknown"
lock="$HOME/.agents/.skill-lock.json"
if [ -f "$lock" ]; then
  commit="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["skills"].get("teach",{}).get("commit","unknown"))' "$lock")"
fi
printf 'source: https://github.com/mattpocock/skills (skills/productivity/teach)\nlicense: MIT\ncommit: %s\nsynced: %s\n' "$commit" "$(date +%F)" > "$dst/UPSTREAM"
echo "vendored teach@$commit into $dst"
git -C "$dst" diff --stat -- . 2>/dev/null || true
