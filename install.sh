#!/usr/bin/env bash
#
# claude-wiki-memory — installer
#
# Two run modes:
#   curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
#   ./install.sh           (when run from a clone of the repo)
#
# Behaviour:
#   1. Installs hooks → ~/.claude/hooks/  (cwm-session-start.py, cwm-session-end.py, cwm-pre-compact.py)
#   2. Installs scripts → ~/.claude/memory-scripts/  (config, utils, flush, compile, query, lint)
#   3. Installs slash commands → ~/.claude/commands/  (/learn, /remember)
#   4. Scaffolds the *current directory* with knowledge/ + memory/ + .claude/settings.json
#      (only files that don't already exist — never overwrites)
#   5. Merges hook entries into <cwd>/.claude/settings.json if it exists, else creates it
#
# Idempotent: re-running upgrades hook/script files in place but never touches user content.

set -euo pipefail

REPO_URL="https://github.com/evkorzhavin/claude-wiki-memory"
RAW_BASE="https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main"
HOOKS_DIR="${HOME}/.claude/hooks"
SCRIPTS_DIR="${HOME}/.claude/memory-scripts"
COMMANDS_DIR="${HOME}/.claude/commands"

# ── helpers ───────────────────────────────────────────────────────────────────
log()  { printf "  \033[36m›\033[0m %s\n" "$*"; }
ok()   { printf "  \033[32m✓\033[0m %s\n" "$*"; }
warn() { printf "  \033[33m!\033[0m %s\n" "$*"; }
die()  { printf "  \033[31m✗\033[0m %s\n" "$*" >&2; exit 1; }

require() {
  command -v "$1" >/dev/null 2>&1 || die "missing dependency: $1"
}

# Detect whether we're running from a local clone or piped through curl.
if [[ -f "${BASH_SOURCE[0]:-}" ]] && [[ -d "$(dirname "${BASH_SOURCE[0]}")/hooks" ]]; then
  MODE="local"
  SRC_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
else
  MODE="curl"
  SRC_ROOT=""
fi

fetch() {
  # fetch <relative-path> <dest>
  local rel="$1" dest="$2"
  if [[ "$MODE" == "local" ]]; then
    cp "$SRC_ROOT/$rel" "$dest"
  else
    curl -fsSL "$RAW_BASE/$rel" -o "$dest"
  fi
}

# ── pre-flight ────────────────────────────────────────────────────────────────
echo
echo "claude-wiki-memory — installer"
echo "================================"
echo

require python3
require curl  || true   # only needed in curl mode, but harmless
require sed
PY_VER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
ok "python3 ${PY_VER}"

# ── 1. install hooks ──────────────────────────────────────────────────────────
log "Installing hooks → ${HOOKS_DIR}"
mkdir -p "$HOOKS_DIR"
for h in session-start session-end pre-compact; do
  fetch "hooks/${h}.py" "${HOOKS_DIR}/cwm-${h}.py"
  chmod +x "${HOOKS_DIR}/cwm-${h}.py"
done
ok "hooks installed"

# ── 2. install scripts ────────────────────────────────────────────────────────
log "Installing scripts → ${SCRIPTS_DIR}"
mkdir -p "$SCRIPTS_DIR"
for f in config.py utils.py flush.py compile.py query.py lint.py; do
  fetch "scripts/${f}" "${SCRIPTS_DIR}/${f}"
done
chmod +x "${SCRIPTS_DIR}/flush.py" "${SCRIPTS_DIR}/compile.py" \
         "${SCRIPTS_DIR}/query.py" "${SCRIPTS_DIR}/lint.py"
ok "scripts installed"

# ── 3. install slash commands ─────────────────────────────────────────────────
log "Installing slash commands → ${COMMANDS_DIR}"
mkdir -p "$COMMANDS_DIR"
for c in learn remember compile flush-status; do
  fetch "commands/${c}.md" "${COMMANDS_DIR}/${c}.md"
done
ok "/learn, /remember, /compile, /flush-status installed"

# ── 4. scaffold project ──────────────────────────────────────────────────────
PROJECT_ROOT="$(pwd)"
log "Scaffolding project → ${PROJECT_ROOT}"

scaffold_file() {
  # scaffold_file <src-relative> <dest>
  local src="$1" dest="$2"
  if [[ -e "$dest" ]]; then
    warn "exists, skipping: ${dest#$PROJECT_ROOT/}"
    return
  fi
  mkdir -p "$(dirname "$dest")"
  fetch "$src" "$dest"
  ok "created: ${dest#$PROJECT_ROOT/}"
}

