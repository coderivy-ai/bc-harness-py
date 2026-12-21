---
description: Read the project description, user stories, database schema, and any design specs, then plan the build into numbered, agent-ready phases with tasks, acceptance criteria, and feature tests at .spec/init/project-phases.md
argument-hint: "[optional focus area or extra context]"
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion
---

# init:project-phases

**ultrathink.** This is a high-stakes planning task: the document you produce is fed to AI agents that build the whole project from it. Engage your maximum reasoning budget. Do not rush. Precision, completeness, and faithful coverage of every source document matter more than brevity.

You are helping a developer turn the project spec into a **complete, phased implementation plan**. This document is the fourth artifact of the project spec. It builds on the first three (and any design specs) and becomes the ordered backlog AI agents implement, phase by phase, referenced by number.

Optional focus or extra context from the developer (may be empty):

```
$ARGUMENTS
```

## Your goal

Read the existing spec and produce a single document at **`.spec/init/project-phases.md`** that:

1. Breaks the entire build into **numbered phases and sub-phases** (`Phase 1`, `Phase 5.3`, …) that can be referenced by number when later handed to an AI agent.
2. Lists **every task** required to implement everything in the project description, user stories, and database schema — nothing implied by the spec is left unplanned.
3. Gives each task concrete **acceptance criteria** and, where the task carries business logic, the **automated feature tests** to be generated as its acceptance gate.
4. Marks tasks **already completed in the codebase** as `[x]`.
5. Orders the work **foundation-first**, then feature flows.
6. Builds and **verifies** every production layer the Operational Profile marks `in` — an operations foundation early, production readiness late, and a final phase that checks the assembled system.

## Process

### 1. Read the sources of truth first

Before asking anything, read the inputs in this order:

- **`.spec/init/project-description.md`** — scope, tech stack, core workflows, and the **Operational Profile** (deployment tier, profile items, and the decision for each of the twelve layers `L01`–`L12`: `in`, `deferred` or `n/a`).
- **`.spec/init/user-stories.md`** — the stories, acceptance criteria, priorities, including the **Operations & Quality** stories and every story's `**Layers:**` line.
- **`.spec/init/database-schema.md`** — every table, lookup, pivot, relationship.
- **`.spec/init/design/`** — if this directory exists, it holds the **UI/design specs** (mockups, screen definitions, component references, images). Read it. Every task that builds a screen or component **must** point at its design reference, and its implementation must be **faithful to the proposed design**. `.spec/init/design/` is always a **manual artifact**: the developer creates and populates it; no `init:*` command writes there. Its absence is never an error.

If any of the first three files is missing, stop and tell the developer to run the missing `init:*` command first. Match the **language** of the project description for all prose.

Then verify the chain is internally fresh — line 3 of each generated artifact records the inputs it was built from:

```bash
# prints nothing when fresh; any output = an input changed after that artifact was generated
for doc in user-stories database-schema; do
  for pair in $(sed -n '3p' ".spec/init/$doc.md" | grep -oE '[a-z0-9.-]+\.md@sha256:[0-9a-f]{12}'); do
    [ "$(sha256sum ".spec/init/${pair%%@*}" | cut -c1-12)" = "${pair##*:}" ] \
      || echo "stale: $doc.md predates current ${pair%%@*}"
  done
done
```

Any output → warn the developer ("input changed after this artifact was generated — review before proceeding") and suggest re-running the flagged `init:*` command first. Warn and proceed if the developer chooses; never block. A file without a line-3 stamp predates this mechanism — nothing to verify.

### If the target file already exists (re-run)

Re-running this command must **update** the existing document, never rebuild it from scratch — `.spec` belongs to the developer, and manual edits there are decisions, not noise.

