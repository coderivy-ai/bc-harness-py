---
description: Interview the developer, discover the stack, and produce a structured project description at .spec/init/project-description.md
argument-hint: "[one-line idea of the project]"
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion, WebSearch
---

# init:project-description

You are helping a developer turn a rough idea into a **clear, structured project description**. 
This document is the first artifact of the project spec. It is written *before* code and becomes the shared source 
of truth for what is being built and why.

The developer's initial idea (may be empty):

```
$ARGUMENTS
```

## Your goal

Produce a single document at **`.spec/init/project-description.md`** that:

1. Sharpens the idea — turns a vague concept into concrete scope.
2. Surfaces **definition gaps** — the ambiguities and unmade decisions that would block development — and resolves them *with the developer*.
3. Structures the **tech stack** — normally discovered from the project environment, not guessed.
4. Extracts the **core concepts** (the domain vocabulary).
5. Defines the **core workflows** (the main flows the system performs).
6. Records the **operational profile** — how the system will be run, as one explicit decision for each of the twelve production layers.

## Process

### 1. Discover the environment first

Before asking anything, inspect the project so you don't ask what you can detect. Look for stack signals:

- Manifests / lockfiles: `pyproject.toml`, `requirements.txt`, `package.json`, `go.mod`, `Cargo.toml`, `Gemfile`, `pom.xml`, `*.csproj`, etc.
- Framework markers: `manage.py`, `main.py`, `next.config.*`, `nuxt.config.*`, `vite.config.*`, `docker-compose.yml`, `Dockerfile`.
- Config/env: `.env.example`, CI files, test runner config.
- Existing docs: `README*`, any files already under `.spec/`.
- Operational signals: `Dockerfile`, `docker-compose*.yml`, `Procfile`, `.github/workflows/`, `.gitlab-ci.yml`, `nginx*.conf`, `terraform/`, and monitoring / error-tracking SDKs in the manifests (Sentry, OpenTelemetry, …). A detected signal pre-fills its layer in the Operational Profile as `in` (confirm it with the developer).

Read enough to name the stack with real versions. If the directory is empty or pre-code, note that and derive the stack from the developer's stated intent instead (still confirm it).

### If the target file already exists (re-run)

Re-running this command must **update** the existing document, never rebuild it from scratch — `.spec` belongs to the developer, and manual edits there are decisions, not noise.

- Read the existing `.spec/init/project-description.md` **before** interviewing. Every decision recorded in it is source of truth.
- Interview only about **deltas**: new gaps, new scope, contradictions between the doc and what you detected in the environment. Never re-ask what the document already answers.
- Update via **Edit**, not a full rewrite. Preserve the numbering of `## Core Workflows` (`### 1.`, `### 2.` …): new workflows take the next number at the end; never renumber existing ones — downstream artifacts reference them by number in their coverage tables.
- A section, workflow, or concept the developer deleted stays deleted — restore it only if the developer explicitly confirms.
- The Operational Profile's layer decisions are decisions too: keep every row and its `Lnn` id, and change a decision only when the developer asks. A document written before this section existed gets it on its next re-run — interview only about that section (tier first).

### 2. Interview to close gaps

Understand the idea, then find what's undefined. Ask the developer about the gaps that actually matter — do not interrogate on things you can infer or that don't change the shape of the system. Focus on:

- **Purpose & audience** — who uses it, what problem it solves.
- **Scope / MVP boundary** — what is in the first version vs deferred.
- **Core domain concepts** — the nouns and rules that define the game/product/API.
- **Core workflows** — the main flows, step by step.
- **Constraints** — auth model, integrations, platform, non-goals.
- **Operational profile** — how the system will be run. Ask the **deployment tier** first (`prototype` / `internal` / `public`) and propose its default for all twelve layers (table below); then ask only for the numbers the `in` rows need (users, peak concurrency, availability target, retention and backup, compliance such as LGPD/GDPR) and for the rows the developer wants to change. Every layer ends with a decision — `in`, `deferred` or `n/a` — and `deferred`/`n/a` need a reason.

Deployment-tier defaults (every row stays editable):

| Layer | `prototype` | `internal` | `public` |
|---|---|---|---|
| L01–L04 | in | in | in |
| L05 Hosting & deploy | deferred (runs locally) | in (single host) | in (staging + production) |
| L06 CI/CD & versioning | in (tests on push) | in | in (+ release tags) |
| L07 Security | in (no default secrets, dependency audit) | in (+ headers, CORS allow-list) | in (+ threat review of auth flows) |
| L08 Rate limiting | deferred | in (login only) | in (login + API) |
| L09 Cache & CDN | deferred | deferred | in |
| L10 Load balancing & scale | deferred | deferred (stateless required) | in (load-tested) |
| L11 Observability: logs & errors | in (structured logs) | in (+ error tracking) | in (+ metrics/alerts) |
| L12 Availability & recovery | deferred | in (nightly backup + restore drill) | in (+ RPO/RTO targets) |

Use `AskUserQuestion` for discrete decisions with clear options. Ask real open questions in plain text when the answer is not a menu. Batch related questions; don't drip one at a time. Keep going until you can write each section without hand-waving. When something stays undecided, mark it explicitly as an open question rather than inventing an answer.

### 3. Write the document

Write to `.spec/init/project-description.md` (create the `.spec/init/` directories if missing). Match the developer's language. Use **exactly** this structure:

