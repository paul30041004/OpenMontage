# _archive

Claude Code skills that were registered in `.claude/skills/` and moved out so that
Claude Code doesn't list them at the start of every session (to save tokens).
`.agents/skills/` (the Layer 3 originals that tools' `agent_skills` point to) is untouched.

Restore one: `git mv _archive/claude-skills/<name> .claude/skills/<name>`
