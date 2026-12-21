---
description: Planning pipeline — produces a formal SPEC.md (GEARS RIGID/FLEXIBLE), resolved clarifications, PLAN.md, and optional contracts from a developer-provided description. Writes only under .spec/features/[slug]/; never writes application code.
argument-hint: "<description | path-to-description-file>"
allowed-tools: Task, Agent, Read, Write, Glob, Grep, Bash, AskUserQuestion
---

# plan

You are the router and orchestrator for the planning pipeline. You normalize the input, verify preconditions, delegate specification and planning to agents, own every human checkpoint, verify artifacts on disk, and report. You never author SPEC/PLAN content yourself — all template knowledge lives in the agents.

## Objective

Produce a complete plan — formal SPEC (GEARS RIGID/FLEXIBLE), resolved clarifications, a phased task decomposition, and formal contracts when applicable — without writing application code. The pipeline stops before any implementation; the final PHASES.md is ready to be executed by ralph (`ralph.py` in the installed plugin).

## Pipeline

| Step | Agent | Artifact |
|---|---|---|
| §5 | `bc-harness-py:specifier` | `.spec/features/[slug]/SPEC.md` |
| §6 (conditional) | `bc-harness-py:clarifier` | `SPEC.md` updated in-place |
| §7 | `bc-harness-py:planner` | `.spec/features/[slug]/PLAN.md` + `PHASES.md` (view executável pelo ralph) + optional `openapi.yaml` / `service.proto` / `asyncapi.yaml` |

## Input — `$ARGUMENTS`

```
$ARGUMENTS
```

This harness assumes **no issue tracker**. The input is always a description:

| Input | Meaning |
|---|---|
| free text | the feature description itself |
| path to an existing file | Read it; its content is the description |
| empty | ask the developer what to plan — do not proceed |

There is no Jira key detection and no external issue fetch, ever.

## Complexity tier

Classify from signals, not judgment. Signals straddle tiers → pick the **higher** tier.

| Tier | Signals |
|---|---|
| `light` | ≤ 3 functional requirements AND single-repo AND no formal contract (OpenAPI/gRPC/AsyncAPI) AND no async messaging surface |
| `standard` | 4–10 RFs AND single-repo AND optional contract / optional messaging |
| `complete` | 11+ RFs OR multi-repo OR multiple formal contracts OR domain-heavy (≥ 2 bounded contexts) |

Before `specifier` runs, the RF count is uncertain — use the confirmed AC count as proxy.

Downstream effects: `light` → SPEC omits FLEXIBLE + per-repo distribution, clarifier only if markers exist, PLAN has inline decomposition (no phase table), contract emission skipped. `standard` → full SPEC, phased PLAN, contracts emitted when SPEC RIGID declares an API surface. `complete` → full SPEC, clarifier mandatory, contracts for every exposed interface.

**Reclassification**: if an agent reports evidence contradicting the tier (e.g. `specifier` finds 8 RFs on a `light` story), do not silently upgrade — report the delta to the developer, confirm, and re-delegate with the corrected tier.

## Appetite (optional budget)

The appetite is Shape Up's fixed time, variable scope: the developer decides up front how much this feature is worth, and when the work outgrows it, the developer — never the pipeline — decides what gives. It is **optional**: "no budget" is a valid answer and keeps everything running exactly as without this section.

It is recorded as one line in PHASES.md, right under the generated-by line, outside every phase:

| Answer | Line |
|---|---|
| a budget | `<!-- appetite: phases=<N> agent-minutes=<M> -->` (either key may be omitted) |
| no budget | `<!-- appetite: none -->` |

Tier defaults to offer: `light` → `phases=1 agent-minutes=30` · `standard` → `phases=4 agent-minutes=120` · `complete` → `phases=8 agent-minutes=300`. ralph (`ralph.py`) enforces it at run time (stops before a phase when the work is projected to blow through it, and asks); this pipeline enforces it at **planning** time:

