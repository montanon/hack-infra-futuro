# Claude Code

The instructions for every agent live in AGENTS.md, imported here so there is one source:

@AGENTS.md

Claude Code specifics:

- Skills, rules and subagents load from `.claude/skills`, `.claude/rules` and `.claude/agents`,
  which are symlinks to `.agents/`. Edit them under `.agents/`.
- A `SessionStart` hook puts `docs/field-guide/index.md` in every session's context.
- Hooks are wired in `.claude/settings.json` and run the scripts in `.agents/hooks/`.
- The Linear MCP server is declared in `.mcp.json`.
