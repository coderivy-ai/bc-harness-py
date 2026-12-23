---
name: bc-project-description
description: Interview the developer and write the initial project description and operational profile. Use when the user explicitly invokes this BC Harness workflow.
disable-model-invocation: true
user-invocable: false
---

# bc-project-description

1. Resolve the plugin root as two parent directories above this SKILL.md. Do not confuse it with the target project's root.
2. Read [Codex workflow adapter](../../docs/codex-workflows.md) and the canonical [workflow](../../commands/init/project-description.md) in full. Follow both; the adapter takes precedence only for host-specific details.
3. The user's text following the skill invocation is the workflow argument string. Respect all scope, consent, verification and no-git-write rules in the canonical workflow.
