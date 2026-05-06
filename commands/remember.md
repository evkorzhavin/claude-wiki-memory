---
description: Search the project's memory for something specific
argument-hint: query string
---

The user wants to recall something. The argument is what they're looking for.

## What to do

1. **Search both memory layers in parallel:**
   - Auto-memory: `grep -ril "$ARGUMENT" ~/.claude/projects/*/memory/`
   - Wiki: `grep -ril "$ARGUMENT" knowledge/ .claude/skills/project-knowledge/references/ FIXES.md Doc/`

2. **Read the matches.** Don't dump everything — pick the 1-3 most relevant entries.

3. **Synthesize.** Answer the user's implicit question (what they're trying to do
   right now), not just "here's what I found." Cite the source files so they can verify.

4. **Flag staleness.** If a memory file references code that may have moved (filenames,
   function names, paths), verify with the codebase before recommending. Memory snapshots
   what was true when written, not what's true now.

If nothing matches, say so honestly and suggest adjacent terms to try.
