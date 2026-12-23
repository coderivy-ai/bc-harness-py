# Codex workflow adapter

The command files are the canonical specification of the workflow. This adapter
does not change the artifacts, checkpoints, templates, appetite, ownership
rules or gates. In Claude Code, keep using the original slash commands.

## Tool and routing equivalents

- Ignore Claude-only frontmatter fields (allowed-tools, argument-hint, tools,
  model). Use the current host's available read/search, shell and edit tools.
  Translate Bash snippets faithfully to the active shell (or run via an
  available Bash); verify the same conditions, including hashes and stamps.
- Replace AskUserQuestion with a native user question where available, otherwise
  ask in chat and stop until the answer arrives. Never auto-confirm.
- For the init router, read the chosen canonical `commands/init/*.md` and
  execute that one interview. No SlashCommand tool is needed. Stop after one hop.
- For named agent delegation: resolve each name to `agents/<name>.md` in this
  plugin, read its full body, and provide it as role instructions together with
  the original command's specified inputs to an available general-purpose
  subagent. Inspectors must remain read-only. Do not assume Codex registers
  Claude's agent definitions or tool/model names. If subagents are unavailable,
  ask whether to use separate sequential role passes in the current session
  (not independent) or stop. Keep the role inputs, outputs and disk checks
  identical; the router itself must not invent artifact content. Do not spawn
  without required host/user permission. Never read secrets.
- Keep all original roles, including specifier, clarifier, planner, the
  ai-context inspector and two writers, and prepare inspector/writer.

## Handoff to Ralph

For plan and prepare, always use the exact `scripts/ralph.py` in the plugin
containing this skill. Resolve its absolute path; check it exists. Do not search
Claude's cache or guess a version. Use the project's venv Python, with forward
slashes, and quote paths with spaces. If a path is under HOME, use the portable
quoted `$HOME/...` form. Add `--engine codex` and `--no-git` for non-git projects.
Dry run from the target with `--engine codex --dry-run --yes --no-git --input "<plan>"`.
Print the actual runnable command, e.g. with `--step`. If the next workflow is
prepare, suggest `$bc-prepare --plan <file>` (select the skill by name).

## Prepare and test tooling

The existing writer creates Claude project tooling as before, so a project
prepared in Codex remains usable in Claude. Codex uses the shared conventions
block and exact environment/test command; Ralph uses the test-runner
instructions directly if the Claude subagent is absent. Do not claim Codex
automatically runs the Claude PostToolUse formatting hook. In Codex, run the
project's approved formatter/linter explicitly on edited in-scope files before
the test gate. The Codex plugin's separate PreToolUse venv guard must be trusted
in the host. Report these distinctions at the prepare checkpoint and summary.
A Codex-only project need not install Claude Code; its .claude files are inert
compatibility artifacts, generated only if the developer approves tooling.

## Skill names

| Claude Code | Codex skill |
| --- | --- |
| /bc-harness-py:init | `$bc-init` |
| /bc-harness-py:init:project-description | `$bc-project-description` |
| /bc-harness-py:init:user-stories | `$bc-user-stories` |
| /bc-harness-py:init:database-schema | `$bc-database-schema` |
| /bc-harness-py:init:project-phases | `$bc-project-phases` |
| /bc-harness-py:plan | `$bc-plan` |
| /bc-harness-py:ai-context | `$bc-ai-context` |
| /bc-harness-py:prepare | `$bc-prepare` |
