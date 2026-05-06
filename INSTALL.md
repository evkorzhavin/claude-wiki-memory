# Install

The one-liner is in [`README.md`](README.md). This file is for everything else: vetting
the installer before running it, manual installs, custom paths, upgrading, uninstalling.

---

## Recommended: curl | bash

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/install.sh | bash
```

Run from inside the project directory you want to scaffold. The installer:

1. Downloads three hooks to `~/.claude/hooks/cwm-*.py`.
2. Downloads six scripts to `~/.claude/memory-scripts/`.
3. Downloads two slash commands to `~/.claude/commands/`.
4. In your **current directory**, creates `knowledge/`, `daily/`, and (if missing)
   `.claude/settings.json` with the hook entries.
5. If `.claude/settings.json` already exists, merges the hook entries into it
   without touching anything else.

It will not overwrite content files. Skipped paths print `! exists, skipping`.

To audit before piping:

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/install.sh | less
```

---

## Manual install (no `curl | bash`)

If you'd rather see what's happening:

```bash
git clone https://github.com/evkorzhavin/memory.git ~/src/claude-wiki-memory
cd <your-project>
~/src/claude-wiki-memory/install.sh
```

The installer detects it's running from a local clone and copies files instead of
downloading them.

To do it fully by hand:

```bash
# 1. hooks
mkdir -p ~/.claude/hooks
cp ~/src/claude-wiki-memory/hooks/session-start.py ~/.claude/hooks/cwm-session-start.py
cp ~/src/claude-wiki-memory/hooks/session-end.py   ~/.claude/hooks/cwm-session-end.py
cp ~/src/claude-wiki-memory/hooks/pre-compact.py   ~/.claude/hooks/cwm-pre-compact.py
chmod +x ~/.claude/hooks/cwm-*.py

# 2. scripts
mkdir -p ~/.claude/memory-scripts
cp ~/src/claude-wiki-memory/scripts/*.py ~/.claude/memory-scripts/
chmod +x ~/.claude/memory-scripts/{flush,compile,query,lint}.py

# 3. slash commands
mkdir -p ~/.claude/commands
cp ~/src/claude-wiki-memory/commands/*.md ~/.claude/commands/

# 4. project scaffold
cd <your-project>
mkdir -p knowledge/concepts knowledge/connections daily
cp ~/src/claude-wiki-memory/templates/knowledge/index.md knowledge/index.md
cp ~/src/claude-wiki-memory/templates/knowledge/log.md   knowledge/log.md

# 5. settings.json — see templates/.claude/settings.json for reference
```

---

## Optional: claude-agent-sdk

The hooks themselves don't need any Python packages. The *scripts* (`flush.py`,
`compile.py`, `query.py`, `lint.py`'s contradiction check) talk to Claude through:

```bash
pip install claude-agent-sdk
```

Without it:
- `flush.py` falls back to saving the raw conversation fragment to the daily log.
- `compile.py`, `query.py`, and the LLM lint check exit with a notice.

The wiki itself (Layer 1 navigation) and the auto-memory (Layer 2) work without
the SDK. You only lose the auto-summarization step.

---

## Upgrading

Re-run the installer. Hooks and scripts are overwritten in place. Templates are
not — your `knowledge/index.md`, your `MEMORY.md`, your daily logs, all preserved.

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/install.sh | bash
```

---

## Uninstalling

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/uninstall.sh | bash
```

Removes hooks, scripts, slash commands, and the `cwm-*` entries from your project's
`.claude/settings.json`. Leaves your `knowledge/`, `daily/`, `reports/` alone — those
are content, not infrastructure. To wipe content too, the uninstaller prints the exact
`rm -rf` you can copy-paste.

---

## Custom paths

The installer assumes the standard Claude Code layout. If yours differs:

```bash
# example: install scripts under XDG_DATA_HOME instead
CWM_SCRIPTS_DIR="$XDG_DATA_HOME/claude-wiki-memory" \
  ./install.sh
```

The hooks honour every `CWM_*` env var documented in [`README.md`](README.md). If you
set `CWM_SCRIPTS_DIR`, the hooks need to know about it too — easiest is a wrapper
shell script in `~/.claude/hooks/` that exports it before invoking the real hook.

---

## Verifying the install

After install, from your project directory:

```bash
# 1. hooks present
ls ~/.claude/hooks/cwm-*

# 2. scripts present
ls ~/.claude/memory-scripts/

# 3. project scaffold present
ls knowledge/

# 4. settings.json wired
python3 -c "import json; print(json.load(open('.claude/settings.json'))['hooks'].keys())"
```

Then open Claude Code in the project. The first session should print
`Loading wiki memory...` in the status line at the top of the conversation.
The injected context shows up in the system prompt — invisible to you, but
present.
