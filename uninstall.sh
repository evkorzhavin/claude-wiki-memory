#!/usr/bin/env bash
#
# claude-wiki-memory — uninstaller
#
# Removes:
#   - ~/.claude/hooks/cwm-*.py
#   - ~/.claude/memory-scripts/*
#   - ~/.claude/commands/{learn,remember}.md
#   - hook entries pointing to cwm-*.py inside <cwd>/.claude/settings.json
#
# Does NOT touch:
#   - knowledge/  daily/  reports/
#   - ~/.claude/projects/<id>/memory/  (auto-memory is owned by Claude Code itself)
#
# To wipe content too, see the prompts at the end.

set -euo pipefail

HOOKS_DIR="${HOME}/.claude/hooks"
SCRIPTS_DIR="${HOME}/.claude/memory-scripts"
COMMANDS_DIR="${HOME}/.claude/commands"

log()  { printf "  \033[36m›\033[0m %s\n" "$*"; }
ok()   { printf "  \033[32m✓\033[0m %s\n" "$*"; }
warn() { printf "  \033[33m!\033[0m %s\n" "$*"; }

echo
echo "claude-wiki-memory — uninstaller"
echo "=================================="
echo

# ── 1. remove hooks ──────────────────────────────────────────────────────────
log "Removing hooks from ${HOOKS_DIR}"
for h in cwm-session-start.py cwm-session-end.py cwm-pre-compact.py; do
  if [[ -f "${HOOKS_DIR}/${h}" ]]; then
    rm "${HOOKS_DIR}/${h}"
    ok "removed: ${h}"
  fi
done

# ── 2. remove scripts ────────────────────────────────────────────────────────
if [[ -d "${SCRIPTS_DIR}" ]]; then
  log "Removing scripts from ${SCRIPTS_DIR}"
  rm -rf "${SCRIPTS_DIR}"
  ok "removed scripts"
fi

# ── 3. remove slash commands ─────────────────────────────────────────────────
log "Removing slash commands"
for c in learn.md remember.md compile.md flush-status.md; do
  if [[ -f "${COMMANDS_DIR}/${c}" ]]; then
    rm "${COMMANDS_DIR}/${c}"
    ok "removed: /${c%.md}"
  fi
done

# ── 4. clean hook entries from <cwd>/.claude/settings.json ───────────────────
SETTINGS="$(pwd)/.claude/settings.json"
if [[ -f "$SETTINGS" ]]; then
  log "Cleaning ${SETTINGS}"
  python3 - "$SETTINGS" <<'PYEOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
data = json.loads(p.read_text(encoding="utf-8"))
hooks = data.get("hooks", {})
changed = False
for event, groups in list(hooks.items()):
    new_groups = []
    for group in groups:
        kept = [h for h in (group.get("hooks") or [])
                if "cwm-" not in (h.get("command") or "")]
        if kept:
            group["hooks"] = kept
            new_groups.append(group)
        else:
            changed = True
    if new_groups:
        hooks[event] = new_groups
    else:
        hooks.pop(event)
        changed = True
if changed:
    data["hooks"] = hooks
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("  cleaned hook entries")
else:
    print("  no cwm- hook entries found")
PYEOF
fi

echo
ok "claude-wiki-memory uninstalled"
echo
echo "Wiki content (knowledge/, daily/, reports/) was preserved."
echo "Auto-memory at ~/.claude/projects/<id>/memory/ was preserved (it's Claude Code's, not ours)."
echo
echo "To wipe everything, run manually:"
echo "  rm -rf knowledge/ daily/ reports/"
echo
