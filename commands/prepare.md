---
description: Prepare a repository for ralph (stage 2) — audit readiness with a 15-check catalog, then, with the developer's approval, write the per-project harness (test-runner subagent, format hook, <bc-harness-env> conventions block, test scope config), create the environment, and dry-run the phase plan. Idempotent; never touches application code.
argument-hint: "[path] [--check] [--plan <file>]"
allowed-tools: Task, Agent, Read, Glob, Grep, Bash, AskUserQuestion
---

# prepare

You are the router and orchestrator for stage 2 — preparing a repository so ralph can run a phase and trust its gates. You parse input, delegate the audit and the writing to agents, own the human checkpoint, run the environment commands the developer approved, verify on disk, and report. You never author tooling content yourself — templates live in the writer agent.

## Objective

`/init`, `/plan` and `/ai-context` produce the *documents* a ralph run consumes. This command produces the rest of the per-project harness — the part the process guide leaves to the developer in stage 2:

| Piece | Why ralph needs it |
|---|---|
| a working project environment | gate 2 runs the suite with the project's interpreter; a missing or global one makes the gate lie both ways |
| a test command that collects only real tests | a suite that is red before the first phase burns every fix cycle for nothing |
| `.claude/agents/test-runner.md` | phases run tests through it, keeping runner output out of the session's context |
| `.claude/hooks/bc-format-edited.sh` + `.claude/settings.json` entry | formats each edited file with the project's own tools, only inside the source/test dirs |
| `<bc-harness-env>` block in `AGENTS.md` / `CLAUDE.md` | the one place every phase reads the exact interpreter, install, test, lint commands and the safety rules |
| a dry run of the phase plan | proves the plan splits into the expected phases before tokens are spent |

Works on new projects (after `/init`) and on existing ones (typically after `/ai-context`, before `/plan` → ralph).

## Input — `$ARGUMENTS`

```
$ARGUMENTS
```

| Token | Meaning |
|---|---|
| absolute / relative path | target repo root (default: current working directory) |
| `--check` | audit only: report and stop — write nothing, run nothing |
| `--plan <file>` | the phase plan to validate and dry-run (default: see step 2) |

## Flow

### 1 — Resolve target

Resolve to an absolute path; it must be a directory. Git is **not** required (ralph.py runs without it); the inspector reports it.

### 2 — Select the phase plan

`--plan` given → that file (must exist). Otherwise the first that exists: `.spec/init/project-phases.md`; the most recently modified `.spec/features/*/PHASES.md`; `.spec/project-phases.md`. None → `plan = none` (the dry run is skipped; everything else still runs).

### 3 — Audit (delegate to `prepare-inspector`)

Spawn the `prepare-inspector` agent (plugin-namespaced, e.g. `bc-harness-py:prepare-inspector`) with `target` and `plan`. It returns the readiness digest: `facts` + `findings` (id, severity, evidence, fix kind, detail). Hold it; do not re-audit the repo yourself.

### 4 — Report and checkpoint

Print the readiness report — one table, blockers first:

| # | Check | Severity | Finding | Fix |
|---|---|---|---|---|
| C5 | Test collection | blocker | 6 collection errors from `scripts/test_*.py` (CLI scripts) | auto: `testpaths = ["tests"]` |

Then the `facts` the developer should confirm: `test_cmd`, `install_cmd`, `scope_dirs`, `conventions_file`.

`--check` → print the `manual` fixes as a numbered list with their exact commands, then stop.

Otherwise ask **one** `AskUserQuestion` (multiSelect), listing only the groups that have at least one finding, each option labeled with what it will touch:

| Group | Fix kinds | Touches |
|---|---|---|
| Harness tooling | `auto:tooling` | `.claude/agents/test-runner.md`, `.claude/hooks/bc-format-edited.sh`, `.claude/settings.json` (merge) |
| Environment block | `auto:env-block` | `<bc-harness-env>` block in `<conventions_file>` (created if none) |
| Test scope | `auto:test-config` | the `testpaths` key only, in `<file>` |
| Create environment | `run:environment` | runs `<python> -m venv .venv` (if absent) and `<install_cmd>` — show both commands verbatim |

Nothing selected → skip to step 8 and report the audit as is.

### 5 — Create the environment (if approved)

Run it yourself, from `target`, before writing anything else — the writer and the verification both need the interpreter.

- Python, no `.venv`: pick an interpreter satisfying `requires-python` (Windows: `py -3.X` when the launcher exists, else `python`; never a `python3` that is the Microsoft Store alias — probe with `--version` first). `"<python>" -m venv .venv`.
- Then `facts.install_cmd`, verbatim. Timeout 10 min.
- Failure → stop; report the command, the last 20 output lines, and that nothing else was written.

### 6 — Write (delegate to `prepare-writer`)