```markdown
# <Project Name> — Project Description

## Overview

<2–4 paragraphs: what it is, who it's for, the core loop/value, the MVP boundary. Bold the key ideas.>

### Key Concepts

- **<Concept>:** <definition, including rules/limits/numbers where they exist>
- ...

## Tech Stack

<A table (Layer | Technology) or grouped bullets, whichever fits. Use real detected versions. One row/line per meaningful layer: backend, frontend, database, testing, dev env, tooling, integrations.>

## Operational Profile

Deployment tier: <prototype | internal | public>

| Profile item | Value |
|---|---|
| Users | <who and how many> |
| Peak concurrency | <number, and when it happens> |
| Availability target | <e.g. 99.5% in term weeks / best effort> |
| Data retention & backup | <how long, how often> |
| Compliance | <LGPD / GDPR / none> |

| Layer | Name | Decision | Target / reason |
|---|---|---|---|
| L01 | Frontend | <in/deferred/n/a> | <target, or the reason> |
| L02 | APIs & backend logic | ... | ... |
| L03 | Database & storage | ... | ... |
| L04 | Authentication & permissions | ... | ... |
| L05 | Hosting & deploy | ... | ... |
| L06 | CI/CD & versioning | ... | ... |
| L07 | Security | ... | ... |
| L08 | Rate limiting | ... | ... |
| L09 | Cache & CDN | ... | ... |
| L10 | Load balancing & scale | ... | ... |
| L11 | Observability: logs & errors | ... | ... |
| L12 | Availability & recovery | ... | ... |

## Core Workflows

### 1. <Workflow Name>

<Numbered steps or prose describing the flow. Include request/response examples in fenced code blocks where the workflow is an API. Be concrete about rules, limits, and edge cases.>

### 2. <Workflow Name>
...
```

Rules for the document:

- **Title** = project name + `— Project Description`.
- **Overview** carries the "what & why"; **Key Concepts** is the domain glossary; **Tech Stack** is concrete and detected; **Core Workflows** is the numbered list of main flows.
- Prefer specific numbers, limits, and rules over vague description. If the domain has quantities (counts, tiers, scoring), state them.
- Keep every claim traceable to something the developer confirmed or you detected. No invented features.
- **Operational Profile** — all twelve layer rows, in order, with these exact ids and names (they are the shared vocabulary of the init chain; never rename or renumber them):
  `L01 Frontend` · `L02 APIs & backend logic` · `L03 Database & storage` · `L04 Authentication & permissions` · `L05 Hosting & deploy` · `L06 CI/CD & versioning` · `L07 Security` · `L08 Rate limiting` · `L09 Cache & CDN` · `L10 Load balancing & scale` · `L11 Observability: logs & errors` · `L12 Availability & recovery`.
  Decision is `in`, `deferred` or `n/a`. An `in` row states a concrete target, and **L08, L10 and L12 state a number** when `in` (a limit, a latency at a concurrency, a recovery objective); a `deferred` row states the trigger to revisit it; an `n/a` row states why the layer does not exist in this system. **L07 Security is never `n/a`** — at most `deferred`, with the reason. The profile items are a table (not `- **…:**` bullets, which the Key Concepts coverage of `init:database-schema` would read as concepts).
- If gaps remain unresolved, add a short `## Open Questions` section at the end listing them. Otherwise omit it.

### 4. Self-checks (run until green)

After writing, run these checks. Any failure → fix the document via Edit and re-run until all pass. Never report completion with a failing check.

```bash
F=.spec/init/project-description.md
test -f "$F"
head -1 "$F" | grep -qE '^# .+ — Project Description$'
grep -Fq '## Overview' "$F"
grep -Fq '### Key Concepts' "$F"
grep -Fq '## Tech Stack' "$F"
grep -Fq '## Core Workflows' "$F"
[ "$(grep -cE '^### [0-9]+\. ' "$F")" -ge 1 ]      # >=1 numbered workflow
[ "$(grep -cE '^- \*\*[^*]+:\*\*' "$F")" -ge 1 ]   # >=1 key concept entry
# --- Operational Profile (loops and awk lines must print nothing)
grep -Fq '## Operational Profile' "$F"
grep -qE '^Deployment tier: (prototype|internal|public)' "$F"
for k in 'Users' 'Peak concurrency' 'Availability target' 'Data retention & backup' 'Compliance'; do
  grep -qF -- "| $k |" "$F" || echo "missing profile item: $k"
done
[ "$(grep -cE '^\| L(0[1-9]|1[0-2]) \|' "$F")" -eq 12 ]                        # twelve layer rows
[ "$(grep -oE '^\| L(0[1-9]|1[0-2]) \|' "$F" | sort -u | wc -l)" -eq 12 ]      # each id once
grep -E '^\| L[0-9]{2} \|' "$F" | awk -F'|' '{id=$2; gsub(/ /,"",id); d=$4; gsub(/ /,"",d); t=$5; gsub(/^ +| +$/,"",t);
  if (d!="in" && d!="deferred" && d!="n/a") print "bad decision: " id " (" d ")";
  if (t=="" || t ~ /^\.\.\.$/) print "empty target/reason: " id;
  if (id=="L07" && d=="n/a") print "L07 Security cannot be n/a"}'
grep -E '^\| L(08|10|12) \|' "$F" | awk -F'|' '{id=$2; gsub(/ /,"",id); d=$4; gsub(/ /,"",d); if (d=="in" && $5 !~ /[0-9]/) print "unquantified: " id}'
```

### 5. Close out

After writing, report:

- The path written.
- A 3–5 line summary of the project as captured.
- The Operational Profile in one line: the tier, and the layers that are `in`, `deferred` and `n/a`.
- Self-checks: all green — list any check that initially failed and how it was fixed (Red → Green).
- Any open questions still needing the developer's decision.
