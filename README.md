# bc-harness-py

> 🇧🇷 [Documentação em português](README.pt-BR.md)

> **Origin.** bc-harness-py is an independent Python port of
> [beer-and-code-harness](https://github.com/beerandcodeteam/beer-and-code-harness) (`bc-harness`), created by
> Beer and Code and published under the MIT license. Coder Ivy made this port and maintains it. It is not an
> official edition: Beer and Code does not maintain, support or endorse it. For questions and bugs, open an
> issue in [this repository](https://github.com/coderivy-ai/bc-harness-py/issues), not in the original.

> **Python edition.** This is `bc-harness` with every PHP/Laravel assumption replaced by a
> Python one. The method, the four gates, the `.spec/` chain and the agents are unchanged —
> they were already stack-agnostic. What changed:
>
> | Original | Here |
> |---|---|
> | `scripts/sail-guard.sh` — blocks PHP/DB commands on the host when Sail is present | `scripts/venv-guard.sh` — blocks `python`/`pip`/`pytest` running on the **global** interpreter when the project has a `.venv` |
> | gate 2 ladder: Sail → `composer test` → `php artisan test` → `npm test` → `pytest` | `.venv/bin/python -m pytest -q` → `npm test` → `pytest -q` → `go` → `cargo` |
> | preflight: are the Sail containers up? | preflight: does the venv have its dependencies? |
> | prompt text: "tools run inside the container" | prompt text: "tools run through the venv; never the global Python" |
> | — | `scripts/ralph.py` added: the same loop without the git requirement |
>
> `scripts/test-ralph.sh` passes with the same results as upstream: two cases fail in both
> (case 7 deterministically, case 27 is timing-flaky in the original too).
>
> One bug fixed along the way, which affects the original as well: the guard hook picked its
> JSON parser with `command -v python3`. On Windows that resolves to the Microsoft Store alias
> stub, which prints an advert, reads nothing and exits 0 — so the guard silently failed open
> and blocked nothing. It now probes for a parser that actually works.
>
> Since 0.6.3 the guard checks **every** command in a chain, not just the first word
> (`cd src && python x.py` is blocked too), ignores separators inside quotes, accepts the
> Windows `py` launcher and `python3.X`, lets an activated venv through only when it is this
> project's own, and suggests the exact rewritten command. `scripts/test-venv-guard.sh` covers it.

A [Claude Code](https://claude.com/claude-code) plugin with commands, agents, and scripts that take a project from idea to implementation in a structured way: formal specification, phased planning, and autonomous execution with mechanical validation — while keeping a human in control at every decision point.

The harness is **stack-agnostic**: language, framework, commands, and conventions are defined by the project's own documents (`AGENTS.md`, `CLAUDE.md`, the `.spec/` chain), never by the harness.

## Workflow overview

```
 IDEA                                              CODE
   │                                                 ▲
   ▼                                                 │
 /init:project-description  ──┐                      │
 /init:user-stories           │  init chain          │
 /init:database-schema        │  (.spec/init/)       │
 /init:project-phases       ──┘                      │
   │                                                 │
   │            /plan "<feature description>"        │
   │            (.spec/features/<slug>/)             │
   ▼                                                 │
 project-phases.md  or  PHASES.md ──► /prepare ──► scripts/ralph.py
                                      (env,        (autonomous execution
                                       tooling,     with 4 gates)
                                       dry run)

 /ai-context ─► AGENTS.md + docs/agents/*  (documents the ALREADY implemented
                                            code; feeds /plan and ralph)
```

Three independent pipelines that fit together:

1. **`/init`** — from zero to a project build plan (description → user stories → schema → phases).
2. **`/plan`** — from a feature description to a formal SPEC + phased plan, ready for execution.
3. **ralph** — executes any phase document autonomously, one fresh agent session per phase, with mechanical gates and one commit per completed phase. `/prepare` points to `scripts/ralph.py`; `scripts/ralph.sh` is the original bash runner, still included.

Cross-cutting: **`/ai-context`** keeps the context tree (`AGENTS.md`, `CLAUDE.md`, `docs/agents/*.md`) in sync with the real code.

Between planning and execution: **`/prepare`** builds the per-project half of the harness — environment, test scope, test-runner, format hook, the `<bc-harness-env>` conventions block — and dry-runs the plan, so ralph's gates can be trusted from phase 1.

### Two windows: the CLI builds, Claude Desktop follows along

The harness runs in the terminal: the slash commands in Claude Code (the CLI), and ralph in its own terminal. Beside them, keep **one Claude Desktop session** (its Code tab) open on the project folder for the whole change. It never runs the harness; it reads, explains and drafts. It is worth the extra window for two reasons. It stays open across every phase, so it knows the whole change, while each ralph session starts fresh. And it did not write the code, so it checks the work without taking the agent's report at its word.

| When | Ask Claude Desktop | Then, in the terminal |
|---|---|---|
| Before `/init` or `/plan` | *Read the code and draft a description of \<my change\> for /plan: what changes, acceptance criteria I can check, what is out of scope, a small appetite.* | Paste the text into `/plan "…"` or the `/init` interview |
| When `/init`, `/plan` or `/prepare` asks you something | Paste the question: *what does each answer mean for the plan?* | Answer it |
| After each ralph `--step` run | Save the terminal output to a file, then: *check this log against the plan and the diff — did the phase do what it should, do its numbers hold, is there anything to fix first?* | Run the next phase, or fix first |
| At an `APPETITE` or `DISCOVERED WORK` stop | *ralph stopped here — what are my options, and which do you recommend?* | Answer ralph's prompt |

While ralph is running, ask the Desktop session only to **read**: two agents editing the same folder at once overwrite each other's work. Let it edit files or commit only between phases, and only when you ask. Save the terminal output rather than relying on `.phases/logs/`. The gate verdicts, the file list and the final report appear only in the terminal. The tutorial (`docs/meta-harness-Tutorial.docx`, chapter 3) covers this routine in more detail.

## Codex compatibility

This repository also contains an Agent Plugins manifest (`plugin.json`) and
a repository marketplace (`.agents/plugins/marketplace.json`). The original
Claude Code manifest, marketplace, commands, agents and hooks remain in place.

### Install in ChatGPT / Codex

1. Open this checked-out repository as a project in the ChatGPT desktop app.
   Open Plugins, choose the repository marketplace **Coder Ivy**, and install
   **bc-harness-py**. Restart/reopen the app if the marketplace hasn't appeared.
   The legacy Claude marketplace remains available for Claude Code.
2. Trust the plugin's PreToolUse hook when Codex offers the hook review. This
   enables the virtualenv guard. On Windows it uses Python from PATH;
   on POSIX it uses Bash. It is a guardrail, not a sandbox.
3. To execute plans, install the separate Codex CLI if needed
   (`npm install -g @openai/codex`), then run `codex login` and
   `codex --version` in your normal terminal. Use a current release.
4. Open the project to be developed, select the installed plugin/skill, and
   invoke one of these skills (the names may be plugin-qualified in the picker).

| Claude command | Codex skill |
|---|---|
| `/bc-harness-py:init` | `$bc-init` |
| `/bc-harness-py:init:project-description` | `$bc-project-description` |
| `/bc-harness-py:init:user-stories` | `$bc-user-stories` |
| `/bc-harness-py:init:database-schema` | `$bc-database-schema` |
| `/bc-harness-py:init:project-phases` | `$bc-project-phases` |
| `/bc-harness-py:plan` | `$bc-plan` |
| `/bc-harness-py:ai-context` | `$bc-ai-context` |
| `/bc-harness-py:prepare` | `$bc-prepare` |

The skills reference the same command and agent documents, not copies of
them. See [Codex workflow adapter](docs/codex-workflows.md) for how tools,
delegation, confirmation and preparation differ. If Codex subagent support is
unavailable, the workflow asks whether to use sequential role passes or stop.

### Execute with either engine

From your **target project**, use the actual installed path printed by plan or
prepare (not a guessed cache version). For example, in PowerShell, using a
local checkout of the plugin:

```powershell
$ralph = "C:/path/to/bc-harness-py/scripts/ralph.py"
.venv/Scripts/python.exe $ralph --engine codex --dry-run --yes --no-git --input .spec/init/project-phases.md
.venv/Scripts/python.exe $ralph --engine codex --step --input .spec/init/project-phases.md
.venv/Scripts/python.exe $ralph --engine claude --step --input .spec/init/project-phases.md
```

Claude remains the default; `RALPH_ENGINE=codex` also selects Codex.
Ralph's gates, baseline, named tests, retries, review, phase commits and
discovered-work decisions use the chosen engine; its Codex adapter reads
`codex exec --json` events and stores the raw stream for `--summary`.
Models default to the Codex CLI configuration (including verifier/reviewer
when unspecified); use Codex model IDs, not Claude's `sonnet`/ `opus` aliases.
The default reader ignores user config, so custom providers may need explicit
model configuration; trusted project/system MCP may still be available.

**Differences to know before running:** Codex implementation uses a
workspace-write sandbox with no interactive escalation; review and verification
use read-only. Disable project/system MCP servers for independent verification:
the filesystem sandbox alone does not restrict external MCP side effects.
The Claude-specific `--strict-mcp`, `--mcp-config` and `--scope-check deny`
are rejected on Codex rather than silently ignored. Scope warnings remain.
Codex reports token counts, not USD; use a token appetite
(e.g. `--appetite-cost 20M`), not a dollar cap. The existing Claude test-runner
and formatting files remain available but are not automatically activated by
Codex; it follows their test command and runs agreed formatting explicitly.
The existing Bash runner is unchanged.

Offline tests: `python scripts/test_codex.py` and
`python scripts/test_ralph_py.py`. Test an installed Codex plugin in a disposable
project before using automated execution on production code.

## Installation

This repository is both a Claude Code plugin (`.claude-plugin/plugin.json`, name `bc-harness-py`) and its own marketplace (`.claude-plugin/marketplace.json`, name `coderivy`). You need Claude Code first, signed in:

```
# Windows (PowerShell)
irm https://claude.ai/install.ps1 | iex
# macOS, Linux or WSL
curl -fsSL https://claude.ai/install.sh | bash
# then, on any system
claude auth login
```

Then install the plugin once per machine, from this GitHub repository:

```
claude plugin marketplace add coderivy-ai/bc-harness-py
claude plugin install bc-harness-py@coderivy
```

The repository is private: your GitHub account needs read access, and git must be signed in to GitHub, because Claude Code clones it with git. It installs the default branch, `main`. Restart Claude Code afterwards and type `/bc-harness-py:` to see the commands. `claude plugin list` shows the installed version. To get a newer version, run `claude plugin marketplace update coderivy`, then `claude plugin update bc-harness-py@coderivy`, and restart: the first command only refreshes the catalog, the second one updates the plugin.

The plugin is copied to `~/.claude/plugins/cache/coderivy/bc-harness-py/<version>/`, which is where `scripts/ralph.py` is (`/prepare` prints the exact ralph command for a project). Each version gets its own folder, so after an update a saved ralph command still points at the old one.

**Switching from the old marketplace name.** Up to 0.16.0 this marketplace was called `beer-and-code`, the same name as the original project's. If you installed the plugin then, or from a local folder (a copy of `beer-and-code-harness-python`), remove that install first, then add this repository:

```
claude plugin uninstall bc-harness-py@beer-and-code
claude plugin marketplace remove beer-and-code
claude plugin marketplace add coderivy-ai/bc-harness-py
claude plugin install bc-harness-py@coderivy
claude plugin marketplace list
```

If you also use the original harness, check first where `beer-and-code` comes from with `claude plugin marketplace list`. When it is `beerandcodeteam/beer-and-code-harness`, skip the second command: the two marketplaces can now stay side by side.

The last command should show `coderivy` coming from `coderivy-ai/bc-harness-py`, and `claude plugin list` should show version 0.17.0 or later. Restart Claude Code (or run `/reload-plugins`). Then take ralph's path from the new version folder, or run `/prepare` again: a saved ralph command still points at the old version.

To work on the plugin itself, clone this repository and add the marketplace from the clone instead (`claude plugin marketplace add "<path to the clone>"`): the plugin then loads from the folder, and edits take effect after `/reload-plugins`.

Commands are namespaced: `/bc-harness-py:init`, `/bc-harness-py:plan`, `/bc-harness-py:prepare`, etc. (abbreviated without the namespace throughout this document).

ralph runs in its own terminal, not inside Claude Code. `/prepare` (and `/plan`) print the command for your project: `scripts/ralph.py` from the installed plugin, run with the project's Python. It needs no git (`--no-git`) and runs natively on Windows.

`scripts/ralph.sh`, the original bash runner, is still included ([its section](#scriptsralphsh--execution-orchestrator)); it runs in the target project's repository.

**ralph.sh prerequisites:**

- Codex engine: `npm install -g @openai/codex` + `OPENAI_API_KEY`
- Claude engine: `npm install -g @anthropic-ai/claude-code` + `ANTHROPIC_API_KEY`
- Root of a git repository with a **clean** working tree

## Commands

### `/init` — init chain router

Shows the state of the `.spec/init/` artifacts (present / absent / stale) and **invokes the next command in the chain** (one hop per run — re-run `/init` to advance). Writes nothing itself; all authoring lives in the invoked `init:*` command.

The chain, in order:

| # | Artifact | Command | Inputs |
|---|---|---|---|
| 1 | `.spec/init/project-description.md` | `/init:project-description` | — (head of chain) |
| 2 | `.spec/init/user-stories.md` | `/init:user-stories` | project-description |
| 3 | `.spec/init/database-schema.md` | `/init:database-schema` | description + stories |
| 4 | `.spec/init/project-phases.md` | `/init:project-phases` | description + stories + schema |
| — | `.spec/init/design/` | manual (optional) | — |

Every generated artifact carries a **stamp** of its inputs on line 3 (`file@sha256:<12 chars>`). If an input changes later, `/init` detects it and reports the downstream artifact as *stale* — re-running the corresponding command is upsert-safe: it interviews only about the deltas and refreshes the stamp.

- **`/init:project-description`** — interviews the developer, discovers the stack, and produces a structured project description.
- **`/init:user-stories`** — derives structured, testable user stories from the description.
- **`/init:database-schema`** — derives a suggested database schema in DBML.
- **`/init:project-phases`** — plans the build into numbered, agent-ready phases with tasks, acceptance criteria, and feature tests. **This is ralph's default input.** Reads `.spec/init/design/` when present (screen/component refs).

#### The 12 production layers (Operational Profile)

A prototype is frontend plus backend; production also needs hosting, CI/CD, security, rate limiting, cache, scale, observability and recovery — the "invisible stack" where most of the work lives. The init chain carries all twelve as stable ids, so none is left to chance:

`L01 Frontend` · `L02 APIs & backend logic` · `L03 Database & storage` · `L04 Authentication & permissions` · `L05 Hosting & deploy` · `L06 CI/CD & versioning` · `L07 Security` · `L08 Rate limiting` · `L09 Cache & CDN` · `L10 Load balancing & scale` · `L11 Observability: logs & errors` · `L12 Availability & recovery`

| Command | Adds | Self-check |
|---|---|---|
| `/init:project-description` | an **Operational Profile**: deployment tier (`prototype` / `internal` / `public`, which proposes defaults), users, peak, availability, retention, compliance, and a decision per layer — `in` (with a target), `deferred` (with the trigger to revisit) or `n/a` (with the reason) | 12 rows, valid decisions, no blank reasons; rate limiting, scale and recovery quantified when `in`; Security never `n/a` |
| `/init:user-stories` | an **Operations & Quality** area (and an **Operator** persona when the system must be deployed, monitored or restored); stories tagged `**Layers:** L08, L07` | every `in` layer → ≥ 1 story |
| `/init:database-schema` | where each layer's data lives (a table, or a note such as "rate-limit counters in Redis") | — |
| `/init:project-phases` | an **operations foundation** early, **production readiness** late, and a final **system verification** phase that checks the assembled system (journeys across all parts, load test, restore drill, a review of all twelve layers); tasks tagged `**Layers:**` | every `in` layer → ≥ 1 task; the plan ends with the verification phase |

Since 0.10.0 every feature gets the same check:

| Command | Adds | Self-check |
|---|---|---|
| `/plan` | the layers the feature touches (a new endpoint → L07, L08, L11; new stored data → L03, L12), each decided at the AC checkpoint: from the Operational Profile when `/init` wrote one (an `in` layer gets a drafted AC from its target), otherwise asked — **in for this feature**, **not now** or **n/a**, with a reason. Layer ACs become requirements tagged `(L08)` in the SPEC, with a **Production Layers** table; the planner tags the tasks (`**Layers**:` in PLAN, `Camadas:` in PHASES) | every `in` layer → ≥ 1 tagged requirement and ≥ 1 task; the Operational Profile is never edited by `/plan` |

Design and rationale: [`docs/plans/production-layers.md`](docs/plans/production-layers.md).

### `/plan` — feature planning pipeline

```
/plan "<feature description or path to a description file>"
```

Produces, under `.spec/features/<slug>/`:

| Artifact | Content |
|---|---|
| `SPEC.md` | Formal specification in GEARS syntax, with RIGID/FLEXIBLE sections, AS IS / TO BE diagrams, and binary acceptance criteria |
| `PLAN.md` | Architecture-aware task decomposition with dependency phases, risks, and validation criteria |
| `PHASES.md` | The PLAN rendered in the format ralph executes (`ralph.py`, `ralph.sh`) |
| `openapi.yaml` / `service.proto` / `asyncapi.yaml` | Formal contracts, when the SPEC declares an API surface (conditional) |

Key characteristics:

- **No issue tracker** — the confirmed description + ACs are the source of truth. No Jira.
- **Complexity tier** (`light` / `standard` / `complete`) classified from objective signals (requirement count, multi-repo, contracts, messaging); adjusts SPEC depth, whether the clarifier is mandatory, and contract emission.
- **Human checkpoints** at every step: confirmation of the normalized input, SPEC approval, ambiguity resolution, decomposition sign-off.
- **Two-phase clarifier** — the agent analyzes the SPEC and returns prioritized questions; the router presents them to the developer and re-invokes the agent with the answers, which updates the SPEC in-place.
- **Architecture gate** — requires `AGENTS.md` / `docs/agents/` (or warns and flags `architecture_reference_status: missing`). The pipeline never plans silently without architecture context.
- **Never writes application code.** The close-out prints the execution handoff, with real paths — validate and dry-run the plan, then run ralph:

```bash
/bc-harness-py:prepare --plan .spec/features/<slug>/PHASES.md
.venv/Scripts/python.exe "$HOME/.claude/plugins/cache/coderivy/bc-harness-py/<version>/scripts/ralph.py" --step --input .spec/features/<slug>/PHASES.md
```

### `/ai-context` — canonical context tree

```
/ai-context [path] [+id] [-id] [--adopt | --overwrite]
```

Generates or refreshes 10 artifacts from the **implemented code** (never reads `.spec/`):

| Artifact | Content |
|---|---|
| `AGENTS.md` | 6 sections: commands, conventions, behavioral rules, setup, references, docs index |
| `CLAUDE.md` | ≤ 400-byte redirect to AGENTS.md |
| `docs/agents/project_overview.md` | Purpose, consumers, macro flow |
| `docs/agents/architecture.md` | Style, layout, layer responsibilities |
| `docs/agents/tech_stack.md` | Language, framework, runtime, test tooling |
| `docs/agents/coding_guidelines.md` | ≥ 3 observed patterns + enforcement |
| `docs/agents/domain_rules.md` | Business rules as implemented |
| `docs/agents/api_contracts.md` | Endpoints, payloads, message formats |
| `docs/agents/data_model.md` | Entities, storage, migrations |
| `docs/agents/dependencies.md` | External services, internal libs, shared infra |

Core rules:

- **Idempotent** — safe upsert; re-running updates only what drifted.
- **Documents reality (AS IS)** — code, manifests, CI, and configs are the only sources; never invents, never prescribes.
- **Ownership contract** — every generated file carries a banner on line 3. A file without the banner (hand-written) is never clobbered; `--adopt` folds its concrete rules into the generated tree and takes ownership.
- **Hand edits are never lost silently** (since 0.6.2) — the banner stamps a hash of the generated text (`sha256:<12 hex>`). A generated file edited by hand no longer matches it and is skipped (`skipped (edited)`) with a diff of the edits; re-run with `--adopt` to fold them in (facts the code confirms join the generated text; the rest is kept verbatim in a `<manual>` block; contradictions are reported) or `--overwrite` to discard them. Files generated by ≤ 0.6.1 carry no stamp: the first run skips them as `skipped (unstamped)` until you pick `--adopt` or `--overwrite` once.
- **`<manual>` blocks** — wrap your own notes in `<manual>` … `</manual>` (each tag alone on its line) anywhere in a generated file: they are kept verbatim, under the heading you wrote them under, in every mode, and are never used as evidence.
- **Preserves third-party blocks** — `<tag>...</tag>` regions written by other tools are re-appended verbatim at the end of the file on regeneration (all 10 files).
- `+id` / `-id` filters generate only a subset (e.g. `/ai-context +AGENTS +architecture`).

### `/prepare` — per-project harness (stage 2)

```
/prepare [path] [--check] [--plan <file>]
```

The documents from `/init`, `/plan` and `/ai-context` tell ralph *what* to build. `/prepare` builds what tells it *how to run in this repository* — the stage the process guide otherwise leaves to the developer:

| Step | What happens |
|---|---|
| Audit | `prepare-inspector` runs a 15-check catalog (read-only): conventions file, environment, install command, the exact gate-2 command, **test collection**, live-test risk, formatter drift, pre-commit, secrets exposure, side-effect surface, git state, test-runner, format hook, phase-plan headings, runners |
| Checkpoint | one question: which fix groups to apply — *Harness tooling*, *Environment block*, *Test scope*, *Create environment* — each showing exactly what it touches or runs |
| Write | `prepare-writer` writes `.claude/agents/test-runner.md`, `.claude/hooks/bc-format-edited.sh`, merges `.claude/settings.json`, writes the `<bc-harness-env>` block into `AGENTS.md`/`CLAUDE.md`, sets `testpaths` |
| Verify | hook parses and no-ops out of scope, settings valid, block present once, **collection clean**, **dry run** of the plan with `ralph.py --dry-run` |
| Verdict | `READY` / `READY WITH WARNINGS` / `NOT READY`, the manual actions left, and the exact ralph command to run next |

Core rules:

- **Never touches application code.** Formatter drift (e.g. files indented with spaces while the formatter is set to tabs) is reported as a manual, formatting-only commit — the edit hook formats only files under the source/test dirs, so a one-line change never becomes a whole-file diff.
- **Wires the project's own tools, never new ones.** No formatter configured → the hook formats nothing.
- **No side effects.** It never runs the test suite, scripts or application code; test collection and the dry run are the only executions besides the environment commands you approve. `--check` runs and writes nothing.
- **Plays well with `/ai-context`.** The `<bc-harness-env>` block is a foreign marker block: `/ai-context` re-appends it verbatim on regeneration.
- **Idempotent** — generated files carry a `Generated by /prepare` marker; hand-written ones are never overwritten; `.claude/settings.json` is merged, never replaced.

Typical order on an existing codebase: `/ai-context` → `/prepare` → `/plan "<feature>"` → `/prepare` again (validates and dry-runs the new `PHASES.md`) → ralph.

## `scripts/ralph.sh` — execution orchestrator

> The original Beer and Code runner, kept for parity and for projects that already use it. `/prepare` and `/plan` point to [`scripts/ralph.py`](#scriptsralphpy--the-runner-prepare-points-to), which runs the same plans without bash or git and has gained more checks since (gate 2b, the gate 2 baseline, the scope check, the appetite, cost reports). `ralph.sh` keeps the live panel (`ralph-watch.sh`). Both can run Codex (`ralph.py` since 0.17.0).

Reads a phase document, splits it on the `## Phase N: <title>` heading, and feeds each phase to a **fresh** Codex CLI or Claude Code session, with no human interaction from start to finish.

```bash
./scripts/ralph.sh [options] [path-to-file]
```

With no argument, the input resolves in this order: `.spec/init/project-phases.md` → `.spec/project-phases.md` (pre-init layout, with a warning). A feature `PHASES.md` is also valid input.

> **Autonomy and permissions note**: ralph is an unattended orchestrator by design. With the Claude engine, implementation sessions run with `--dangerously-skip-permissions` — the agent can edit files and run commands in the repository without prompting. Run it only in repositories you trust, ideally in a disposable branch or isolated environment (container/VM). Every phase lands as a separate commit, so `git revert`/`git reset` always gets you back. The verification session (gate 3) is restricted to read-only tools (`Read,Glob,Grep`).

### Invariants

1. Every phase **and** every fix cycle runs in a fresh session with a self-contained prompt. Sessions are never reused.
2. Zero questions — fully autonomous execution.
3. A phase is only "complete" when it passes the **4 mechanical gates**, never by the engine's exit code.
4. API usage limit → waits for the reset and re-runs the **same** phase, without consuming a fix cycle.
5. **One commit per completed phase** (`feat(phase-N): <title>`).

### The 4 gates

| Gate | Question | How it decides |
|---|---|---|
| 0 | Did the engine actually finish? | claude: `is_error` in the result JSON; codex: exit code |
| 1 | Did the session write code? | Tree signature before/after. **A signal, not a verdict** — an already-implemented phase makes the engine (correctly) write nothing; the signal feeds the fix-cycle cause |
| 2 | Does the test suite pass? | Run **by ralph itself**, outside the agent session — the agent cannot "fake green" |
| 3 | Is each task actually in the code? | Independent read-only verifier session that emits `TASK <n>: DONE/INCOMPLETE` per task. Runs on every phase by default (`RALPH_VERIFY=always`); on the claude engine it uses a cheap model (`sonnet`) |

Any red gate → **fix cycle**: a fresh session receives the full phase + the real failure cause (never a generic "tests failed"). Default: 3 cycles per phase.

Green gates with a clean tree → the phase was already implemented at HEAD: marked done, no commit.

### Test command detection (gate 2)

First rule that resolves wins: `--test-cmd` → `RALPH_TEST_CMD` → manifest detection (`.venv` → `.venv/bin/python -m pytest -q` → `npm test` → `pytest -q` → `go test ./...` → `cargo test`) → nothing resolved = gate 2 skipped with a loud warning (gate 3 holds the line alone).

Projects with a `.venv`: the suite runs with the **project's own interpreter**, never the global `pytest` on `PATH` — a wrong interpreter makes the gate lie in both directions. A venv without its dependencies installed aborts at preflight: every gate 2 would fail and burn fix cycles for nothing.

### Options and variables

| Option | Effect |
|---|---|
| `--engine codex\|claude` | Implementation engine (default: `codex`) |
| `--from N` | Starts at phase N (clears progress for phases ≥ N) |
| `--keep-going` | Continues after a phase fails (creates a `wip(phase-N)` commit; default: stop) |
| `--max-cycles N` | Fix cycles per phase (default: 3) |
| `--test-cmd "<cmd>"` | Project test command (gate 2) |
| `--no-verify` | Disables gate 3 |
| `--dashboard` | Live panel in the terminal (see below) |

| Variable | Effect |
|---|---|
| `RALPH_TEST_CMD` | Test command (gate 2) |
| `RALPH_VERIFY` | Gate 3: `always` (default) \| `auto` (saves tokens: only when gate 2's verdict isn't enough) \| `off` |
| `RALPH_VERIFY_MODEL` | Verifier model (claude default: `sonnet`) |
| `RALPH_MAX_CYCLES` | Fix cycles per phase (default: 3) |
| `RALPH_MAX_LIMIT_WAITS` | Consecutive usage-limit waits, per phase (default: 20) |
| `RALPH_LIMIT_WAIT_DEFAULT` | Fallback wait in seconds (default: 1800) |
| `RALPH_LIMIT_BUFFER` | Extra seconds after the reset (default: 60) |

During each session, ralph exports `RALPH_ENGINE`, `RALPH_PHASE_TITLE`, `RALPH_PHASE_NUM`, `RALPH_PHASE_TOTAL`, `RALPH_PHASE_ATTEMPT`, and `RALPH_PHASE_MAX_ATTEMPTS` — useful for notification hooks (e.g. n8n).

### State and progress

Internal work lives in `.phases/` (registered in `.git/info/exclude`, without touching the project's `.gitignore`): split phases, prompts, logs, manifest, and `.progress`. Progress survives across runs, but only for the **same input** (sha256 stamp) — a changed phase document resets progress.

Exit code: `0` = all phases green; `1` = some phase failed or aborted.

## `scripts/ralph-watch.sh` — live panel

ralph publishes run state to `.phases/state/` **always**, with or without `--dashboard`. `ralph-watch.sh` reads that state and draws the panel:

```bash
./scripts/ralph.sh --engine claude --dashboard   # panel in the same terminal
./scripts/ralph-watch.sh /path/to/repo           # panel from another terminal
```

```
┌─────────────────── PROGRESSO ───────────────────┐ ┌──────────────── TRABALHO ATUAL ─────────────────┐
│ Fases  1/2      [███████████░░░░░░░░░░░░]  50%  │ │ Fase:      2 · Interface observável             │
│ Tasks  1/2      [███████████░░░░░░░░░░░░]  50%  │ │ Ciclo:     1/3    Gate: G2                      │
└─────────────────────────────────────────────────┘ └─────────────────────────────────────────────────┘
┌──────┬────────────────────────────────────────────┬────────────────┬───────────┬─────────────────────┐
│ F2   │ Interface observável                       │ ▶ Em execução  │ 1         │ G0 ✓ G1 ✓ G2 ⋯ G3 · │
│ T1   │   ↳ renderizar títulos longos              │ ✓ Concluída    │ –         │ –                   │
│ T2   │   ↳ cobrir falhas de rede com retry        │ ▶ Em execução  │ –         │ –                   │
└──────┴────────────────────────────────────────────┴────────────────┴───────────┴─────────────────────┘
```

### Where per-task progress comes from

A phase is **one** agent session, so ralph could not know where the session is — unless the session says so. On the claude engine it does:

The session runs with `--output-format stream-json`, which emits events line by line **while** it works. ralph reads that stream and rewrites progress into `.phases/state/live.tsv`, from four sources, in this order of precedence:

1. **Text markers** (primary source). The prompt tells the agent to write, as a standalone line, `RALPH-TASK <n> START` before starting item *n* and `RALPH-TASK <n> DONE` once it is ready. It is plain text: it **depends on no tool at all** — which is what matters, because in a headless session (`claude -p`) task-list tools simply do not exist, even when the agent tries to load them via `ToolSearch`.
2. **The agent's task list**, when the session has one (`TaskCreate`/`TaskUpdate` or `TodoWrite`): its `in_progress`/`completed` transitions become progress.
3. **Observational fallback** — with no marker and no list, ralph infers from what the agent edits. A `/plan` plan declares `Arquivos:` on every item, and it is that match (edited path ↔ file declared by the task) that provides the granularity; without the declaration it falls back to the task's own text. On entering a task the earlier ones count as done — the agent works in order, and not every task has a file of its own.
4. **Sign of life**: as soon as the session opens, task 1 shows as running — never a whole phase frozen at "Pendente".

At the end of the phase, **gate 3 has the last word**: the verifier's `TASK <n>: DONE/INCOMPLETE` verdict overrides marker, list and inference alike. A task marked done but not in the code shows up as `! Incompleta`.

So: during the phase the panel shows the agent's intent; at the end of the phase it shows the verified truth.

On the **codex** engine there is no equivalent stream — granularity stays per phase, and tasks show as pending until gate 3's verdict.

### Large plans: pinned top, scrolling table

With dozens of tasks the table no longer fits on screen. The panel then keeps **the top pinned** (identification, bars, current work) and scrolls the phase/task table inside a window sized to the terminal — with a scrollbar on the right edge and a footer stating what fell outside:

```
  ▲ 23 above · ▼ 9 below · following the current phase · ↑↓ PgUp/PgDn scroll · f follows the phase
```

The running line — phase and task — is **highlighted end to end**, so it can be spotted at a glance in a full table.

By default the window **follows the current phase**: it shows the whole phase block when it fits, and centers the running task when it doesn't. The keys below take over at any time and also work under `--dashboard`, with the panel embedded in ralph:

| Key | Effect |
|---|---|
| `↑` `↓` or `k` `j` | Scrolls one line |
| `PgUp` `PgDn`, `b` or space | Scrolls one page |
| `Home`/`g` and `End`/`G` | First and last line |
| `f` | Goes back to following the current phase |
| `q` | Quits the panel (standalone mode only; does not stop ralph) |

| Watch option | Effect |
|---|---|
| `--once` | Draws one frame and exits (useful in scripts/CI); full dump, no clipping |
| `--interval N` | Seconds between frames (default: 1) |
| `--no-color` | Disables ANSI |
| `--color` | Forces ANSI even without a terminal (tests, files) |
| `RALPH_WATCH_COLS` | Pins the width, for terminals that don't report it |
| `RALPH_WATCH_LINES` | Pins the height; with `--once` it also enables the scrolling window |

With `--dashboard`, ralph's log lines go to `.phases/logs/ralph.log` (the panel owns the screen) and the final report prints to the terminal on exit. Without `ralph-watch.sh` next to `ralph.sh`, `--dashboard` warns and falls back to log mode — `ralph.sh` stays copyable on its own into another repository.


### Input format contract

Validated at preflight:

- ≥ 1 heading `## Phase N: <title>`
- No `## Phase ...` heading outside that format (a malformed heading silently disappears from the run — preflight aborts before burning tokens)
- Sub-phases as `### Phase N.M:` (do not become their own session)
- Any other `## ` heading ends the previous phase's capture

## `scripts/ralph.py` — the runner `/prepare` points to

The Python runner: the same plans, phases and gates 0–3 as `ralph.sh`, git optional, native on Windows, run from the installed plugin with the line `/prepare` prints. The notes below describe what each version added.

**Live progress (0.5.0).** Since 0.5.0, `ralph.py` shows where a phase is while it runs, instead of staying silent until the session ends. It uses the same progress protocol as `ralph.sh`: the session runs with `--output-format stream-json`, and the prompt tells the agent to write `RALPH-TASK <n> START` before item *n* and `RALPH-TASK <n> DONE` once its code and tests are ready. ralph prints a line for each, with the item's title taken from the plan:

```
[12:41:44]   session started — the agent reads the conventions and sources first
[12:45:21]   ▶ Starting task 1/7: Vendor the normalizer, tokenizer and stopwords  (+3m 37s)
[12:46:29]     tests: 6 passed in 1.37s
[12:46:31]   ✔ Finished task 1/7: Vendor the normalizer, tokenizer and stopwords  (took 1m 10s, 6 edits)
```

- A START with no DONE before the next one is closed as `no DONE marker`; items the agent never announced are reported as such, never merged silently.
- On a retry the agent writes `RALPH-FIX: <what>` before each fix.
- Test runs (the test-runner subagent, or `pytest` in a shell) print their pass/fail summary.
- `--progress tasks` (default) · `tools` (also every edit and command) · `off`.
- `.phases/logs/<phase>.log` keeps the progress lines and the agent's final reply — what discovered-work collection, usage-limit detection and the retry prompt read. The raw event stream goes to `<phase>.jsonl` beside it.

Fixed in 0.6.4:

- **A fix cycle knows its phase.** Each retry is a fresh session, so its prompt is now the full phase prompt (conventions, task protocol, the phase itself) under a header with the real failure — it used to carry only the failure output.
- **A phase ends at the next `## ` heading**, as in `ralph.sh` and the `/plan` contract: a trailing `## Open Questions` and its `- [ ]` items no longer leak into the last phase. Headings inside fenced code blocks stay part of the phase.
- **Progress belongs to one plan.** `.phases/.progress` keeps `ralph.sh`'s format, but `.phases/.progress-plan` records whose it is; switching plans sets it aside (`.progress@<key>`) and restores it when you come back, so "Phase 1: Setup" in a feature plan is no longer skipped because the init plan finished its own. Edits ralph makes to the plan mid-run (cuts, re-bets, no-gos) keep the progress.
- **Gate 0 reads the session's `result` event**, as `ralph.sh` does: exit code 0 with an error result, or a session that ends without one, now fails the gate.

Fixed in 0.6.5:

- **`--test-cmd` is parsed like a shell** (quotes group words; Windows backslashes survive) and the program is resolved through PATH/PATHEXT, so `--test-cmd "npm test"` works on Windows.
- **A missing test runner stops the run before phase 1**: when the detected command is `<python> -m pytest` and pytest is not installed in that interpreter, ralph says so and exits 1 instead of failing every gate 2.
- **Engine timeout** — a session that runs past `--engine-timeout` minutes (default 120; `RALPH_ENGINE_TIMEOUT` in seconds) is killed with its whole process tree and fails gate 0. **Ctrl+C** kills the session too, records the time spent in the appetite ledger, and exits 130 with the phase pending.
- **A mid-run re-split keeps the logs and prompts** of finished phases (it used to wipe `.phases/`).
- **Files the test run writes** (`.coverage`, a sqlite file) no longer count as work the agent did: a session that changed nothing and still has `- [ ]` tasks is refused even when the suite leaves files behind.
- **No empty commits** — an already-implemented phase is marked done without a `feat:` commit.

Gate 3 in `ralph.py` (since 0.7.0) — an independent verifier session reads the code and gives each `- [ ]`/`- [x]` task a `TASK <n>: DONE|INCOMPLETE` verdict; any INCOMPLETE or missing verdict starts a fix cycle carrying the verifier's reasons.

| Option | Effect |
|---|---|
| `--verify auto` (default) | skips the verifier only for a first attempt that wrote code and passed a real suite; runs it when the session wrote nothing, on every fix cycle, and when there is no test command |
| `--verify always` / `off`, `--no-verify` | every attempt / never (`RALPH_VERIFY`) |
| `--verify-model` | verifier model, default `sonnet` (`RALPH_VERIFY_MODEL`) |
| `--verify-access shell` (default) | Read, Glob, Grep plus a pre-approved Bash/PowerShell for quick checks such as one test — no permission prompts; told, not forced, to change nothing (`RALPH_VERIFY_ACCESS`) |
| `--verify-access read-only` | the session has only Read, Glob and Grep — it cannot change anything |

Fixed in 0.7.1: with git, `ralph.py` registers `/.phases/` in `.git/info/exclude` (as `ralph.sh` does, never touching the project's `.gitignore`), so its per-phase commits no longer include its own working files; a `.phases/` already committed by an earlier run is reported with the `git rm -r --cached .phases` that untracks it.

Fixed in 0.7.2:

- **Gate 3 remembers failures.** A phase that failed in an earlier run is recorded in `.phases/.failed`; on its next run the verifier checks it even when `--verify auto` would skip a clean first attempt (the case where a phase first stopped for a manual step, then was implemented). The record is cleared once the phase passes.
- **Discovered work stays with its plan.** Each item in `.phases/discovered.md` records its plan (`· plan <path>`). Only that plan's no-gos are copied into it, and only its open items are asked about; another plan's items are kept untouched. Items written before 0.7.2 carry no plan: they are still asked about while open, but no longer copied into any plan.

Fixed in 0.7.3: a test run's progress line, and the gate 2 result the verifier is told, now show the runner's real summary — the line with a duration, such as `1247 passed, 3 skipped in 186.6s` — instead of the last count mentioned anywhere in the output (an agent's sentence about "the 3 skipped" used to win). Only a failed or error count above 0 turns the line red.

Fixed in 0.7.4: when [c]hoose writes a solution into the plan, the editing session may no longer touch the `<!-- appetite -->`, `<!-- appetite-override -->` or `<!-- no-go -->` lines. If it changes them anyway (for example raising `phases=4` to `phases=5` after adding a phase), ralph puts the original lines back and warns, so a re-bet is always yours and is recorded with its reason. The final report now re-reads the budget after a plan change, and when the plan is over it, says that the next run stops at the appetite check.

New in 0.7.5 — cost and tokens. Every Claude Code session ends with a `result` event that reports its cost (`total_cost_usd`, at API prices; on a subscription it is what the same work would cost through the API) and its token usage. `ralph.py` now uses that report, which it used to throw away:

```
[19:33:54]   engine finished (+6m 52s, 27 edits, $1.47)
[19:37:08] Phase 5: Contagem AC 8 … — COMPLETE (10m 8s, $1.47)
[19:37:09] Cost: $1.47 at API prices · tokens 1.4M in (1.3M from cache) · 25k out · $6.12 on this plan so far
```

- **Per session:** the `engine finished` line shows the session's cost.
- **Per phase:** the COMPLETE, FAILED and STOPPED lines show what the phase cost, counting every attempt and the gate 3 verifier.
- **Per run:** the final report shows the run's cost and tokens, and the plan's total so far.
- **Kept across runs:** the appetite ledger (`.phases/appetite.json`) stores each phase's `cost_usd` and `tokens` (`input`, `cache_write`, `cache_read`, `output`) next to its agent time.
- **`[c]hoose` sessions** now run with `--output-format json`, so their cost counts in the run's total too.

A session that reports no usage shows no cost, and nothing else changes. The appetite stays in phases and agent-minutes; cost is reported, not budgeted.

New in 0.7.6 — scope check, a warning gate. After each phase, passed or failed, `ralph.py` compares the files the phase's sessions changed with two lists:

- **Protected files**, which no phase should touch: `.env` and `.env.*` (but not `.env.example`, `.sample`, `.template`, `.dist`), `.claude/`, `.codex/`, `.agents/`, `.spec/` (except the plan being run), `CLAUDE.md` and `AGENTS.md`. Add your own with a line in the plan, outside the phases: `<!-- protected: migrations/ alembic.ini -->`; `<!-- protected: none -->` drops the defaults. A phase that names a protected path itself (the file, or a folder holding it) may change it.
- **The areas the phase names**: the backticked paths on its `Files:` / `Arquivos:` / `Tests:` / `Testes:` / `Areas:` lines. `/plan`'s PHASES.md already has them per task; in an `/init` plan add `` · **Areas:** `src/pkg/search/`, `tests/search/` `` to a phase's Goal line. A named file opens its folder (siblings and tests next to it are in scope); a path ending in `/` is a folder; a file at the root opens only itself. A phase that names no areas is checked for protected files only.

```
[10:12:40]   scope check: WARNING — 2 file(s) this phase was not expected to change:
    ! .env  (protected)
    ! docs/notes.md  (outside the areas the phase names)
[10:12:40]   areas the phase names: src/app/main.py, tests/test_main.py
[10:12:40]   a warning, not a failure: review these changes before the next phase
```

The warning never fails a phase: gates 0–3 still decide. It is appended to the phase log (handy when Claude Desktop reads the logs) and repeated in the final report. The prompt's new `## Scope` section tells the session the same areas and protected files, and asks it to say why when it has to work outside them. `--scope-check off` (or `RALPH_SCOPE_CHECK=off`) turns it off.

New in 0.7.7 — `--strict-mcp`, off by default. Implementation sessions (and `[c]hoose` sessions) normally load every MCP server you have configured, in your user settings, your plugins and the project, so an agent building a phase can also reach GitHub, a docs site or a database through them. `--strict-mcp` runs those sessions with Claude Code's `--strict-mcp-config`, so they load no MCP server; add `--mcp-config FILE` (repeatable, implies `--strict-mcp`) to allow only the servers in that file, for example the project's `.mcp.json`. `RALPH_STRICT_MCP=1` does the same as `--strict-mcp`. The run's first lines say which applies:

```
[10:02:11] MCP: strict — implementation sessions load only the servers in .mcp.json
```

A `--mcp-config` file that does not exist stops the run before any session. The gate 3 verifier has always run strict, whatever this option says. Skills, subagents and hooks are not affected.

New in 0.7.8 — `--model`. `--model opus` (or `sonnet`, or a full model id; `RALPH_MODEL` does the same) picks the model of the implementation sessions, their fix cycles and the `[c]hoose` sessions. Without it they use Claude Code's default, as before. The gate 3 verifier keeps its own `--verify-model` (default `sonnet`), so you can, for example, build on Opus and verify on Sonnet. The run's first lines name both:

```
[10:02:11] Model: opus (implementation) · sonnet (gate 3 verifier)
```

The phase's cost line (0.7.5) shows what the choice costs. An empty `RALPH_VERIFY_MODEL` now falls back to `sonnet` instead of passing an empty model.

New in 0.8.0 — session summary. `python ralph.py --summary` reads the event streams of the latest run (`.phases/logs/*.jsonl`) and prints what each session did, phase by phase; `--summary 3` does just phase 3. It runs no session and needs no git. The same text goes to `.phases/summary.md`, so a Claude Desktop session following along can read one file instead of the raw logs.

```
## Phase 5: Contagem AC 8 a partir dos atributos do produto

1 implementation and 0 verifier session(s) · 6m 51s · $1.47 · tokens 1.4M in (1.3M from cache) · 25k out

### Implementation session 1 · success · 6m 51s · 46 turns · $1.47

- Tasks: 1 started, 1 done
- Tools: 47 calls (27 Edit, 7 PowerShell, 6 Read, 5 Grep, 2 Agent); 27 edits, 7 shell commands
- Files edited (4): `examples/age_manual_steps.py`, `docs/verification.md`, …
- Test runs: 2 (0 red); last: 1309 passed, 3 skipped, 11 deselected in 192.30s from `test-runner subagent`
- Final reply: RALPH-TASK 1 DONE T11 is done. …
```

For each session: its outcome (`success` or the error), time, turns and cost; the tools it used; the files it edited; its test runs and the last result; the shell commands that failed; its RALPH-TASK, RALPH-FIX and RALPH-DISCOVERED lines; and the start of its final reply. A verifier session shows its verdicts (`TASK 2: INCOMPLETE — b.txt is empty`) and is labelled with the attempt it checked.

The `.jsonl` used to be overwritten by every attempt, so a fix cycle erased the session before it. Each session now appends to it after a `{"type": "ralph_session", ...}` line, so all attempts are kept. The logs cover the latest run only: ralph clears `.phases/logs/` when a run starts, so with `--step` run the summary before the next step. The final report reminds you of the command.

New in 0.9.0 — gate 2b, named tests. A green suite cannot show that a test the plan asked for was never written: a test that does not exist cannot fail. So after gate 2 passes, `ralph.py` checks that every test the phase names for a pending `- [ ]` task exists:

- **Names:** each `test_…` on a task's `Feature tests:` / `Tests:` / `Testes:` line and the lines indented under it. In Python it looks for `def test_…(` in the project's test files; in other languages, for the name as a word.
- **Files:** each named test file, such as `/plan`'s `tests/test_x.py::test_name`, must exist.

```
[11:20:04]   gate 2b FAILED — 1 of 5 test(s) the plan names do not exist:
    - test `test_version_listed` (task 1: Reject a duplicate version)
```

`--test-names fix` (the default) turns a miss into a fix cycle: the next attempt's prompt lists the missing tests and asks the agent to write them under exactly those names, or to rename a test that exists under another name. If they are still missing after the retries, the phase fails and stays pending, as with a red suite. `--test-names warn` reports the miss (also in the phase log and the final report) and goes on to gate 3; `off` skips the check. `RALPH_TEST_NAMES` does the same. The phase prompt now asks the agent to name every test exactly as the phase lists it, and `/init:project-phases` writes test names in backticks.

The check is by exact name: it proves a test exists, not that it asserts the right thing; that stays with gate 3 and your review. Tasks already marked `[x]` and cut tasks `[-]` are not checked.

New in 0.9.1 — installation and documentation; ralph.py is unchanged. The plugin is installed from this GitHub repository (`claude plugin marketplace add coderivy-ai/bc-harness-py`), and the Installation section above now says so, with how to install Claude Code first and where `ralph.py` is after the install. The meta-harness tutorial (`docs/meta-harness-Tutorial.docx`, chapter 3) has the same steps. The version number changed so that `claude plugin list` tells an install from the repository apart from an older local copy.

New in 0.10.0 — `/plan` checks every feature against the 12 production layers. Until now only `/init` asked about them, once for the whole project; a feature planned later could add a public endpoint without anyone deciding on its rate limiting or logging. Now `/plan` lists the layers the feature touches and decides each one at the acceptance-criteria checkpoint, in the same question batch as the ACs and the appetite:

- **With an Operational Profile** (a project started with `/init`): the profile decides. An `in` layer gets a drafted AC from the profile's target, for example "the new endpoint returns 429 with `Retry-After` past 200 requests per minute per key"; a `deferred` or `n/a` layer shows the profile's reason.
- **Without one** (existing code prepared with `/ai-context` and `/prepare`): `/plan` asks, per touched layer: in for this feature, not now, or n/a, with a reason.

Each layer kept `in` becomes a SPEC requirement tagged with its id (`RNF-02 (L08)`), listed in a **Production Layers** table, and at least one task carrying `**Layers**:` (PLAN) and `Camadas:` (PHASES); the router checks both on disk. The clarifier flags a requirement that touches a layer the table leaves out. `/plan` never edits the project's Operational Profile: a different decision for one feature is recorded for that feature only.

Fixed in 0.10.1: `/plan` ended by printing `./ralph.sh …` and `python scripts/ralph.py …`, and neither exists in a project: ralph lives in the installed plugin. It now prints the two real next steps — `/bc-harness-py:prepare --plan <PHASES.md>`, then the ralph command with the project's Python and the absolute path of `ralph.py` in the installed plugin (the newest cached version). `/prepare` now also takes `ralph.py` from the installed plugin first: a copy inside the project does not update with the plugin, so it is only a last resort, with a warning, and `/prepare` points it out so you can delete it.

Fixed in 0.10.2: the ralph command `/plan` and `/prepare` print is now one portable line — forward slashes, the plugin path through `$HOME`, the project's Python as a relative path: `.venv/Scripts/python.exe "$HOME/.claude/plugins/cache/coderivy/bc-harness-py/<version>/scripts/ralph.py" --step --input <PHASES.md>`. It runs unchanged in Git Bash, bash, zsh and PowerShell (0.10.1 printed Windows backslash paths, which Git Bash cannot run).

New in 0.11.0 — gate 2 baseline. A test that already fails before a phase is not that phase's fault, but gate 2 used to fail the phase anyway and start fix cycles that rewrote unrelated tests inside the feature's commit. Now, before the first phase of a run, `ralph.py` runs the suite once and records which tests already fail:

```
[20:06:53] Gate 2 baseline: 2 test(s) already fail before phase 1. A phase fails only
[20:06:53] on new failures; these are reported, not fixed (fix them in a change of their own):
    - tests/examples/test_age_manual_steps.py::test_pending_table_matches_section_15
    ...
[20:17:51]   gate 2 PASSED — red only on 2 test(s) that already failed before this run (baseline); no new failures
```

- **Only new failures fail a phase.** The fix cycle's prompt lists the new ones to fix, and the old ones as not part of the phase: leave them as they are, never edit them to make the suite pass.
- **Fixed tests drop out.** A phase that fixes an old failure is reported (`N test(s) that failed before this run now pass`), and the baseline shrinks; the final report lists the tests still failing.
- **Reused across `--step` runs.** The baseline is kept in `.phases/baseline.json` with a fingerprint of git HEAD and `git status`; a later run reuses it while nothing changed outside ralph (without git, it is taken again each run).
- **Only what can be named.** It reads pytest's `FAILED` / `ERROR` summary lines and checks they add up to the summary's counts. When ralph cannot name every failing test (another runner, a crash), there is no baseline and any red suite fails a phase, as before, with a warning.
- `--baseline off` (or `RALPH_BASELINE=off`) turns it off.

Fixed in 0.11.1, from the first real `--step` run with the baseline:
- **The next command exists.** The final report printed `python ralph.py --step` and `python ralph.py --summary`, but no project has a `ralph.py`. It now prints the command that runs the same `ralph.py`, in the portable form `/plan` prints: `.venv/Scripts/python.exe "$HOME/.claude/plugins/cache/coderivy/bc-harness-py/<version>/scripts/ralph.py" --step --input <PHASES.md>`.
- **A saved log keeps the baseline.** The fingerprint is now the tracked contents plus `git status`, leaving out `.spec/` and `.phases/`. Saving a phase log under `.spec/logs/`, or committing it, no longer makes the next `--step` run the whole suite again; a change to code still does.
- **A phase commit holds only that phase's files.** Files that were already changed or untracked before the phase started — a saved log, your own edits — stay out of its commit and are listed (`Left out of the commit — changed before this phase started`). A file you had edited that the phase edits too goes in whole.

Fixed in 0.11.2: when the agent runs the test suite as a background task, Claude Code resumes the session once it ends, and the session reports a second `result`. Its cost is the running total, but its tokens cover only the resumed part, so the report showed a fraction of the real count (170k tokens in for a $2.87 phase that used 4.7M). ralph now adds the tokens up and keeps the larger cost; `--summary` also adds the time and turns. The resume prints `session resumed — a background task the agent started has finished` instead of a second `session started`.

New in 0.12.0 — cost cap. The appetite can cap what a plan costs, in dollars or tokens:

- **In the plan:** `<!-- appetite: phases=4 agent-minutes=120 cost-usd=15 -->`, or `tokens=20M` for a token cap. A re-bet can change it.
- **For one run:** `--appetite-cost 15` (or `$15`) caps dollars at API prices; `--appetite-cost 20M` (or `800k`) caps tokens. `--appetite-cost-unit usd|tokens` names the unit explicitly. The command line wins over the plan.
- **Tokens count everything:** input, cache writes, cache reads and output — the same total the report shows.
- **How it stops:** like the other appetite signals, before each phase. If the plan has already spent more than the cap, or the projection (spent + the average of the finished phases x the phases left) is above it, ralph asks you to hammer the scope, re-bet or stop (`--on-budget stop` stops with exit code 3). A phase that is already running is never cut off.
- **Re-bet and continue:** at a terminal, `[r]e-bet` asks for the new cap, showing what was spent and projected (`New cost cap [$15.00; spent $9.65, projected $18.40]:`), records it in the plan with your reason, and the run goes on. A plan capped by cost alone is asked for the cost alone. A re-bet also replaces `--appetite-cost` (or `--appetite-minutes` / `--appetite-phases`) for the rest of that run, so the same question does not come back.
- **Without a cap** nothing is capped. Either way, every phase now ends with what it cost and what the plan has cost so far, always in both units:

```
[22:47:25]   cost: this phase $2.87 · tokens 4.7M in (4.6M from cache) · 36k out
[22:47:25]   cost: plan so far $9.65 · tokens 15.2M in (14.9M from cache) · 120k out · cap $15.00, $5.35 left
```

New in 0.13.0 — `--scope-check deny`. The scope check (0.7.6) warns after a phase; with `--scope-check deny` (or `RALPH_SCOPE_CHECK=deny`) ralph also **blocks** the agent's edits of protected files while the phase runs. Off by default: `warn`, as before.

- **What is blocked:** Edit, Write, MultiEdit and NotebookEdit of a protected file the phase does not name — the same list the warning uses: `.env`, `.env.*` (templates such as `.env.example` excepted), `.claude/`, `.codex/`, `.agents/`, `.spec/` (the plan itself excepted), `CLAUDE.md`, `AGENTS.md`, plus the plan's `<!-- protected: ... -->` lines. A phase that names the path on its Files / Areas lines may change it.
- **How:** each implementation session, fix cycles included, starts with `--settings .phases/protect-settings.json`, a PreToolUse hook that runs `ralph.py --protect-hook`. Claude Code starts it directly, without a shell, so Windows needs no Git Bash for it. Hooks run under `--dangerously-skip-permissions` too.
- **What the agent sees:** the reason (`.env` is a protected file … so the edit was blocked); it goes on in the same session. After the phase ralph lists what it blocked (`scope check: blocked 2 edit(s) of protected files`), also in the phase log.
- **Not covered:** shell commands — a `Bash` redirect can still write a protected file, and the warning after the phase still lists it. The verifier (it cannot edit) and the `[c]hoose` sessions (they edit the plan and its spec by design) get no hook. For limits the agent cannot get around, run ralph in a sandbox or container.

New in 0.17.0 — Codex. The plugin also installs in Codex, and `ralph.py --engine codex` (or `RALPH_ENGINE=codex`) runs the phases with the Codex CLI; see [Codex compatibility](#codex-compatibility). Claude Code stays the default, and its commands, agents and hook are unchanged. The eight skills in `skills/` are for Codex only and are hidden in Claude Code. One small change reaches every run: `.codex/` and `.agents/` are now protected files.

Changed in 0.16.1 — authorship and marketplace name; `ralph.py` is unchanged. The marketplace is now called `coderivy` (it was `beer-and-code`, the name of the original project's marketplace, so the two could not be installed together): install with `bc-harness-py@coderivy`, and see [Installation](#installation) to switch. The manifests name Coder Ivy as the author, with this repository as the contact, and the README and LICENSE state that this is an independent port of Beer and Code's harness. The plugin's cache folder changes with the name, so take the ralph command again from `/prepare`. The update instructions were wrong and are fixed: a newer version needs `claude plugin marketplace update coderivy` **and** `claude plugin update bc-harness-py@coderivy`.

New in 0.16.0 — better plans. Adapted from the brainstorming and writing-plans skills of [superpowers](https://github.com/obra/superpowers) (MIT, Jesse Vincent).

- **Approaches.** `/plan`'s first checkpoint now also shows 2–3 ways to build the feature, each with its trade-off, and recommends one; you pick. It drafts **goals**, **non-goals** (what the feature deliberately does not do) and **anti-goals** (what the solution must not become) for you to confirm. SPEC.md records them in `## Approaches` (chosen and rejected, with why) and `## Goals and non-goals`.
- **Non-goals become no-gos.** Each non-goal is a `<!-- no-go: … -->` line in PHASES.md, so ralph tells every session never to build it, and gate 4's reviewer flags an implementation of one.
- **Interfaces.** Every task of a standard or complete plan — and of `/init:project-phases` when it creates or uses code another task relies on — has an `Interfaces:` line: what it **Consumes** and **Produces**, with exact signatures. A later phase runs in a fresh session; this is how it knows exactly what an earlier one built. ralph's prompt makes the line binding (match it, or report a `RALPH-RULING`), and gate 3 marks a task incomplete when the code lacks a signature it Produces.
- **Global Constraints and Review Focus.** PLAN.md has both sections, and PHASES.md carries them above Phase 1: the rules every task obeys (the anti-goals, cross-cutting requirements and architecture rules), and the 2–5 failure modes most likely to bite that the tests do not cover. ralph reads them from the plan's header: the constraints go to every implementation session, and constraints, review focus and no-gos go to gate 4's reviewer — which makes the review specific to the project.
- **Planner self-review.** Before writing, the planner checks spec coverage (every requirement has a task), consistency (every Consumes matches an earlier Produces or verified code), non-goals, proportion (signatures, not code: a plan longer than its code is a transcript) and placeholders, and reports what it fixed. `/plan` checks the new sections and the Interfaces lines on disk.

New in 0.15.0 — gate 4, a code review of every phase. Adapted from the task reviewer and the receiving-code-review rules of [superpowers](https://github.com/obra/superpowers) (MIT, Jesse Vincent).

- **Gate 4.** After gates 2, 2b and 3 pass, a reviewer session reads `.phases/review/<phase>.diff` — the files the phase changed and, with git, their diff (files new to git shown whole) — plus the phase text and the agent's rulings, and judges the quality of the change: correctness the tests miss, swallowed errors, tests that assert nothing, duplication, over-building, security, the project's conventions. It reports one line per finding, `REVIEW: CRITICAL|IMPORTANT|MINOR <file:line> — <what> — <why>`, and a `REVIEW-VERDICT: APPROVED|NEEDS-FIXES`. It has the verifier's tools and access (`--verify-access`) and its own model, `--review-model` (default `sonnet`). A reviewer that gives no verdict is retried once; after that the phase goes on without a review. A phase that changed no files is not reviewed.
- **`--review warn|fix|off`** (or `RALPH_REVIEW`). `warn`, the default, reports the findings and never fails a phase. `fix` sends the critical and important findings to one fix cycle — it uses one of the phase's three attempts — whose prompt says to verify each finding first, fix the right ones and rebut a wrong one with a `RALPH-RULING`; that cycle goes through gates 2–3 again and gets one re-review, and whatever is still open is reported, never looped again. Minor findings only go to the report. `off` skips the gate.
- **Where findings go.** Live, after the gate; in `.phases/reviews.md` (phase, plan, date; kept across runs); and in the final report under "Review findings". The review's cost counts in the phase's cost and the appetite. `--summary` shows each reviewer session and its findings.
- **`--final-review`** (or `RALPH_FINAL_REVIEW=1`, needs git). When a run finishes the plan's last pending phase, one more review reads the whole branch since `main`/`master` (`.phases/review/branch.diff`: commits, stat, diff) for what no phase review could see — drift between phases, duplication, gaps — and lists what it declined to judge for lack of evidence. Its findings are only reported: nothing is fixed automatically.

New in 0.14.0 — a decision trail, fix cycles that remember, and a branch guard. Ideas adapted from [superpowers](https://github.com/obra/superpowers) (MIT, Jesse Vincent); the analysis is in `docs/plans/superpowers-comparison.md`.

- **Rulings.** When the agent departs from the phase text (another name, signature, value or approach) or settles something the plan leaves open, it writes `RALPH-RULING: <decided> — <why> — <cost if wrong>` and keeps going. ralph shows each one live (`ruling: …`), keeps them all in `.phases/rulings.md` (phase, plan, date; kept across runs) and lists this run's in the final report under "Rulings the agent made". A trail, never a gate. `--summary` shows them per session.
- **Fix cycles remember.** Each fix cycle's prompt now lists every earlier attempt of the phase — the gate it failed at, its `RALPH-FIX` and `RALPH-RULING` lines — and says not to repeat a fix that already failed. It also asks for the root cause first: reproduce with the failing test, name the cause, one change at a time, fix the code rather than the test.
- **`--fix-model MODEL`** (or `RALPH_FIX_MODEL`): the model of a phase's **last** attempt (its second fix cycle), e.g. `--model sonnet --fix-model opus`. The earlier attempts keep `--model`. Unset: every attempt uses `--model`, as before. The run's first line names it: `Model: sonnet (implementation) · opus (last fix attempt) · sonnet (gate 3 verifier)`.
- **Branch guard.** ralph commits every phase on the checked-out branch, so on `main` or `master` it now stops before phase 1 and prints the `git switch -c <feature-name>` to run first. `--allow-main` (or `RALPH_ALLOW_MAIN=1`) runs anyway; a `--dry-run` only warns; `--no-git` makes no commits and is not guarded.
- **Tests first.** The phase prompt asks for each item's listed tests to be written and run before the code: a test that passes before the code exists tests nothing.

The verifier is told gate 2's result, since it cannot run the suite; a verifier that crashes or gives no verdicts is retried once before the gate fails; its time counts against the appetite. Logs: `.phases/logs/<phase>.verify-<n>.log`.

## Appetite — an optional budget (`scripts/ralph.py`)

Borrowed from Basecamp's [Shape Up](https://basecamp.com/shapeup): fix the time, let the scope vary. A plan may declare how much it is worth, and when the work outgrows that, **the developer — never the loop — decides what gives**. The budget is **optional**: with no line, or with `<!-- appetite: none -->`, everything runs exactly as before.

One line, outside every phase (`/plan` and `/init:project-phases` ask for it and write it — `none` is a valid answer):

```markdown
<!-- appetite: phases=10 agent-minutes=120 -->
```

`ralph.py` checks three signals before every phase:

| Signal | Fires when |
|---|---|
| plan growth | the plan has more **active** phases than `phases=` (a phase whose every task is cut doesn't count) |
| time burn | agent-minutes spent, or projected (spent + average per finished phase × phases left), exceed `agent-minutes=` — only engine time counts, fix cycles included, usage-limit waits excluded (ledger: `.phases/appetite.json`) |
| discovered work | a session put `RALPH-DISCOVERED: <what>` in its final reply — work needed but outside its phase (list: `.phases/discovered.md`) |

Then it asks:

| Choice | Effect |
|---|---|
| hammer the scope | pick tasks to cut; they become `- [-]` in the plan (neither pending nor done; agents are told to skip them) |
| re-bet | new values + a mandatory reason, appended as `<!-- appetite-override: phases=12 reason="..." date=... -->` |
| no-go *(discovered work)* | recorded as `<!-- no-go: ... -->` and sent with every later prompt, so it isn't rediscovered |
| planned *(discovered work)* | you already added it to the plan (via `/init` or `/plan`) |
| choose *(discovered work, since 0.6.0)* | a read-only Claude session proposes 2–4 solutions (`plan` or `no-go`); pick one or type your own. A `plan` solution is written into a pending phase by a second session that edits only the plan and spec files; the item becomes `[planned]` only if the plan really changed, and the phases are re-split so the next prompt carries the new task |
| stop | circuit breaker: the remaining phases stay pending |

Without a terminal to ask (background runs, pipes), or with `--on-budget stop`, ralph stops with **exit code 3** and prints what to edit; `--yes` never answers this question. `--on-budget ignore` reports and continues. `--appetite-phases N` / `--appetite-minutes M` override the plan for one run.

At planning time the same rule holds: `/plan` and `/init:project-phases` never append a phase past `phases=` — they ask you to hammer the scope, record a no-go, split the feature, or re-bet.

## Agents

Commands are **thin routers** — all template knowledge lives in the agents:

| Agent | Pipeline | Role |
|---|---|---|
| `specifier` | `/plan` §5 | Confirmed description + ACs → formal SPEC.md (GEARS, RIGID/FLEXIBLE) |
| `clarifier` | `/plan` §6 | Adversarial requirements QA: finds ambiguities, resolves them with the developer's answers |
| `planner` | `/plan` §7 | SPEC → PLAN.md + PHASES.md + contracts; read-only over the code |
| `ai-context-inspector` | `/ai-context` §3 | Read-only repo sweep → structured digest |
| `ai-context-core` | `/ai-context` §4 | Digest → `AGENTS.md` + `CLAUDE.md` |
| `ai-context-docs` | `/ai-context` §4 | Digest → the 8 `docs/agents/*.md` files |
| `prepare-inspector` | `/prepare` §3 | Read-only readiness audit (15 checks) → digest with one fix per finding |
| `prepare-writer` | `/prepare` §6 | Digest + approved groups → test-runner, format hook, settings merge, `<bc-harness-env>` block, `testpaths` |

The two `/ai-context` writers run in parallel (disjoint files, read-only digest).

## Repository structure

```
.claude-plugin/plugin.json     plugin manifest
commands/
  init.md                      /init (diagnostic router)
  init/                        /init:project-description, user-stories,
                               database-schema, project-phases
  plan.md                      /plan (planning pipeline router)
  ai-context.md                /ai-context (context tree router)
  prepare.md                   /prepare (per-project harness router)
agents/                        specifier, clarifier, planner,
                               ai-context-{inspector,core,docs},
                               prepare-{inspector,writer}
scripts/
  ralph.sh                     phase-by-phase execution orchestrator
  ralph-watch.sh               live run panel (reads .phases/state/)
  test-ralph.sh                red/green suite for ralph with a mock engine
  venv-guard.sh                PreToolUse hook: blocks the global Python when .venv exists
  test-venv-guard.sh           red/green suite for venv-guard.sh
  ralph.py                     git-optional phase loop (Windows-native, appetite budget)
  test_ralph_py.py             red/green suite for ralph.py with a fake claude
  check-init-drift.sh          guards against textual drift of the rules
                               duplicated across the init commands
  check-shell.sh               bash -n + shellcheck over scripts/*.sh
docs/plans/                    internal hardening plans for the harness
```

## Development

```bash
scripts/test-ralph.sh        # ralph.sh suite — fake `claude`/`codex` binaries
                             # on PATH, zero network, zero tokens; exit 0 = green
scripts/test-ralph.sh <case> # run a single case
scripts/check-shell.sh       # bash -n over all scripts + shellcheck when available
scripts/test-venv-guard.sh   # venv-guard.sh suite — fake .venv, zero network; exit 0 = green
python scripts/test_ralph_py.py  # ralph.py suite — fake `claude` on PATH, zero network, zero tokens
scripts/check-init-drift.sh  # verbatim anchors for the shared init:* rules
```

About `check-init-drift.sh`: the four `commands/init/*.md` files **intentionally inline** the same interview, language, re-run, and staleness rules — plugin commands must be self-contained at runtime (they execute inside the developer's project, where the plugin root is not reachable via `@`-includes). The cost of that duplication is silent drift; the script makes drift loud.

## Design principles

- **Thin routers, agents own the content** — commands orchestrate, verify artifacts on disk, and report; they never author SPEC/PLAN/docs or tooling.
- **Trust, but verify** — every artifact delivered by an agent is mechanically validated (existence, headings, counts) by the router.
- **Reality ≠ intent** — `/ai-context` documents only what is implemented; `.spec/` is invisible to it. The `.spec/` chain documents intent.
- **No git writes from commands** — the developer reviews with `git diff` and commits manually. The only thing that commits is ralph, by design (one commit per validated phase).
- **No secrets** — `.env` is never read; env var names come from `.env.example` only.
- **Explicit, never blocking staleness** — sha256 stamps detect outdated inputs; the decision always belongs to the developer.

## License

[MIT](LICENSE). The original [beer-and-code-harness](https://github.com/beerandcodeteam/beer-and-code-harness) is copyright (c) 2026 Beer and Code; the Python port and later modifications are copyright (c) 2026 Coder Ivy.