# knowledge/
scaffold_file "templates/knowledge/index.md"  "${PROJECT_ROOT}/knowledge/index.md"
scaffold_file "templates/knowledge/log.md"    "${PROJECT_ROOT}/knowledge/log.md"
mkdir -p "${PROJECT_ROOT}/knowledge/concepts"
mkdir -p "${PROJECT_ROOT}/knowledge/connections"
mkdir -p "${PROJECT_ROOT}/daily"

# memory examples (only the example files, not real ones)
mkdir -p "${PROJECT_ROOT}/.claude/memory-examples"
for ex in feedback_example project_example user_example reference_example; do
  scaffold_file "templates/memory/examples/${ex}.md" \
    "${PROJECT_ROOT}/.claude/memory-examples/${ex}.md"
done

# ── 5. merge hooks into settings.json ─────────────────────────────────────────
SETTINGS="${PROJECT_ROOT}/.claude/settings.json"
mkdir -p "${PROJECT_ROOT}/.claude"

if [[ -f "$SETTINGS" ]]; then
  log "Merging hooks into existing ${SETTINGS#$PROJECT_ROOT/}"
  python3 - "$SETTINGS" <<'PYEOF'
import json, sys, os
from pathlib import Path

p = Path(sys.argv[1])
home = os.environ["HOME"]
data = json.loads(p.read_text(encoding="utf-8"))
data.setdefault("hooks", {})

def upsert(event: str, cmd: str, msg: str, timeout: int):
    cmd_full = f"python3 {home}/.claude/hooks/{cmd}"
    block = {"type": "command", "command": cmd_full, "timeout": timeout, "statusMessage": msg}
    existing = data["hooks"].get(event, [])
    # If a cwm hook is already configured, replace it; otherwise prepend.
    cwm_present = any(
        any("cwm-" in (h.get("command") or "") for h in (group.get("hooks") or []))
        for group in existing
    )
    new_group = {"hooks": [block]}
    if cwm_present:
        new_existing = []
        for group in existing:
            kept = [h for h in group.get("hooks", []) if "cwm-" not in (h.get("command") or "")]
            if kept:
                group["hooks"] = kept
                new_existing.append(group)
        new_existing.insert(0, new_group)
        data["hooks"][event] = new_existing
    else:
        data["hooks"][event] = [new_group] + existing

upsert("SessionStart", "cwm-session-start.py", "Loading wiki memory...", 15)
upsert("SessionEnd",   "cwm-session-end.py",   "Saving session memory...", 10)
upsert("PreCompact",   "cwm-pre-compact.py",   "Saving context before compaction...", 10)

p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
PYEOF
  ok "settings.json updated"
else
  log "Creating ${SETTINGS#$PROJECT_ROOT/}"
  fetch "templates/.claude/settings.json" "$SETTINGS"
  # Substitute ${HOME} placeholders
  python3 - "$SETTINGS" "$HOME" <<'PYEOF'
import sys
from pathlib import Path
p = Path(sys.argv[1]); home = sys.argv[2]
p.write_text(p.read_text(encoding="utf-8").replace("${HOME}", home), encoding="utf-8")
PYEOF
  ok "settings.json created"
fi

# ── 6. optional: install claude-agent-sdk ─────────────────────────────────────
if ! python3 -c 'import claude_agent_sdk' 2>/dev/null; then
  warn "claude-agent-sdk not installed — flush/compile/query/lint will run in degraded mode"
  echo "        install it with: pip install claude-agent-sdk"
fi

# ── done ──────────────────────────────────────────────────────────────────────
echo
ok "claude-wiki-memory installed"
echo
echo "Next steps:"
echo "  1. Edit knowledge/index.md to describe your project (≤8000 chars)"
echo "  2. Open Claude Code in ${PROJECT_ROOT} — the wiki loads at session start"
echo "  3. Slash commands available:"
echo "       /learn          — capture one lesson into the right place"
echo "       /remember <q>   — search both memory layers (grep + LLM fallback)"
echo "       /compile        — manually run the daily-log compiler"
echo "       /flush-status   — see what the background flush is doing"
echo "  4. Health check:               python3 ${SCRIPTS_DIR}/lint.py"
echo "  5. Optional: pip install claude-agent-sdk    (for LLM summarization)"
echo
echo "Docs: ${REPO_URL}"
echo