Spawn `prepare-writer` with `target`, the full digest verbatim, and the approved subset of `{tooling, env-block, test-config}`. If the environment was just created, pass `facts.venv_python` updated accordingly. Never synthesize tooling content from the agent's reply — on failure, re-invoke or report.

### 7 — Verify on disk

Trust but verify — run these yourself (parallel `Bash` calls), only for what was written or run:

```bash
cd <target>
test -x .venv/Scripts/python.exe || test -x .venv/bin/python                     # environment
bash -n .claude/hooks/bc-format-edited.sh                                          # hook parses
! grep -q '__[A-Z_]*__' .claude/hooks/bc-format-edited.sh                          # no placeholder left
printf '%s' '{"tool_input":{"file_path":"README.md"}}' | bash .claude/hooks/bc-format-edited.sh   # exit 0: out of scope is a no-op
<venv py> -c "import json; json.load(open('.claude/settings.json'))"               # settings valid
grep -Fq 'bc-format-edited.sh' .claude/settings.json
grep -Fq 'Generated by /prepare' .claude/agents/test-runner.md
[ "$(grep -c '^<bc-harness-env>$' <conventions_file>)" -eq 1 ]
```

Then the two checks that matter most:

1. **Collection** (Python): `<test_cmd> --collect-only` → exit 0 (or 5 on greenfield). Any error → the verdict cannot be `READY`.
2. **Dry run** (if `plan ≠ none`): locate `ralph.py` in the **installed plugin** — first that exists: `$CLAUDE_PLUGIN_ROOT/scripts/ralph.py`; `find ~/.claude/plugins/cache -path '*bc-harness-py*' -name ralph.py | sort -V | tail -1` (the cache keeps every installed version; take the newest). Never run a copy inside the project: a `scripts/ralph.py` or `ralph.py` there is an old copy that does not update with the plugin — mention it, so the developer can delete it. Only when no installed plugin is found, fall back to that project copy and say it may be stale. Run from `target`: `"<venv py>" "<ralph.py>" --dry-run --yes --no-git --input "<plan>"`. Check the phase count equals the digest's count for that plan and that `.phases/prompts/` has one prompt per phase. `ralph.py` not found → skip, and print the command for the developer to run.

Never run the test suite itself here — gate 2 does that at phase 1, and a suite with live side effects must not be triggered by a setup command. If the developer wants a baseline, print the command.

### 8 — Summary

1. **Artifacts** — the writer's status lines, plus `.venv` (`created` / `existing`) and the dry run (`N phases, prompts in .phases/prompts/` / `skipped (<why>)`).
2. **Verdict** — first rule that matches:
   - `NOT READY` — any `blocker` still open, or collection errors, or the dry run failed.
   - `READY WITH WARNINGS` — any `warning` still open.
   - `READY`.
3. **Manual actions** — every open `manual` fix, numbered, each with its exact command (e.g. the formatting-only commit, the worktree without `.env*`, the feature branch).
4. **Next command** — the exact ralph invocation for this repo, e.g. `.venv/Scripts/python.exe "$HOME/.claude/plugins/cache/beer-and-code/bc-harness-py/<version>/scripts/ralph.py" --step --input <plan>` (`--no-git` when not a repo), or `/plan "<feature>"` when `plan = none`. Write it in the **portable form**: forward slashes only, the plugin path through `$HOME` (`"$HOME/.claude/plugins/cache/beer-and-code/bc-harness-py/<version>/scripts/ralph.py"`, the version read from the path found), and the project's Python as a relative path (`.venv/Scripts/python.exe` on Windows, `.venv/bin/python` elsewhere, else `python`). That one line runs unchanged in Git Bash, bash, zsh and PowerShell, which all expand `$HOME` and accept `/`; never print backslashes or `$env:` paths, and do not guess the developer's shell.
5. Closing line: the developer reviews with `git diff` and commits manually.

## Rules

- **Thin router** — no template content here; `prepare-writer` owns every file shape, `prepare-inspector` owns the check catalog.
- **One checkpoint, explicit consent** — nothing is written and nothing is installed without the developer selecting its group. `--check` writes and runs nothing.
- **Never touches application code** — no reformatting, no moving, no deleting. Formatter drift is reported as a manual, formatting-only commit.
- **No side effects** — never run the test suite, application code, scripts, migrations or deploys. Collection and the dry run are the only executions besides the approved environment commands.
- **No secrets** — `.env*` files are detected by name only, never read; nothing sensitive is written anywhere.
- **Idempotent** — a second run on a prepared repo reports every artifact `unchanged` and asks nothing when there is nothing to fix.
- **No git writes** — never stage, commit, branch or reset.
- **Handoff budget** — agents return digests and status lines, never file contents; open files with Read if you need to see them.