- Read the existing `.spec/init/project-phases.md` **before** interviewing. Every decision recorded in it (ordering, MVP cut, task status) is source of truth.
- Interview only about **deltas**: stories or tables added upstream since the last run, new gaps, contradictions. Never re-ask what the document already answers.
- Update via **Edit**, not a full rewrite. Preserve every existing `Phase N` / `Phase N.M` number: new phases and sub-phases take the next number at the end (see Numbering); never renumber — agents are handed phases by number.
- Never flip a task the developer marked `[x]` back to `[ ]` without explicit confirmation. Codebase re-inspection (step 2) may add new `[x]` marks as usual.
- The appetite line, every `appetite-override` and `<!-- no-go: ... -->` line, and every task marked `- [-]` (cut by the developer at ralph's decision point) are decisions too: keep them verbatim, and never turn a `[-]` back into `[ ]` without explicit confirmation.
- A phase, task, or section the developer deleted stays deleted — restore it only if the developer explicitly confirms.

Line 3 of the existing file is its **input stamp** (see step 4). Verify it before interviewing:

```bash
# prints nothing when fresh; any output = that input changed after this document was generated
for pair in $(sed -n '3p' .spec/init/project-phases.md | grep -oE '[a-z0-9.-]+\.md@sha256:[0-9a-f]{12}'); do
  [ "$(sha256sum ".spec/init/${pair%%@*}" | cut -c1-12)" = "${pair##*:}" ] \
    || echo "stale: ${pair%%@*} changed after this document was generated"
done
```

Any output → warn the developer ("input changed after this artifact was generated — review before proceeding") and focus the delta interview on what changed in that input. Warn and proceed; never block. A file without a line-3 stamp predates this mechanism — nothing to verify.

### 2. Inspect the codebase to detect what is already done

Scan the project so you can mark completed work:

- Migrations (`database/migrations/`), models (`app/Models/`), seeders/factories.
- Frontend components, pages/screens, routes.
- Existing tests (`tests/`), controllers, services, form requests, policies.

For each task you define, check whether the code already satisfies it. If it does, mark it `[x]`; otherwise `[ ]`. When partially done, mark `[ ]` and note in the task what remains.

### 3. Interview to close gaps

Derive as much of the plan as you can directly from the docs, then ask the developer only about gaps that change the **shape, ordering, or sizing** of phases — do not interrogate on things the docs already answer. Focus on:

- **Phase priorities / ordering** — which feature flows come first after the foundation.
- **MVP cut line** — which phases are in the first release vs deferred.
- **Ambiguous scope** — flows implied but not fully specified in the stories.
- **Design coverage** — screens with no design reference: build to a sensible default, or wait for design?
- **Appetite** — an optional budget for the build: a number of phases and/or agent-minutes, or **no budget**. Offer the phase count of the draft plan as the default, a custom value, and `none`. Ask only on the first run; afterwards the recorded line answers it (see Appetite below).

Use `AskUserQuestion` for discrete decisions with clear options. Ask real open questions in plain text when the answer is not a menu. Batch related questions; don't drip one at a time. When something stays undecided, mark it as an open question rather than inventing scope.

## Rules for phasing

### Foundation first, always

Order the phases so that **foundation work precedes feature flows**. The early phases build the base the rest stands on:

1. **Database foundation** — all migrations and lookup-table seeders from the schema.
2. **Models & relationships** — every model, with **all relationships wired up front** (belongsTo, hasMany, belongsToMany, etc.), casts, fillables, soft deletes. Do not defer relationships to later feature phases — the models come out of the foundation phase relationship-complete.
3. **Frontend foundation** — the base UI: design-system components, layout, shared/reusable components referenced by the design specs.

Only **after** the foundation is in place do the phases start implementing the **project flows** (auth, then each feature area / core workflow, feature by feature).

### Production layers (from the Operational Profile)

The twelve layers, with the ids and names the whole init chain shares: `L01 Frontend` · `L02 APIs & backend logic` · `L03 Database & storage` · `L04 Authentication & permissions` · `L05 Hosting & deploy` · `L06 CI/CD & versioning` · `L07 Security` · `L08 Rate limiting` · `L09 Cache & CDN` · `L10 Load balancing & scale` · `L11 Observability: logs & errors` · `L12 Availability & recovery`.

Every layer the profile marks `in` is built **and verified** by the plan; `deferred` and `n/a` layers get no tasks. Place the work by when it is cheapest to get right:

1. **Operations foundation** — right after the database and models foundation: the layers that are cheap early and expensive late — the CI pipeline (L06), configuration and secrets with no production defaults (L07), structured logging and the error envelope (L11), a health endpoint. Instrument from day one.
2. **Feature flows** — as above; a task that realises a layer carries `**Layers:**` (the sign-in task → `L04, L08`).
3. **Production readiness** — near the end: deploy artefacts (L05), hardening and dependency audit (L07), caching (L09), statelessness (L10), backup and restore (L12).
4. **System verification** — the **last** phase whenever any layer is `in`, titled `## Phase N: System verification` (in the plan's language, e.g. `Verificação do sistema`). Phase numbers never change, so when a re-run appends phases after an existing system-verification phase, it appends a new system-verification phase at the end as well — work added after the last check is unverified. Its tasks check the *assembled* system, not one phase's work: start the whole stack and run scripted journeys per persona across every part (frontend and API together); run the load test against the L10 threshold; run the backup → restore drill for L12; and a read-only **layer review** task that walks all twelve rows of the profile and reports, per layer, the evidence in the code or the gap. A green suite proves each phase; this phase proves the system.

How each layer is verified:

- **Testable in the suite** (L01–L04, L07, L08, L09, L11): feature tests like any business rule — e.g. "the 6th sign-in within 1 minute from one IP → 429 with `Retry-After`", "production settings with a default secret refuse to start", "every request logs one JSON line with a request id".
- **Environment-bound** (L05, L06, L10, L12): acceptance criteria that run locally — "the image builds and `/health` answers 200 inside the container", "the pipeline file runs lint + tests and fails on red", "p95 < N ms at the profile's peak concurrency", "a restore reproduces the data". These live in the system-verification phase, so the per-phase test gate stays fast. When the tool a check needs is not available, the task ships the script plus the exact command to run it, and says so.

Production-layer phases count toward the appetite like any other. When the plan does not fit, a layer that can move to `deferred` is a natural scope-hammering candidate — but the decision is recorded **upstream** in the Operational Profile (which marks the chain stale), never by silently dropping tasks here.

### Phase sizing (one agent session per phase)

Size each phase so a single AI agent can implement it in **one focused session, within one context window** — big enough to be a coherent, shippable slice, small enough to fit comfortably without overflow.

Working heuristic: a phase (parent + all its sub-phases) covers **one feature area or one foundation layer** and stays around **10–15 tasks**. Beyond that, split into more top-level phases.

- **Sub-phases count toward their parent phase's session.** A parent phase plus all its sub-phases together must still fit one session. If the total grows too large, split it into more top-level phases instead of overloading one parent.
- Prefer more, well-scoped phases over a few oversized ones. **Any number of phases is fine** as long as each is detailed enough to implement everything in the description, stories, and schema with high quality and precision.
- Keep each phase independently implementable and, where possible, independently verifiable.

### Appetite (optional budget)

The appetite is Shape Up's fixed time, variable scope, and it is **optional**: `none` is a valid answer and keeps the plan unlimited, exactly as without this section. It is one HTML-comment line on line 5, outside every phase:

- a budget → `<!-- appetite: phases=<N> agent-minutes=<M> -->` (either key may be omitted)
- no budget → `<!-- appetite: none -->`

`scripts/ralph.py` enforces it while building — it stops before a phase when the work is projected to blow through the budget, or when a session reports work outside its phase, and asks. This command enforces it while **planning**:

- **Never append a phase past the budget.** When the phases this run would add (new stories or tables upstream, gaps found in review) make the active phase count exceed the latest `phases=` value, stop and put the choice to the developer (AskUserQuestion): **hammer the scope** — mark lower-priority pending tasks `- [-]` (cut), so a phase drops out of the count, or leave the new work out; **no-go** — record the new work as `<!-- no-go: <what> -->` under the appetite lines instead of planning it; or **re-bet** — append `<!-- appetite-override: phases=<N> agent-minutes=<M> reason="<the developer's reason>" date=<YYYY-MM-DD> -->` under the appetite line. Never raise the budget without that line and its reason.
- A phase counts as **active** unless every task in it is cut (`- [-]`); done phases still count — the budget covers the whole build.
- With `none`, there is no phase limit.

### Numbering

- Top-level phases: `Phase 1`, `Phase 2`, … Sub-phases: `Phase 5.1`, `Phase 5.2`, `Phase 5.3`, … so any unit can be referenced by number when handed to an agent.
- Keep numbers **stable**; don't renumber existing phases when adding new ones.

The heading format is not a style choice — it is a **machine contract** with ralph (`scripts/ralph.py`, and the original `scripts/ralph.sh`), which executes this document phase by phase:

- `split_phases` matches top-level headings against the regex `^##[[:space:]]+Phase[[:space:]]+[0-9]+` and cuts the document into **one file — one agent session — per `## Phase N:` heading**. A phase heading that deviates (wrong level, missing number, `Phase` misspelled or translated) silently disappears from the run.
- Sub-phases **must** stay at level 3 (`### Phase N.M:`). Promoting one to `##` makes ralph split it into its own session, breaking the sizing rule that a parent and its sub-phases share one session.
- Any other level-2 heading (`## Overview`, `## Open Questions`) **ends capture**: content under it belongs to no phase and is never handed to an agent. Everything an agent needs to implement a phase must live under that phase's `## Phase N:` heading.

The self-checks in step 5 enforce this format mechanically.

### Tasks, tests, and acceptance criteria

- Every task has **acceptance criteria** — concrete, validatable conditions (states, limits, failure paths), not vague intent.
- **Business-logic tasks** (rules, calculations, state transitions, permissions, validations, workflows) **must** specify the **automated feature tests** to generate. Tests **primarily assert business rules** — the limits, states, and edge cases from the stories and schema.
- **Frontend-only tasks** (building a screen/component with no business logic) **do not require tests**, but **must** have acceptance criteria that can be validated (matches design reference, renders required elements/states, responsive/interaction behavior), plus a **Design ref** pointing at the relevant `.spec/init/design/` artifact.
- Keep every task traceable to a story (`US-x.y`), a schema table, a workflow, or a design artifact. No invented scope.
- A task that realises a production layer carries a `**Layers:**` line (`  - **Layers:** L07, L08`) next to its `**Traces:**`; the ids come from the stories it traces.
- A task that creates code a later task uses, or uses code an earlier task created, carries an `**Interfaces:**` line: `Consumes` and `Produces`, each with the **exact signature** — function or method with parameter and return types, class with its public methods, endpoint with method, path and body, table with its columns. A Consumes from an earlier task copies that task's Produces character for character. Each phase runs in a fresh agent session that sees only its own text: this line is how a later phase knows exactly what an earlier one built, and ralph's verifier marks a task incomplete when the code lacks a signature it Produces.
- Rules every phase must follow — from the description's **Constraints** and the Operational Profile (money as integer cents, every query through the repository layer, no new runtime dependency) — go once in `### Global Constraints` under the Overview, not repeated in each task. The 2–5 failure modes most likely to bite that the tests will not cover go in `### Review Focus`. ralph reads both from above Phase 1: the constraints reach every session, both reach its code reviewer.

### 4. Write the document

Write to `.spec/init/project-phases.md` (create the `.spec/init/` directories if missing). Use **exactly** this structure:

````markdown
# <Project Name> — Project Phases

<!-- inputs: project-description.md@sha256:<first 12 chars> user-stories.md@sha256:<first 12 chars> database-schema.md@sha256:<first 12 chars> -->

<!-- appetite: phases=<N> agent-minutes=<M> -->

## Overview

<1–2 paragraphs: the build strategy at a glance — foundation-first, then feature flows. Note how many phases, the MVP cut line, the appetite (or that there is none), and that phases are referenced by number when handed to agents.>

**Conventions:**
- `[ ]` pending · `[x]` done in the codebase · `[-]` cut from scope by the developer.
- Phases and sub-phases are numbered (`Phase 1`, `Phase 5.3`) for reference by AI agents.
- Business-logic tasks list the **feature tests** to generate; frontend-only tasks list validatable **acceptance criteria** and a **Design ref**.

### Global Constraints

- <a rule every phase obeys, checkable against code — from the description's Constraints or the Operational Profile>

### Review Focus

- <a failure mode likely to bite that the tests will not cover>

---

## Phase 1: <Foundation — Name>

**Goal:** <one line.> · **Depends on:** <none / Phase N> · **Covers:** <stories/tables/workflows> · **Areas:** <`folder/` or `path/file.ext`, backticked, comma-separated>

### Phase 1.1: <Sub-phase name>

- [ ] **Task:** <what to build>
  - **Acceptance criteria:**
    - <concrete, validatable condition>
    - ...
  - **Feature tests:** <`test_name` in backticks → what business rule it asserts; one per line> *(omit for frontend-only tasks; ralph checks that each named test exists, by this exact name)*
  - **Design ref:** <path under .spec/init/design/> *(only for screen/component tasks)*
  - **Traces:** <US-x.y / table / workflow>
  - **Layers:** <Lnn, Lnn> *(only for tasks that realise a production layer)*
  - **Interfaces:** Consumes <exact signature, with where it comes from> · Produces <exact signature> *(only for tasks that create or use code another task relies on)*

- [x] **Task:** <already implemented in the codebase>
  - ...

### Phase 1.2: <Sub-phase name>
...

---

## Phase 2: <Name>
...

## Open Questions

<Only if gaps remain — bullets of undecided scope/ordering. Otherwise omit this section.>
````

Rules for the document:

- **Title** = project name + `— Project Phases`.
- **Line 5** is the appetite line — `<!-- appetite: none -->` when the developer chose no budget; `appetite-override` and `no-go` lines go directly under it, never inside a phase.
- **Areas** on each phase's Goal line name the folders and files the phase is expected to change (its source package or module folders and their test folders), each in backticks, a folder ending in `/`. Derive them from the stack and layout in the project description. `ralph.py`'s scope check warns when a phase changes files outside them; a phase with no Areas is checked only for protected files.
- **Line 3** is the machine-owned **input stamp**: `<!-- inputs: project-description.md@sha256:<12 chars> user-stories.md@sha256:<12 chars> database-schema.md@sha256:<12 chars> -->`, each checksum being `sha256sum <file> | cut -c1-12` over the files as read in step 1. Refresh it on **every** run, including re-run Edits — the chain status uses it to detect drift. Never preserve a stale stamp as a "developer edit".
- Foundation phases come first; models are relationship-complete out of the foundation.
- Every phase (parent + its sub-phases) fits one agent session (see Phase sizing).
- Every task is traceable; every business-logic task has feature tests; every screen task has a design ref (or an open question if design is missing).
- Cover **everything** in the description, stories, and schema. Completeness beats brevity.

### 5. Self-checks (run until green)

After writing, run these checks. Any failure → fix the document via Edit and re-run until all pass. Never report completion with a failing check.

```bash
F=.spec/init/project-phases.md
test -f "$F"
head -1 "$F" | grep -qE '^# .+ — Project Phases$'
# line 3 input stamp present and fresh
[ "$(sed -n '3p' "$F")" = "<!-- inputs: project-description.md@sha256:$(sha256sum .spec/init/project-description.md | cut -c1-12) user-stories.md@sha256:$(sha256sum .spec/init/user-stories.md | cut -c1-12) database-schema.md@sha256:$(sha256sum .spec/init/database-schema.md | cut -c1-12) -->" ]
grep -Fq '**Conventions:**' "$F"
[ "$(grep -cE '^## Phase [0-9]+: ' "$F")" -ge 1 ]
# phase heading format is a hard contract — ralph (ralph.py, ralph.sh) splits phases by regex
# (both loops must print nothing)
grep -E '^## Phase' "$F" | grep -vE '^## Phase [0-9]+: ' || true
grep -E '^### Phase' "$F" | grep -vE '^### Phase [0-9]+\.[0-9]+: ' || true
TASKS=$(grep -cE '^- \[[ x-]\] \*\*Task:\*\*' "$F"); [ "$TASKS" -ge 1 ]   # [-] = cut, still a task
[ "$TASKS" -eq "$(grep -c '\*\*Acceptance criteria:\*\*' "$F")" ]   # every task has criteria
[ "$TASKS" -eq "$(grep -c '\*\*Traces:\*\*' "$F")" ]                # every task is traceable
# coverage: every story ID in the user-stories appendix appears in >=1 **Traces:** line
# (loop must print nothing; the ([^0-9]|$) guard keeps US-1.1 from matching US-1.10)
for id in $(grep -oE '^\| US-[0-9]+\.[0-9]+ ' .spec/init/user-stories.md | grep -oE 'US-[0-9]+\.[0-9]+' | sort -u); do
  grep -F '**Traces:**' "$F" | grep -qE "${id//./\\.}([^0-9]|$)" || echo "story not traced: $id"
done
# coverage: every table declared in the schema appears in >=1 task (loop must print nothing)
for t in $(grep -E '^Table [a-z0-9_]+ \{' .spec/init/database-schema.md | cut -d' ' -f2 | sort -u); do
  grep -qw "$t" "$F" || echo "table not covered: $t"
done
# appetite: recorded exactly once, on line 5 (a budget or `none`)
sed -n '5p' "$F" | grep -qE '^<!-- appetite: '
[ "$(grep -cE '^<!-- appetite: ' "$F")" -eq 1 ]
# with a phase budget: active phases (at least one task not cut) <= the latest phases= value
A=$(grep -E '^<!-- appetite(-override)?: ' "$F" | grep -oE 'phases=[0-9]+' | tail -1 | cut -d= -f2)
[ -z "$A" ] || [ "$(awk '/^## Phase [0-9]+: /{if(p&&(!t||l))n++;p=1;t=0;l=0;next} /^- \[/{t=1} /^- \[[ xX]\]/{l=1} END{if(p&&(!t||l))n++;print n+0}' "$F")" -le "$A" ]
# production layers: every layer the profile marks `in` is on >=1 task's **Layers:** line (loop must print nothing)
IN=$(grep -E '^\| L[0-9]{2} \|' .spec/init/project-description.md | awk -F'|' '{id=$2; gsub(/ /,"",id); d=$4; gsub(/ /,"",d); if (d=="in") print id}')
for l in $IN; do grep -E '^ *- \*\*Layers:\*\*' "$F" | grep -qw "$l" || echo "layer not covered by a task: $l"; done
# **Layers:** lines name only valid ids (must print nothing)
grep -E '^ *- \*\*Layers:\*\*' "$F" | grep -oE 'L[0-9]+' | grep -vxE 'L(0[1-9]|1[0-2])' || true
# any layer `in` -> the plan ends with a system-verification phase
[ -z "$IN" ] || grep -E '^## Phase [0-9]+: ' "$F" | tail -1 | grep -qiE 'system verification|verifica'
```

The two coverage loops are the enforcement of "cover everything": a story with no `**Traces:**` hit or a schema table mentioned nowhere in the plan means work was left unplanned. Fix by adding the missing tasks (or asking the developer) — never by deleting the story or the table from the upstream docs to silence the check.

### 6. Close out

After writing, report:

- The path written.
- Phase count, task count, and how many tasks are already `[x]` (and cut `[-]`).
- The appetite: active phases / budget and agent-minutes, or `none`; any re-bet or no-go recorded this run, with its reason.
- The production layers: each `in` layer with the phase(s) that build and verify it; each `deferred` / `n/a` layer with its reason from the profile.
- Coverage: confirm every story ID and every schema table passed the mechanical coverage loops (green), or list what was added to close the gaps.
- The MVP cut line (which phase completes the first release).
- Self-checks: all green — list any check that initially failed and how it was fixed (Red → Green).
- Any open questions still needing the developer's decision.
