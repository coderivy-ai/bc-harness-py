# Proposal — the 12 production layers in the `/init` chain

_Status: **implemented in 0.4.0** (2026-11-05) · `commands/init/{project-description,user-stories,database-schema,project-phases}.md`, `scripts/check-init-drift.sh`, READMEs. §11 records what changed from the proposal while implementing._

## 1. Why

*IA Generativa no Desenvolvimento de Software* (CEIA-UFG) contrasts what a prototype sees — **frontend and backend** — with what production demands: **12 layers**, the lower ten of which it calls "the invisible stack" and names as where the 89% lives (p. 9): the 89% of a developer's time that is not spent writing code, which takes 11% (p. 8). Its next point (p. 10) is that productivity is a property of the whole cycle: every stage can be green — tests pass, review approves — and production still breaks, because **the scope that was evaluated was smaller than the system**.

bc-harness today plans and verifies the prototype column very well, and leaves the invisible stack to chance:

| Layer | Today |
|---|---|
| Frontend · APIs & backend · Database & storage | covered by the chain (stories, DBML, phases, contracts) |
| Authentication & permissions | functional only (roles, "who can do what"); no hardening |
| Hosting & deploy · CI/CD · Security · Rate limiting · Cache & CDN · Load balancing & scale · Observability · Availability & recovery | not asked, not planned, not checked — at most documented by `/ai-context` if the code already has them |

**Evidence from the College Harness build** (24 accepted phases, 197 + 209 green tests): the API shipped with no CORS (the web client could not call it — found only in a real browser), `jwt_secret = "change-me-in-production"` as a default, no throttling on login, no logging configuration, no Dockerfile, no CI pipeline, no backup. None of it was a bug in a phase; none of it was in any phase.

The fix belongs where intent enters the chain: if the description does not say how the system will be operated, the stories cannot state it testably, and the phases have nothing to build or verify.

## 2. Design

1. **A fixed, stack-agnostic vocabulary of 12 layers with stable IDs `L01`–`L12`.** The harness names *concerns*, never tools — consistent with "language, framework and conventions come from the project".
2. **Every layer gets an explicit decision**, never a blank:
   - `in` — part of this build, with a concrete target;
   - `deferred` — not now, with a trigger ("revisit above 5,000 users") — Shape Up's no-go;
   - `n/a` — does not apply, with the reason ("CLI tool: no frontend").
3. **Intent → criteria → tasks**, one hop per command, exactly like the chain already works: the **description** records the decisions (the Operational Profile), the **stories** turn each `in` layer into testable acceptance criteria, the **phases** build and verify them.
4. **Mechanical coverage**, the same pattern as the existing loops (workflows → stories; stories and tables → phases): every `in` layer must reach at least one story and at least one task. A `deferred`/`n/a` layer needs no work — but its reason is required.
5. **No interview fatigue**: one question — the *deployment tier* — proposes a full default profile; the developer only corrects the rows that differ. Existing infrastructure detected in the repo (Dockerfile, CI files, monitoring SDKs) pre-fills the rows.
6. **Works with the appetite**: production layers are where discovered work hides. Moving a layer to `deferred` is the natural way to hammer the scope at planning time, and it is written down instead of forgotten.

## 3. The 12 layers

| ID | Layer | What `in` means | Typical testable criterion | How it is verified |
|---|---|---|---|---|
| L01 | Frontend | a UI the users operate | every screen renders its pending / empty / error / success states | component tests |
| L02 | APIs & backend logic | the server-side rules and endpoints | business rules return the specified status and body | integration tests |
| L03 | Database & storage | persistent data and files | migrations apply from zero; models match migrations (no drift) | test + `alembic check`-style command |
| L04 | Authentication & permissions | who can sign in and do what | wrong role → 403; deactivated user → 401 | integration tests |
| L05 | Hosting & deploy | a repeatable way to run it outside the dev machine | the image builds; the container answers `/health` | local check (system phase) |
| L06 | CI/CD & versioning | every change is checked and identifiable | the pipeline runs lint + tests on every push and fails on red; releases are tagged | pipeline file + local dry run |
| L07 | Security | the app is not trivially attackable | no default secrets in production (refuses to start); dependency audit has no high findings; security headers / CORS allow-list set | tests + audit command |
| L08 | Rate limiting | abuse and brute force are bounded | login: 6th attempt within 1 min from one IP → 429 with `Retry-After` | integration test |
| L09 | Cache & CDN | repeated reads are cheap | catalogue GET sends `Cache-Control: max-age=60`; static assets fingerprinted | tests |
| L10 | Load balancing & scale | it survives the expected peak | stateless API (no in-process session state); p95 < N ms at the stated peak concurrency | load-test script with a threshold (system phase) |
| L11 | Observability: logs & errors | failures are visible and traceable | one structured log line per request with a request id; unhandled errors logged with stack and returned as a generic 500 | tests |
| L12 | Availability & recovery | data survives incidents | nightly backup; a restore of that backup reproduces the data (drill); RPO/RTO stated | backup + restore test (system phase) |

