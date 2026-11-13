Contents

1. [Macro view](#macro)
2. [Lifecycle](#lifecycle)
3. [/init](#init)
4. [/plan](#plan)
5. [/ai-context](#ai-context)
6. [/prepare](#prepare)
7. [ralph loop](#ralph)
8. [Appetite](#appetite)
9. [venv guard hook](#guard)
10. [State on disk](#disk)
11. [Typical order](#recipes)

bc-harness-py · Claude Code plugin

# bc-harness Architecture

How the plugin takes a project from an idea to committed code: four slash-command pipelines produce documents, and an unattended loop (ralph) turns those documents into code one phase at a time, judged by mechanical gates instead of by the agent's own word.

## Macro view: three layers

The plugin is split by responsibility. Commands orchestrate and never write content. Agents own every template and do the writing. Scripts run outside Claude Code's interactive session and are the only part that writes application code.

commands/\*.md

### Thin routers

Parse input, probe files, own every human checkpoint (AskUserQuestion), delegate, then verify on disk with `test -f` / `grep`. They never author SPEC, PLAN, docs or tooling.

agents/\*.md

### Content owners

Eight subagents. Inspectors are read-only and return digests; writers turn a digest into files. They never talk to the developer; the router relays.

scripts/ · hooks/

### Execution

`ralph.sh` / `ralph.py` run phases in fresh headless sessions with 4 gates. `venv-guard.sh` is a PreToolUse hook. The rest is test and lint tooling for the harness itself.

Component map: which router calls which agent, and what each one writes

```mermaid
flowchart LR
  subgraph CMD["Commands (routers)"]
    I["/init"]
    I1["/init:project-description"]
    I2["/init:user-stories"]
    I3["/init:database-schema"]
    I4["/init:project-phases"]
    P["/plan"]
    A["/ai-context"]
    R["/prepare"]
  end
  subgraph AG["Agents"]
    SP["specifier"]
    CL["clarifier"]
    PL["planner"]
    AI["ai-context-inspector"]
    AC["ai-context-core"]
    AD["ai-context-docs"]
    RI["prepare-inspector"]
    RW["prepare-writer"]
  end
  subgraph ART["Artifacts in the target repo"]
    SI[".spec/init/*.md"]
    SF[".spec/features/slug/\nSPEC · PLAN · PHASES"]
    AT["AGENTS.md · CLAUDE.md\ndocs/agents/*.md"]
    CT[".claude/agents/test-runner.md\n.claude/hooks · settings.json\nbc-harness-env block"]
  end
  I -- "invokes next one" --> I1 & I2 & I3 & I4
  I1 & I2 & I3 & I4 --> SI
  P --> SP --> SF
  P --> CL --> SF
  P --> PL --> SF
  A --> AI --> AC & AD
  AC & AD --> AT
  R --> RI --> RW --> CT
```

The `/init:*` commands are the exception to "thin router": they interview the developer and write their artifact directly, with no subagent. The four of them deliberately inline the same interview and staleness rules, because a plugin command runs inside your project where it cannot include files from the plugin; `scripts/check-init-drift.sh` exists to catch drift between those copies.

## Lifecycle: documents first, code last

There are two ways in. A new project goes through the init chain. An existing codebase is documented with `/ai-context`, and each new feature goes through `/plan`. Both roads end in a phase document with `## Phase N: title` headings, which `/prepare` validates and ralph executes.

End-to-end flow (intent on the left, reality on the right)

```mermaid
flowchart LR
  IDEA(["Idea"]) --> INIT["/init chain\n4 artifacts"]
  INIT --> PP[".spec/init/project-phases.md"]
  CODE0(["Existing code"]) --> AIC["/ai-context"]
  AIC --> TREE["AGENTS.md + docs/agents"]
  TREE -. "architecture gate" .-> PLAN["/plan 'feature'"]
  FEAT(["Feature request"]) --> PLAN
  PLAN --> PH[".spec/features/slug/PHASES.md"]
  PP --> PREP["/prepare\naudit · tooling · dry run"]
  PH --> PREP
  PREP --> RALPH["ralph.sh / ralph.py\nfresh session per phase\n4 gates"]
  RALPH --> COMMITS(["1 commit per phase"])
  COMMITS -. "code changed" .-> AIC
  TREE -. "conventions read\nby every phase" .-> RALPH
```

**Reality versus intent.** `.spec/` records what you intend to build. `AGENTS.md` and `docs/agents/` record what is actually implemented. `/ai-context` is not allowed to read `.spec/`, so the two never contaminate each other.

## /init — the project spec chain

`/init` is a diagnostic router. It checks which of the four artifacts exist, recomputes their input hashes, prints a status table, and invokes exactly one next command. You re-run `/init` to advance; it never chains two hops in one run and writes nothing itself.

Chain order and the inputs each artifact stamps on line 3

```mermaid
flowchart LR
  D["1 · project-description.md\ninterview + stack discovery\n+ Operational Profile L01–L12"]
  U["2 · user-stories.md\ntestable stories\ntagged Layers"]
  S["3 · database-schema.md\nDBML"]
  PH["4 · project-phases.md\nnumbered phases, tasks,\nACs, feature tests"]
  DS[("design/\nmanual, optional")]
  D --> U
  D --> S
  U --> S
  D --> PH
  U --> PH
  S --> PH
  DS -.-> PH
  PH --> RALPH["ralph default input"]
```

### How staleness works

Each downstream file stores `input.md@sha256:<12 chars>` for every input on line 3. If you edit the description later, its hash no longer matches, and `/init` reports `user-stories.md` as *stale*. Re-running that command is an upsert: it interviews only about the delta and refreshes the stamp, which may then make the next artifact stale.

/init decision rule (first match wins)

```mermaid
flowchart TD
  A["Probe presence\nrecompute sha256 stamps"] --> B{"Any artifact absent?"}
  B -- yes --> C["Invoke command of the\nfirst absent one, in order"]
  B -- no --> E{"Any artifact stale?"}
  E -- yes --> F["Re-invoke command of the\nfirst stale one (upsert)"]
  E -- no --> G["Chain complete and fresh"]
```

### The 12 production layers

The description includes an Operational Profile: a deployment tier (prototype, internal, public) and a decision for each layer L01–L12 (frontend, API, database, auth, hosting, CI/CD, security, rate limiting, cache, scale, observability, recovery). Each layer is `in` with a target, `deferred` with a trigger, or `n/a` with a reason; security is never `n/a`. Every `in` layer must then produce at least one story and at least one phase task, and the plan always ends with a system verification phase.

## /plan — feature planning pipeline

`/plan "<description or file>"` turns a feature request into a formal specification and an executable plan under `.spec/features/<slug>/`. There is no issue tracker: the acceptance criteria you confirm in step 3 are the source of truth.

Pipeline steps; amber diamonds are developer checkpoints

```mermaid
flowchart TD
  N["1 · Normalize input\nsummary, ACs, slug, tier"] --> RS["2 · Resume check\nSPEC/PLAN already there?"]
  RS --> C1{{"3 · Confirm ACs + tier\n+ appetite"}}
  C1 --> AG["4 · Architecture gate\nAGENTS.md / docs/agents"]
  AG --> SP["5 · specifier\nSPEC.md (GEARS, RIGID/FLEXIBLE,\nAS IS / TO BE)"]
  SP --> C2{{"Approve SPEC"}}
  C2 --> Q{"NEEDS CLARIFICATION markers,\ntier complete, or doubts?"}
  Q -- yes --> CA["6a · clarifier analyze\nprioritized questions"]
  CA --> C3{{"Developer answers"}}
  C3 --> CR["6b · clarifier resolve\nedits SPEC, bumps version"]
  CR --> PL
  Q -- no --> PL["7 · planner\nPLAN.md + PHASES.md\n+ OpenAPI/proto/AsyncAPI"]
  PL --> AE{"Over appetite?"}
  AE -- yes --> C5{{"Hammer scope · split · re-bet"}}
  C5 --> PL
  AE -- no --> C4{{"Confirm decomposition"}}
  C4 --> S["8 · Summary + ralph command"]
  classDef cp fill:#fbefd9,stroke:#b86e00,color:#1b2330;
  class C1,C2,C3,C4,C5 cp;
```

| Tier | Signals | Effect |
| --- | --- | --- |
| `light` | ≤ 3 requirements, single repo, no contract, no messaging | Short SPEC, clarifier only if markers exist, inline tasks, no contracts |
| `standard` | 4–10 requirements, single repo | Full SPEC, phased PLAN, contracts if SPEC declares an API |
| `complete` | 11+ requirements, multi-repo, several contracts, or ≥ 2 bounded contexts | Full SPEC, clarifier mandatory, contracts for every interface |

The clarifier runs in two passes because a subagent cannot talk to you: it first returns questions, the router asks them, and it is re-invoked with your answers. After the planner returns, the router checks that `PHASES.md` has only `## Phase N:` level-2 headings, that its checkbox count equals the number of `### T<n>` tasks in `PLAN.md`, and that the appetite line appears exactly once.

## /ai-context — the context tree

Generates or refreshes 10 files that describe the code as it exists: `AGENTS.md` (commands, conventions, rules, setup, references, docs index), a short `CLAUDE.md` redirect, and 8 topic files in `docs/agents/`. The sources are code, manifests, CI and config only.

One read-only sweep, two writers in parallel on disjoint files

```mermaid
flowchart LR
  R["/ai-context\n[path] [+id|-id] [--adopt]"] --> IN["ai-context-inspector\nread-only sweep\n(never .spec)"]
  IN --> DG[("digest\nstack, commands, layout,\nsignals, ownership")]
  DG --> CO["ai-context-core\nAGENTS.md, CLAUDE.md"]
  DG --> DO["ai-context-docs\n8 docs/agents/*.md"]
  CO --> V["router verifies on disk\nbyte-diff: write only if changed"]
  DO --> V
```

- **Ownership banner** on line 3 marks a file as generated. A file without the banner was written by hand and is never overwritten; `--adopt` merges its rules in and takes ownership.
- **Foreign blocks** such as `<bc-harness-env>…</bc-harness-env>` written by `/prepare` are re-appended verbatim on regeneration.
- **Idempotent:** re-running only touches files whose content drifted.

## /prepare — make the repo ralph-ready

The other commands tell ralph *what* to build. `/prepare` sets up *how* it runs in this repository, so gate 2 means something from phase 1 onward. It audits, asks once, writes, verifies, and gives a verdict.

Audit → one checkpoint → write → verify

```mermaid
flowchart TD
  T["1 · Resolve target\n2 · Pick plan file"] --> IN["3 · prepare-inspector\n15-check catalog, read-only"]
  IN --> REP["4 · Readiness table\nblockers first"]
  REP --> CK{"--check?"}
  CK -- yes --> STOP["Print manual fixes, stop"]
  CK -- no --> Q{{"One multi-select:\nTooling · Env block ·\nTest scope · Create env"}}
  Q --> ENV["5 · create .venv +\ninstall (if approved)"]
  ENV --> WR["6 · prepare-writer\ntest-runner.md, format hook,\nsettings merge, env block, testpaths"]
  WR --> VF["7 · Verify: hook parses, settings valid,\npytest --collect-only, ralph.py --dry-run"]
  VF --> VD["8 · Verdict"]
  classDef cp fill:#fbefd9,stroke:#b86e00,color:#1b2330;
  class Q cp;
```

| Writes | Why ralph needs it |
| --- | --- |
| `.venv` + install | Gate 2 runs tests with the project's interpreter; the global one gives false results both ways |
| `testpaths` | A suite that fails to collect before phase 1 burns every fix cycle |
| `.claude/agents/test-runner.md` | Phases run tests through it, keeping runner output out of the main context |
| `.claude/hooks/bc-format-edited.sh` | Formats each edited file with the project's own formatter, only inside source/test dirs |
| `<bc-harness-env>` block | One place every phase reads interpreter, install, test and lint commands, plus safety rules |

Verdict: NOT READY if a blocker, collection error or dry-run failure remains; READY WITH WARNINGS if warnings remain; otherwise READY. It never runs the test suite or touches application code.

## ralph — the execution loop

`scripts/ralph.sh` (Codex or Claude engine, needs a clean git tree) and `scripts/ralph.py` (Claude engine, can run with `--no-git`) split the phase document on `## Phase N:` and give each phase to a **fresh** headless session with a self-contained prompt. No questions are asked during a run. A phase counts as done only when the gates pass, never because the agent says so.

**G0**Did it finish?

Claude: `is_error` in result JSON. Codex: exit code.

**G1**Did code change?

File-tree signature before and after. A signal only: an already-done phase correctly changes nothing.

**G2**Do tests pass?

Run by ralph itself, outside the session, so the agent cannot fake green.

**G3**Is each task in the code?

A separate read-only verifier (Read, Glob, Grep; cheap model) prints `TASK n: DONE/INCOMPLETE`.

One phase: implementation, gates, fix cycles

```mermaid
flowchart TD
  S["Next pending phase"] --> B["Appetite check\n(ralph.py)"]
  B --> E["Fresh session\nphase prompt + conventions"]
  E --> L{"Usage limit hit?"}
  L -- yes --> W["Wait for reset,\nrerun same phase\n(no cycle used)"] --> E
  L -- no --> G0{"G0 finished?"}
  G0 --> G1["G1 tree diff (signal)"]
  G1 --> G2{"G2 tests green?"}
  G2 --> G3{"G3 verifier:\nall tasks DONE?"}
  G3 -- "all green" --> C["Commit feat(phase-N)\nmark done"]
  G0 -- red --> F
  G2 -- red --> F
  G3 -- red --> F{"Cycles left?\n(default 3)"}
  F -- yes --> FX["New fresh session:\nfull phase + real failure cause"] --> G0
  F -- no --> X["Stop, or wip commit\nwith --keep-going"]
  C --> S
```

### Gate 2 test command

The first rule that resolves wins: `--test-cmd`, then `RALPH_TEST_CMD`, then detection (`.venv/bin/python -m pytest -q` → `npm test` → `pytest -q` → `go test` → `cargo test`). If nothing resolves, gate 2 is skipped with a warning and gate 3 holds the line alone. A `.venv` without its dependencies aborts at preflight.

### Live progress

On the Claude engine the session streams JSON events. The prompt asks the agent to print `RALPH-TASK n START` and `RALPH-TASK n DONE` lines, which ralph reads to show per-task progress (in `ralph-watch.sh` or in `ralph.py`'s log). When markers are missing, it falls back to the agent's task list, then to matching edited files against each task's declared files. At the end of the phase, gate 3's verdict overrides all of these.

## Appetite — an optional budget

Borrowed from Shape Up: fix the time, let scope vary. A plan may carry one line such as `<!-- appetite: phases=10 agent-minutes=120 -->`, or `none`. It is enforced twice:

- **At planning time**, `/plan` and `/init:project-phases` never write a phase past the budget. They ask you to cut scope, split the feature, or re-bet with a mandatory reason.
- **At run time**, `ralph.py` checks before each phase for plan growth, projected agent-minutes, and `RALPH-DISCOVERED:` items reported by sessions. You then choose: cut tasks (marked `- [-]`), re-bet, record a no-go, or stop. Without a terminal it exits with code 3.

The loop never raises the budget itself; that decision is always the developer's.

## venv guard hook

The plugin registers one global hook in `hooks/hooks.json`: a `PreToolUse` hook on `Bash` that runs `scripts/venv-guard.sh`. When the project has a `.venv`, it blocks `python`, `pip` or `pytest` calls that would run on the global interpreter, so neither you nor ralph's sessions install into or test against the wrong environment. This Python edition also fixes a Windows bug where the `python3` Microsoft Store alias made the guard silently allow everything.

This is separate from the per-project format hook that `/prepare` writes into the target repo's `.claude/settings.json`.

## State on disk

| Path | Written by | Purpose |
| --- | --- | --- |
| `.spec/init/` | /init:\* | Project intent: description, stories, schema, phases (+ manual `design/`) |
| `.spec/features/<slug>/` | /plan agents | SPEC.md, PLAN.md, PHASES.md, optional contracts, `.handoff/` |
| `AGENTS.md`, `CLAUDE.md`, `docs/agents/` | /ai-context | Implemented reality, read by /plan and every ralph phase |
| `.claude/`, `<bc-harness-env>` | /prepare | Test-runner subagent, format hook, settings, environment block |
| `.phases/` | ralph | Split phases, prompts, logs, `.progress`, `state/` for the dashboard, appetite ledger. Listed in `.git/info/exclude`; progress resets if the input's sha256 changes |

No command makes git writes. Only ralph commits, one `feat(phase-N): title` commit per validated phase. No command reads `.env`; variable names come from `.env.example`.

## Typical order

### New project

```
/bc-harness-py:init        # repeat until "Chain complete and fresh"
/bc-harness-py:prepare
python scripts/ralph.py --input .spec/init/project-phases.md
```

### Existing codebase, new feature

```
/bc-harness-py:ai-context
/bc-harness-py:prepare
/bc-harness-py:plan "feature description"
/bc-harness-py:prepare     # validates and dry-runs the new PHASES.md
python scripts/ralph.py --input .spec/features/<slug>/PHASES.md
```

Useful ralph flags: `--step` runs one phase and stops, `--only N` runs one phase, `--dry-run` splits and builds prompts without calling the engine, `--from N` restarts from a phase (ralph.sh).

Based on the plugin source in beer-and-code-harness-python: README, commands/, agents/, hooks/ and scripts/ralph.py.