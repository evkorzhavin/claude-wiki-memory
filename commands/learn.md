---
description: Capture a single lesson from the current session into memory or wiki
---

The user just said `/learn`. Their intent: "this thing we just did is worth remembering."
Don't run a full `/done` cycle — extract one focused lesson and stop.

## What to do

1. **Look at the last 10-30 turns** of this conversation. Identify the single most
   non-obvious fact, gotcha, or decision worth saving.

2. **Decide where it belongs:**

   | Goes to | If... |
   |---|---|
   | `knowledge/concepts/<topic>.md` (wiki) | It's a reusable architectural fact, pattern, or how a subsystem works |
   | `~/.claude/projects/<project>/memory/feedback_<topic>.md` | It's a rule about how the user wants to work — a correction or a confirmed choice |
   | `~/.claude/projects/<project>/memory/project_<topic>.md` | It's current project state, a deadline, or a decision that was just made |
   | `<project>/.claude/skills/project-knowledge/references/learned-patterns.md` | It's a generalizable lesson from a real bug or incident |

3. **Write the entry.** For wiki: full article with `[[wikilinks]]`. For memory: frontmatter
   (`name`, `description`, `type`) + body with `**Why:**` and `**How to apply:**` lines.

4. **Update the index.** If it went to wiki — add a line in `knowledge/index.md`. If it went to
   auto-memory — add a line in `MEMORY.md`.

5. **Tell the user what you saved and where**, in two sentences max. No summary of the work itself —
   they were there.

## Anti-goals

- Don't save more than one lesson. If there are several, ask which one to capture.
- Don't save things that are already in the wiki / memory — check first via grep / Read.
- Don't save the contents of files that exist on disk (the user can grep them); save
  the *insight* about why or when something matters.