**Deployment-tier defaults** (proposed in the interview; every row stays editable):

| Layer | `prototype` | `internal` | `public` |
|---|---|---|---|
| L01–L04 | in | in | in |
| L05 Hosting & deploy | deferred (runs locally) | in (single host) | in (staging + production) |
| L06 CI/CD & versioning | in (tests on push) | in | in (+ release tags) |
| L07 Security | in (no default secrets, dependency audit) | in (+ headers, CORS allow-list) | in (+ threat review of auth flows) |
| L08 Rate limiting | deferred | in (login only) | in (login + API) |
| L09 Cache & CDN | deferred | deferred | in |
| L10 Load balancing & scale | deferred | deferred (stateless required) | in (load-tested) |
| L11 Observability | in (structured logs) | in (+ error tracking) | in (+ metrics/alerts) |
| L12 Availability & recovery | deferred | in (nightly backup + restore drill) | in (+ RPO/RTO targets) |

## 4. Change 1 — `/init:project-description`

**Discovery (step 1)** — also look for operational signals: `Dockerfile`, `docker-compose*.yml`, `.github/workflows/`, `.gitlab-ci.yml`, `Procfile`, `nginx*.conf`, `terraform/`, monitoring/error SDKs in the manifests (Sentry, OpenTelemetry, …). A detected signal pre-fills its row as `in`.

**Interview (step 2)** — one new focus item:

> - **Operational profile** — how the system will be run. Ask the **deployment tier** first (`prototype` / `internal` / `public`) and propose its default for all twelve layers; then ask only for the numbers the `in` rows need (users, peak concurrency, availability target, retention and backup, compliance such as LGPD/GDPR) and for the rows the developer wants to change. Every layer ends with a decision — `in`, `deferred` or `n/a` — and `deferred`/`n/a` need a reason.

**Template (step 3)** — a new section between `## Tech Stack` and `## Core Workflows`. It uses a table, never `### N.` headings, so the workflow numbering and its coverage loop are untouched:

```markdown
## Operational Profile

Deployment tier: <prototype | internal | public>

| Profile item | Value |
|---|---|
| Users | <who and how many> |
| Peak concurrency | <number and when it happens> |
| Availability target | <e.g. 99.5% in term weeks / best effort> |
| Data retention & backup | <how long, how often> |
| Compliance | <LGPD / GDPR / none> |

| Layer | Name | Decision | Target / reason |
|---|---|---|---|
| L01 | Frontend | in | <what> |
| ... (all twelve, in order) |
| L12 | Availability & recovery | in | <backup frequency, restore drill, RPO/RTO> |
```

Rules: all twelve rows, in order, IDs never renumbered; `in` rows state a concrete target, and **L08, L10 and L12 state a number** when `in` (a limit, a latency/concurrency, a recovery objective); `deferred` rows state their trigger, `n/a` rows their reason. Undecided → `## Open Questions`, never a guessed decision.

**Re-run** — layer decisions are decisions (keep them; interview only about changes). A changed decision changes the file's hash, so `/init` reports the stories and phases stale — the existing mechanism carries the change downstream.

**Self-checks (step 4)** — added to the existing list (tested on sample documents):