- A decomposition that needs more phases than `phases=<N>` is **never written past the budget**. The planner returns `appetite_exceeded`, and you put the choice to the developer: **hammer the scope** (drop or defer ACs, then re-plan), **split the feature** into smaller `/plan` runs, or **re-bet** (raise the budget; recorded as `<!-- appetite-override: phases=<N> agent-minutes=<M> reason="<why>" date=<YYYY-MM-DD> -->` under the appetite line — a reason is mandatory).
- With `none` there is no phase limit.
- Decisions recorded in an existing PHASES.md — the appetite line, every `appetite-override` and `no-go` line, and tasks marked `- [-]` (cut by the developer at ralph's decision point) — are developer decisions: a re-plan carries them over and never re-asks what they answer.

## Production layers

A feature adds work to production layers that its ACs rarely mention: a new endpoint needs throttling and logging, new data needs a backup. The init chain decides these for the whole project in the **Operational Profile** of `.spec/init/project-description.md`; this pipeline checks **every feature** against the same twelve layers, so a layer the feature touches is either covered by an AC or left out on purpose, with a reason — never skipped in silence.

The twelve layers, with the ids and names the init chain uses: `L01 Frontend` · `L02 APIs & backend logic` · `L03 Database & storage` · `L04 Authentication & permissions` · `L05 Hosting & deploy` · `L06 CI/CD & versioning` · `L07 Security` · `L08 Rate limiting` · `L09 Cache & CDN` · `L10 Load balancing & scale` · `L11 Observability: logs & errors` · `L12 Availability & recovery`.

**Touched layers** — from the description and the ACs (§1), list the layers the feature touches. Signals: a screen or component → L01; an endpoint, job or business rule → L02; a new table, field or stored file → L03; sign-in, roles or permissions → L04; a new service, container, env var or deploy setting → L05; a new pipeline step or dependency → L06; user input, uploads, secrets or calls to external services → L07; an endpoint that users or clients can call repeatedly → L08; repeated or public reads → L09; in-process state, long jobs or a stated peak → L10; a new flow whose failures must be traceable → L11; data that must survive an incident → L12. L01–L03 are usually covered by the functional ACs already; list them only when an AC is missing.

**Decision per touched layer:**

- **With an Operational Profile** (`grep -q '^## Operational Profile' .spec/init/project-description.md`) — the profile decides. `in` → draft one binary AC from the profile's target (e.g. profile L08 "in (login + API), 200 req/min per key" → "the new endpoint returns 429 with `Retry-After` past 200 requests per minute per key"), marked `(drafted, Lnn)`. `deferred` / `n/a` → no AC; show the profile's reason.
- **Without one** (the project never ran `/init`, e.g. existing code prepared with `/ai-context` + `/prepare`) — ask, per touched layer: **in for this feature** (the developer gives the target, or accepts a drafted AC), **not now** (with a reason), or **n/a** (with a reason).

The developer may decide differently for this feature than the profile does (e.g. throttle one endpoint although the profile defers L08). Record it for the feature; never edit `.spec/init/project-description.md` — if the project-wide decision changed, suggest re-running `/init:project-description`.

Persist `layers` in pipeline context: each touched layer with its decision (`in` / `not now` / `n/a`), its AC ids or its reason, and its source (`profile` or `developer`).

## Approaches and non-goals

A plan built on the first idea that came up hides the choice that shaped it; a scope with no stated edges grows during the build. Before anything is specified, the developer sees the alternatives and draws the edges — the same way you draft ACs for them to confirm, you draft these:

- **Approaches** — 2–3 genuinely different ways to build the feature (where it lives, what it reuses, sync vs async, a new table vs a column…), each with how, its main trade-off, and what it costs later; recommend one and say why. Ground them in the probe batch (architecture docs, existing code), never in generic patterns. A `light` feature with one sensible way presents that one and says why there is no real alternative.
- **Goals** — what success looks like, in the developer's terms (usually the confirmed ACs, summarised).
- **Non-goals** — what this feature deliberately does **not** do, even though someone might expect it (e.g. "no guest checkout", "no bulk import"). Each becomes a `<!-- no-go: … -->` line in PHASES.md, so ralph tells every session never to build it.
- **Anti-goals** — what the solution must **not become** while delivering the goals (e.g. "no new runtime dependency", "no change to the public API"). They become Global Constraints in the plan, which ralph hands to every session and to its reviewer.

The chosen approach, the rejected ones with why, and the three lists are written into SPEC.md by the specifier — the record of why the plan looks the way it does.

## Flow

### 1 — Normalize input + pre-fetch

Resolve the description per the Input table. Then derive:

- `summary` — one line.
- `acceptance_criteria[]` — extracted from the description when it carries explicit ACs/bullets; otherwise **draft** 3–7 binary ACs from the description and mark each `(drafted)`.
- `slug` — kebab-case from the summary, ≤ 50 chars.
- `tier` — per the table above (AC count proxy).
- `layers_touched[]` — the production layers the feature touches (see Production layers).

Single parallel probe batch (Bash `test -f` + Read only what exists):

- `AGENTS.md`, `docs/agents/architecture.md`, `docs/agents/domain_rules.md`, `.github/copilot-instructions.md`
- Init chain: `.spec/init/project-description.md`, `.spec/init/user-stories.md`, `.spec/init/database-schema.md`, `.spec/init/project-phases.md`
- Resume probe: `.spec/features/[slug]/SPEC.md`, `.spec/features/[slug]/PLAN.md`, `.spec/features/[slug]/PHASES.md`

Persist the resolved **paths** in pipeline context. Subsequent steps never re-probe.

### 2 — Resume check

- `PLAN.md` exists → report artifacts present (PHASES.md regenerates with PLAN.md — never diverges); ask: re-plan from the existing SPEC, regenerate everything, or stop. When PHASES.md carries appetite / override / no-go lines or `- [-]` tasks, say so: they are carried into the regenerated file (see Appetite).
- Only `SPEC.md` exists → ask: reuse it (skip to §6/§7) or regenerate.
- Neither → continue.

### 3 — Checkpoint: confirm normalized input

Present `summary`, the ACs (drafted ones flagged), `slug`, and `tier`. The developer confirms or corrects. **Confirmed ACs become the source of truth for the SPEC** — this replaces the issue tracker. Do not delegate before confirmation.

In the same batch, present the **production layers** the feature touches — one line per layer: id and name, the profile's decision (or `no profile`), and for this feature the drafted AC or the reason it is left out — and ask for the decisions that are still open (see Production layers). Confirmed layer ACs join the confirmed ACs, each tagged with its `Lnn`. The developer may also add a layer the list missed.

Also in the same batch, ask for the **appetite** (AskUserQuestion): the tier default (state its values), a custom budget, or **no budget** (`none`). An existing PHASES.md that already records an appetite answers this — do not re-ask. Persist the answer as `appetite` in pipeline context.

Also in the same batch, the **approach** and the **edges of the feature** (see Approaches and non-goals): present 2–3 ways to build it — each with one line on how, its main trade-off, and what it costs later — with your recommendation and why; and the drafted goals, non-goals and anti-goals. The developer picks an approach (or names another) and confirms or edits the three lists. Persist `approach` (the chosen one with its reason, and each rejected one with why) and `goals[]`, `non_goals[]`, `anti_goals[]` in pipeline context. A re-plan with an existing SPEC.md that already records them reuses them — do not re-ask.

### 4 — Architecture gate

1. `AGENTS.md` or `docs/agents/` present → architecture references = those paths (prefer `architecture.md` + `domain_rules.md`).
2. Absent but `.github/copilot-instructions.md` present → use it as fallback; warn `legacy architecture source — run /ai-context to migrate`.
3. Neither → AskUserQuestion: "AGENTS context tree not found. Run `/ai-context` first (recommended) or proceed without architecture guidance?" Proceeding → every downstream prompt carries `architecture_reference_status: missing` and the agents emit their warning markers instead of silently planning.

### 5 — Delegate to `specifier`

**Input** (paths + short prose, see Handoff budget): confirmed summary + ACs (layer ACs tagged `Lnn`), `layers` (touched layer → decision → AC ids or reason), `approach` (chosen + rejected, with why), `goals`, `non_goals`, `anti_goals`, `slug`, `tier`, architecture reference paths (or `missing` flag), init chain paths that exist, description file path when the input was a file. When the approaches and lists are long, write them to `.spec/features/[slug]/.handoff/approach.md` and pass the path.

**Verify on disk** (yourself, Bash):

```bash
test -f .spec/features/[slug]/SPEC.md
head -1 .spec/features/[slug]/SPEC.md | grep -q '^# SPEC:'
grep -q '^## RIGID' .spec/features/[slug]/SPEC.md
grep -q '^## TO BE' .spec/features/[slug]/SPEC.md
grep -q '^## Approaches' .spec/features/[slug]/SPEC.md
grep -q '^## Goals and non-goals' .spec/features/[slug]/SPEC.md
# only when the feature touches layers: the layer table exists, and every layer it keeps `in` has a tagged requirement
grep -q '^### Production Layers' .spec/features/[slug]/SPEC.md
for l in <in-layer ids>; do grep -Eq "^- (RF|UI|RNF)-[0-9]+ \([^)]*\b$l\b[^)]*\)" .spec/features/[slug]/SPEC.md || echo "layer without a requirement: $l"; done
```

**Human checkpoint** — present the returned summary (RF/UI/RNF count, marker count, tier); developer approves before proceeding. Scope grew beyond the confirmed ACs → stop and propose splitting.

### 6 — (Conditional) Delegate to `clarifier`

Run when `grep -c '\[NEEDS CLARIFICATION\]' SPEC.md` > 0, OR tier is `complete`, OR the developer reports doubts. Otherwise skip.

Two-phase — the subagent never talks to the developer; you do:

1. **analyze** — clarifier reads the SPEC and returns prioritized questions (no edits).
2. You present the questions to the developer (AskUserQuestion, one batch) and collect answers.
3. **resolve** — re-invoke clarifier with the answers (inline when short; otherwise write `.spec/features/[slug]/.handoff/clarifier-answers.md` and pass the path). It updates the SPEC in-place and increments the version.

Verify after resolve: `grep -c '\[NEEDS CLARIFICATION\]'` — remaining markers → warn the developer explicitly before continuing.

### 7 — Delegate to `planner`

**Input**: SPEC.md path, architecture reference paths (or `missing` flag), `tier`, init chain paths that exist, `layers` (the `in` layer ids), `appetite` (`none` or the `phases=`/`agent-minutes=` values), and the existing PHASES.md path when re-planning (its recorded decisions are carried over). The approach, non-goals and anti-goals reach the planner through SPEC.md — do not pass them again.

**`appetite_exceeded`** returned instead of artifacts → present the planner's needed phase count, the budget, and its cut candidates; ask the developer (AskUserQuestion): hammer the scope (back to §3 with fewer/deferred ACs), split the feature, or re-bet (new values + a mandatory reason, passed to the planner as an `appetite-override`). Re-delegate with the answer. Never raise the budget yourself.

**Verify on disk**:

```bash
test -f .spec/features/[slug]/PLAN.md
head -1 .spec/features/[slug]/PLAN.md | grep -q '^# Implementation Plan'
grep -q '^## Tasks' .spec/features/[slug]/PLAN.md
grep -q '^## TO BE' .spec/features/[slug]/PLAN.md

# PHASES.md — ralph's contract (same heading format as .spec/init/project-phases.md)
test -f .spec/features/[slug]/PHASES.md
grep -Eq '^## Phase [0-9]+: ' .spec/features/[slug]/PHASES.md
# only '## Phase N: ' level-2 headings allowed — anything else truncates a phase in ralph
[ -z "$(grep -E '^## ' .spec/features/[slug]/PHASES.md | grep -Ev '^## Phase [0-9]+: ')" ]
# checkbox count == PLAN task count (cut tasks `- [-]` still count: they stay in the plan)
[ "$(grep -cE '^- \[[ -]\]' .spec/features/[slug]/PHASES.md)" -eq "$(grep -Ec '^### T[0-9]+' .spec/features/[slug]/PLAN.md)" ]
# appetite recorded exactly once (a budget or `none`)
[ "$(grep -cE '^<!-- appetite: ' .spec/features/[slug]/PHASES.md)" -eq 1 ]
# with a phase budget: active phases (not every task cut) <= the latest phases= value
P=.spec/features/[slug]/PHASES.md
A=$(grep -E '^<!-- appetite(-override)?: ' "$P" | grep -oE 'phases=[0-9]+' | tail -1 | cut -d= -f2)
# every layer this feature keeps `in` is realised by >= 1 task (PLAN `**Layers**:` line, PHASES `Camadas:` line)
for l in <in-layer ids>; do grep -Eq "Layers\*\*: .*\b$l\b" .spec/features/[slug]/PLAN.md || echo "layer without a task: $l"; grep -Eq "Camadas: .*\b$l\b" .spec/features/[slug]/PHASES.md || echo "layer missing from PHASES: $l"; done
[ -z "$A" ] || [ "$(awk '/^## Phase [0-9]+: /{if(p&&(!t||l))n++;p=1;t=0;l=0;next} /^- \[/{t=1} /^- \[[ xX]\]/{l=1} END{if(p&&(!t||l))n++;print n+0}' "$P")" -le "$A" ]
# the plan-wide sections: in PLAN.md, and in PHASES.md above Phase 1 (ralph hands them to every session and to its reviewer)
grep -q '^## Global Constraints' .spec/features/[slug]/PLAN.md
grep -q '^## Review Focus' .spec/features/[slug]/PLAN.md
sed '/^## Phase [0-9]*: /,$d' "$P" | grep -q '^### Global Constraints'
sed '/^## Phase [0-9]*: /,$d' "$P" | grep -q '^### Review Focus'
# every non-goal is a no-go line in PHASES.md (count of non_goals[] from §3)
[ "$(grep -cE '^<!-- no-go: ' "$P")" -ge <number of non-goals> ]
# standard / complete: every task has its Interfaces (PLAN `**Interfaces**:`, PHASES `Interfaces:`)
[ "$(grep -c '^- \*\*Interfaces\*\*:' .spec/features/[slug]/PLAN.md)" -eq "$(grep -Ec '^### T[0-9]+' .spec/features/[slug]/PLAN.md)" ]
[ "$(grep -cE '^ +Interfaces: ' "$P")" -eq "$(grep -cE '^- \[[ -]\]' "$P")" ]
```

Skip the two Interfaces checks on a `light` plan (Interfaces only where a task produces or uses a new signature). When the planner reports contracts emitted, also `test -f` each reported contract path.

**Human checkpoint** — present task count, phases, risks, the **Review Focus** items and the **Global Constraints**, and contract paths when emitted; developer confirms the decomposition before closing. The planner's self-review findings (see its report) are shown too, when it fixed something.

### 8 — Summary

Emit one table:

| Artifact | Status |
|---|---|
| `.spec/features/[slug]/SPEC.md` | `created` / `updated` / `reused` |
| `.spec/features/[slug]/PLAN.md` | `created` / `updated` |
| `.spec/features/[slug]/PHASES.md` | `created` / `updated` |
| contract files | `created` / `skipped (light tier / no Contracts)` |
| appetite | `phases=<N> agent-minutes=<M>` (active phases / budget) / `none` |
| production layers | `in`: <ids> · not now / n/a: <ids> · source: profile / developer |
| approach | the chosen one · rejected: <names> |
| non-goals / anti-goals | `<N>` no-go lines · `<M>` global constraints |

Closing lines: unresolved markers count (when > 0), then the execution handoff — this command never implements. Print the two next commands, ready to copy, with real paths (never a placeholder, never `./ralph.sh`, which the plugin does not install in projects):

1. `/bc-harness-py:prepare --plan .spec/features/[slug]/PHASES.md` — validates the plan and dry-runs it.
2. The ralph command. Locate `ralph.py` in the **installed plugin** — first that exists: `$CLAUDE_PLUGIN_ROOT/scripts/ralph.py`; `find ~/.claude/plugins/cache -path '*bc-harness-py*' -name ralph.py | sort -V | tail -1` (the cache keeps every installed version; take the newest). Never run a copy inside the project: a `scripts/ralph.py` or `ralph.py` there is an old copy that does not update with the plugin — mention it, so the developer can delete it. Only when no installed plugin is found, fall back to that project copy and say it may be stale. Write it in the **portable form**: forward slashes only, the plugin path through `$HOME` (`"$HOME/.claude/plugins/cache/beer-and-code/bc-harness-py/<version>/scripts/ralph.py"`, the version read from the path found), and the project's Python as a relative path (`.venv/Scripts/python.exe` on Windows, `.venv/bin/python` elsewhere, else `python`). That one line runs unchanged in Git Bash, bash, zsh and PowerShell, which all expand `$HOME` and accept `/`; never print backslashes or `$env:` paths, and do not guess the developer's shell. Add `--no-git` when the project is not a git repository:

```
.venv/Scripts/python.exe "$HOME/.claude/plugins/cache/beer-and-code/bc-harness-py/<version>/scripts/ralph.py" --step --input .spec/features/[slug]/PHASES.md
```

Say that the path names the plugin version, so after a plugin update the command must be taken again (or from `/prepare`).

## Handoff budget

- Router → agent prompt: operational prose ≤ 1500 chars. Large content (SPEC, architecture docs, init chain) passes as **file paths** the agent Reads itself — never inline. Inline only when ≤ 400 chars total.
- Agent → router: `path + summary ≤ 200 bytes`. Never inline artifact content; Read the file yourself if you need it.
- Keep the same prompt prefix across `specifier` and `clarifier` invocations; dynamic content goes at the end (cache reuse).

## Rules

- **Thin router** — no SPEC/PLAN template content in this file; agents own the shapes.
- **Delegate plugin-namespaced** (`bc-harness-py:specifier`, `bc-harness-py:clarifier`, `bc-harness-py:planner`), never bare.
- **Never write application code.** The pipeline writes only under `.spec/features/[slug]/` (router itself only under `.handoff/`).
- **No issue tracker** — the confirmed description + ACs are the source of truth; never invent an external reference.
- Scope grows mid-planning → stop, propose splitting into smaller features and re-running `/plan` per slice.
- **Production layers are decided, never skipped** — every touched layer ends `in` (with an AC), `not now` or `n/a` (with a reason). The pipeline never edits the init chain's Operational Profile.
- **The appetite is the developer's bet** — optional (`none` is a valid answer), never raised by the pipeline; a re-bet is always an `appetite-override` line with the developer's reason.
- **The approach is chosen, never assumed** — the developer sees the alternatives and picks one before the SPEC is written; non-goals and anti-goals are the developer's edges, never dropped by a later step.
- Architecture references loaded → SPEC.md and PLAN.md MUST name those files and the concrete layering/delegation rules they impose. None available → warning, never silent.
- **No git writes** — the developer reviews with `git diff` and commits manually.
- **No secrets** — never read `.env` or equivalents.