```bash
grep -Fq '## Operational Profile' "$F"
grep -qE '^Deployment tier: (prototype|internal|public)' "$F"
for k in 'Users' 'Peak concurrency' 'Availability target' 'Data retention & backup' 'Compliance'; do
  grep -qF -- "| $k |" "$F" || echo "missing profile item: $k"
done
[ "$(grep -cE '^\| L(0[1-9]|1[0-2]) \|' "$F")" -eq 12 ]                         # twelve layer rows
[ "$(grep -oE '^\| L(0[1-9]|1[0-2]) \|' "$F" | sort -u | wc -l)" -eq 12 ]       # each id once
# decision in|deferred|n/a and a non-empty target/reason (must print nothing)
grep -E '^\| L[0-9]{2} \|' "$F" | awk -F'|' '{id=$2; gsub(/ /,"",id); d=$4; gsub(/ /,"",d); t=$5; gsub(/^ +| +$/,"",t);
  if (d!="in" && d!="deferred" && d!="n/a") print "bad decision: " id; if (t=="") print "empty target/reason: " id}'
# quantified layers (must print nothing)
grep -E '^\| L(08|10|12) \|' "$F" | awk -F'|' '{id=$2; gsub(/ /,"",id); d=$4; gsub(/ /,"",d); if (d=="in" && $5 !~ /[0-9]/) print "unquantified: " id}'
```

## 5. Change 2 — `/init:user-stories`

- **Persona** — when any of L05, L06, L11 or L12 is `in`, `**User Types:**` gains an **Operator** (the person who deploys, monitors and restores the system), unless the description already names one (e.g. the secretary also operates it).
- **A new feature area, `## N. Operations & Quality`** (next free number, IDs stable), holding the stories of the `in` layers that the functional stories do not already cover — typically L05–L12. L01–L04 are normally covered by the feature stories themselves.
- **A `**Layers:**` line**, right after the persona triple, on every story that realises a layer: `**Layers:** L08, L07`. Functional stories carry it too where they realise L01–L04 (e.g. the sign-in story → `L04`).
- **Acceptance criteria follow the same rule as every story — concrete and testable** (see the "Typical testable criterion" column above). The interview's *Acceptance edge cases* focus extends to these layers: limits, failure paths, recovery paths.
- **Coverage check (layers → stories)**, the twin of the existing workflows → stories table: every `in` layer is **Covered** by ≥ 1 story; `deferred`/`n/a` layers are listed with the description's reason and need no story.

```bash
IN=$(grep -E '^\| L[0-9]{2} \|' .spec/init/project-description.md | awk -F'|' '{id=$2; gsub(/ /,"",id); d=$4; gsub(/ /,"",d); if (d=="in") print id}')
for l in $IN; do grep -E '^\*\*Layers:\*\*' "$F" | grep -qw "$l" || echo "layer not covered by a story: $l"; done
```

Example (College Harness, `internal` tier):

```markdown
### US-9.1: Throttle sign-in attempts
**As a** secretary
**I want to** repeated failed sign-ins from one address to be slowed down
**So that** accounts cannot be brute-forced
**Layers:** L08, L07

**Acceptance Criteria:**
- [ ] The 6th sign-in attempt within 1 minute from the same IP returns 429 with a `Retry-After` header
- [ ] The limit resets after the window; successful sign-ins are not counted
- [ ] Throttled attempts are logged with the IP and the email, never the password

**Expected Result:** Guessing a password by brute force is impractical, and attempts are visible in the logs.
```

## 6. Change 3 — `/init:project-phases`

**Inputs** — the Operational Profile and the Operations & Quality stories, like every other part of the description and stories.

**Phasing rules** — extend *Foundation first, always*:

1. **Operations foundation (early, after the database and models):** the cheap-early, expensive-late layers — CI pipeline (L06), configuration and secrets with no production defaults (L07), structured logging and the error envelope (L11), a health endpoint. Page 9's advice: instrument from day one.
2. **Feature flows** as today — tasks that realise a layer carry `**Layers:**` (e.g. the login task → `L04, L08`).
3. **Production readiness (late):** deploy artefacts (L05), hardening and audit (L07), caching (L09), backup and restore (L12), statelessness (L10).
4. **System verification (last phase):** the answer to page 10 — checks over the *assembled* system, not a phase's diff: start the whole stack, run scripted journeys per persona across frontend and API, run the load test against the L10 threshold, run the backup → restore drill for L12, and a read-only **layer review** task that walks all twelve rows of the profile and reports, per layer, the evidence in the code (or the gap).

**Tasks** — a `**Layers:**` line (like `**Traces:**`) on every task that realises a layer. Verifiable layers (L04, L07, L08, L09, L11) get **feature tests** like any business rule; environment-bound layers (L05, L06, L10, L12) get acceptance criteria that run locally ("the image builds and `/health` answers 200 inside the container") and land in the system-verification phase, so gate 2 stays fast.

**Appetite** — the operations phases count toward `phases=` like any other. When the plan does not fit, the first scope-hammering candidates are layers that can move to `deferred` — recorded upstream in the description (which then marks the chain stale), never silently dropped.

**Self-checks (step 5)** — added:

```bash
IN=$(grep -E '^\| L[0-9]{2} \|' .spec/init/project-description.md | awk -F'|' '{id=$2; gsub(/ /,"",id); d=$4; gsub(/ /,"",d); if (d=="in") print id}')
for l in $IN; do grep -E '^ *- \*\*Layers:\*\*' "$F" | grep -qw "$l" || echo "layer not covered by a task: $l"; done
[ -z "$IN" ] || grep -qiE '^## Phase [0-9]+: .*(system verification|verifica)' "$F" || echo "no system-verification phase"
```

**Close out** — a layer table: `in` layers with their phase(s), `deferred`/`n/a` layers with the reason.

## 7. Knock-on changes

- **`/init:database-schema`** — reads the profile: a layer that needs persistence (rate-limit counters, audit, job queues, backup metadata) gets a table, or a `## Notes & Conventions` line saying where it lives instead (e.g. "rate-limit counters in Redis, not in the database"). No new self-check; the existing table → phase coverage still applies.
- **`/init` router** — unchanged; staleness already propagates a changed profile.
- **`scripts/check-init-drift.sh`** — the layer vocabulary (the twelve `Lnn | Name` pairs) is duplicated in three commands; add one anchor per pair across `DESC`, `STORIES` and `PHASES` so a renamed layer in one file fails the check.
- **`/plan`** (follow-up) — its SPEC already has quantified `RNF-XX`; map each RNF to a layer ID and have the planner apply the same `**Layers:**` coverage for the layers a feature touches.
- **ralph gates** (follow-up, separate proposal) — a *security gate* (dependency audit + static scan) and a *system gate* that runs the system-verification checks; today they run as phase tasks.

## 8. Migrating an existing project (College Harness)

1. `/init` → `project-description.md` lacks the Operational Profile → re-run `/init:project-description`: it interviews **only** about the new section (tier first, then numbers and corrections).
2. The description's hash changes → `/init` reports `user-stories.md` stale → the re-run adds the Operator persona and the **Operations & Quality** area, and tags existing stories with `**Layers:**`.
3. `project-phases.md` stale → the re-run appends phases (e.g. *Phase 15: Operations foundation*, *Phase 16: Production readiness*, *Phase 17: System verification*); phases 1–14 keep their numbers; the appetite check applies to the appended phases.

With an `internal` tier, the profile would have turned every finding of §1 into a planned, tested task: CORS allow-list and no default JWT secret (L07), login throttling (L08), structured logs (L11), a container and `/health` check (L05), a CI pipeline (L06), nightly backup with a restore drill (L12) — and the system-verification phase would have caught the missing CORS by running the two halves together, before a human did.

## 9. Risks and open questions

- **Interview length** — mitigated by the tier defaults; measure on a real run that the operational batch stays one or two questions.
- **Over-engineering prototypes** — `deferred` is a first-class answer and the `prototype` tier defers most layers; the cost is one table, not tasks.
- **Environment-bound checks** — containers, load tests and restore drills need tools (Docker, a load tool) the agent's environment may lack; they live in the system-verification phase and fall back to "script + instructions" when the tool is absent (to be decided: does `/prepare` detect Docker?).
- **Checks verify presence, not quality** — the loops prove every `in` layer reaches a story and a task; the layer-review task and the human review remain the quality gate.
- **Open:** should `n/a` be allowed for L07 (Security)? Proposal: no — L07 can be `deferred` with a reason, never `n/a`.
- **Open:** where the Operator persona lives when the product has no admin role (CLI tools, libraries) — likely `n/a` for L05/L11/L12 and no persona.

## 10. Implementation plan (if approved)

1. `commands/init/project-description.md` — discovery signals, interview item, template section, rules, self-checks.
2. `commands/init/user-stories.md` — Operator persona rule, Operations & Quality area, `**Layers:**` line, layer coverage check and table.
3. `commands/init/project-phases.md` — phasing rules (operations foundation, production readiness, system verification), `**Layers:**` on tasks, appetite note, self-checks, close-out table.
4. `commands/init/database-schema.md` — read the profile; persistence note rule.
5. `scripts/check-init-drift.sh` — twelve vocabulary anchors.
6. READMEs (EN + pt-BR) — a section on the Operational Profile.
7. **Validation:** run the self-check snippets on good/bad samples (done for this proposal: the good sample passes silently; the bad one reports a missing profile line, 11 rows, an invalid decision, an empty reason, an unquantified L08 and two layers with no task); then a real re-run of the chain on College Harness as the end-to-end test.
8. Version 0.4.0 (a new section in every generated description — a visible change for existing projects).

## 11. Implementation notes (0.4.0)

What changed from the proposal while implementing it, and why:

- **Profile items are a table, not bullets.** `init:database-schema` lists Key Concepts with `grep '^- \*\*…:\*\*'`; profile bullets such as `- **Users:** …` would have been read as concepts needing tables. The items (`Users`, `Peak concurrency`, `Availability target`, `Data retention & backup`, `Compliance`) are rows of a `Profile item | Value` table, preceded by a `Deployment tier: <prototype|internal|public>` line.
- **L07 Security is never `n/a`** (the open question of §9): at most `deferred`, with the reason. Enforced by the description's self-check.
- **The system-verification phase is titled in the plan's language** (`System verification`, `Verificação do sistema`, …); the check accepts `system verification|verifica`. Because phase numbers never change, a re-run that appends phases after it also appends a new system-verification phase at the end.
- **Vocabulary guard.** The twelve `Lnn Name` pairs appear verbatim in the description, stories and phases commands; `check-init-drift.sh` has one anchor per pair (renaming a layer in one file fails the check — tested).
- **Validation done:** every self-check line was extracted verbatim from the command files and run on a correct sample (passes silently) and on a broken one, which reported each seeded error — missing profile item, missing tier line, 11 rows / missing id, `L07` as `n/a`, unquantified `L08`, an invalid id `L13` on a `**Layers:**` line, a layer with no task, and a plan whose last phase is not the verification phase.
- **Not done (follow-ups):** ~~`/plan` mapping of `RNF-XX` to layer ids~~ (done in 0.10.0, §12); ralph security and system gates; `/prepare` detection of Docker for the environment-bound checks; a real re-run of the chain on College Harness as the end-to-end test.

## 12. `/plan` checks every feature (0.10.0)

Until 0.10.0 only the init chain asked about the layers, once per project, so a feature planned later could add a public endpoint with nobody deciding its rate limiting or logging, and a project prepared from existing code (`/ai-context` → `/prepare` → `/plan`) never met the layers at all.

- **Router (`commands/plan.md`, "Production layers").** §1 lists the layers the feature touches, from signals in the description and ACs (an endpoint → L02, L07, L08, L11; stored data → L03, L12; …). At the §3 checkpoint, in the same batch as the ACs and the appetite, each touched layer is decided: by the Operational Profile when one exists (`in` → a drafted AC from its target, tagged `(drafted, Lnn)`; `deferred`/`n/a` → its reason), otherwise by the developer (**in for this feature** / **not now** / **n/a**, with a reason). A feature may decide differently from the profile; `/plan` never edits the profile.
- **Specifier.** Each layer AC becomes a RIGID requirement with the layer id after its id (`RNF-02 (L08)`, `RF-04 (L07, L11)`), and the SPEC gets a `### Production Layers` table (one row per touched layer). It never changes a decision; a requirement touching an undecided layer gets a `[NEEDS CLARIFICATION]` marker.
- **Planner.** Every `in` layer is realised by ≥ 1 task, tagged `**Layers**:` in PLAN and `Camadas:` in PHASES; PLAN gets a `## Production Layers` table (layer → tasks / reason).
- **Clarifier.** A requirement that plainly touches a layer the table omits is a `Gap` question.
- **Checks on disk** (router §5 and §7): for each `in` layer, a tagged requirement in the SPEC (`^- (RF|UI|RNF)-N (… Lnn …)`), a `**Layers**:` task in PLAN and a `Camadas:` line in PHASES. Run on a correct sample (silent) and a broken one (each missing layer reported); a first version of the SPEC pattern missed multi-layer tags such as `(L07, L11)` and was fixed.
- **Not done:** a live `/plan` run on a real project (the checkpoint needs the interactive question batch).
