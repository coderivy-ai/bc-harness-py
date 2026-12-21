# superpowers vs bc-harness-py — gap analysis and addition plan

Written 2026-12-21. Compared: `GitHub/superpowers/` (obra/superpowers 7.1.0, MIT, Jesse Vincent)
and bc-harness-py 0.13.0. Status: **0.14.0, 0.15.0 and 0.16.0 implemented (2026-12-21)**; the worktree guide (G9) and the deferred items remain.
Decisions taken for 0.14.0: the branch guard stops (not only warns); `--fix-model` applies to
the last attempt only; the guard covers `main` and `master` only (not the remote's default branch).

## 1. The two designs in one paragraph each

**superpowers** is a library of auto-triggered *process skills* (a SessionStart hook injects
`using-superpowers`, which tells the agent to load a skill before any action). The pipeline is
brainstorming → design doc → writing-plans → subagent-driven-development (or inline
executing-plans) → whole-branch review → finishing-a-development-branch, with TDD,
systematic-debugging and verification-before-completion as cross-cutting disciplines. Everything
runs **inside one agent session**: the controller agent dispatches implementer and reviewer
subagents and keeps a ledger file so it survives compaction. All enforcement is prompt discipline
(iron laws, rationalization tables) plus small bash helpers (`task-brief`, `review-package`,
`task-done`).

**bc-harness-py** is command-driven: `/init:*` and `/plan` write a spec chain (GEARS, RIGID/FLEXIBLE,
12 production layers), `/prepare` audits readiness, `/ai-context` keeps AGENTS context, and
**ralph.py runs outside Claude Code**, one fresh `claude -p` session per phase, with gates the
orchestrator runs itself: gate 2 suite (with baseline), gate 2b named tests, gate 3 independent
verifier, scope check / deny hook, appetite and cost cap, per-phase commits, `--summary`.

## 2. What bc-harness-py already does better (keep, don't copy)

| bc-harness-py | superpowers equivalent |
|---|---|
| Gates run by an external process (suite, named tests, baseline) — the agent cannot talk its way past them | Prompt rules ("evidence before claims"); `task-done` runs tests but the agent decides to call it |
| Appetite + cost cap, cost/tokens per phase and plan | none (model-tier advice only) |
| Scope check + `--scope-check deny` hook | none |
| Spec chain, GEARS, production layers, contracts | design doc, free form |
| Fresh session per phase by construction (no compaction problem) | ledger file to survive compaction |
| venv-guard, `/prepare` readiness audit, `/ai-context` | none |

Conclusion: superpowers' *verification* and *fresh-context* ideas are already covered, more
strongly, by ralph's architecture. What superpowers has that we lack is mostly **judgement
quality**: code review, decision trail, debugging discipline, and better-specified plans.

## 3. Gaps found, with an assessment

Rating: **value** to bc-harness users / **cost** to build and document (docs live in both the
Office files and the HTML sources, so every user-visible change has a doc cost).

| # | superpowers feature | Gap in bc-harness-py | Value | Cost | Verdict |
|---|---|---|---|---|---|
| G1 | Task review: spec compliance **+ code quality**, Critical/Important/Minor with `file:line`, fix loop on Critical/Important, minors deferred (`subagent-driven-development`, `task-reviewer-prompt.md`) | Gate 3 only asks "is each task implemented?". Nothing judges quality: duplication, swallowed errors, tests that assert nothing, over-building | High | Medium | **Add** (gate 4) |
| G2 | Decision ledger: `Ruling: <decided> — <why> — <cost if wrong>`, all rulings listed in the final message | The agent's silent deviations from the plan are invisible; only `RALPH-DISCOVERED` (not built) is collected | High | Low | **Add** |
| G3 | Fix-loop memory and escalation: the report file carries what was tried; rounds 4–5 go to a more capable model; after 3 failed fixes, question the architecture (`fix-loop.md`, `systematic-debugging`) | A fix cycle is a fresh session that sees only the latest failure, not what earlier cycles tried; same model every attempt (`MAX_RETRIES = 2`) | High | Low | **Add** |
| G4 | Root-cause debugging rules (reproduce, one hypothesis, one change, no symptom patches) | `RETRY_TEMPLATE` says "fix what is needed" | Medium | Very low | **Add** (prompt text, with G3) |
| G5 | Never commit on main/master without explicit consent (`executing-plans`, `using-git-worktrees`) | ralph commits each phase on whatever branch is checked out | Medium (workshop participants) | Very low | **Add** |
| G6 | Whole-branch final review on the most capable model, with "Declined to judge" list and one fix wave | No review of the feature as a whole | Medium | Low once G1 exists | **Add** (opt-in, reuses G1) |
| G7 | Plan quality: per-task **Interfaces** (Consumes/Produces, exact signatures), **Global Constraints**, **Review Focus** (untested failure modes most likely to bite), planner self-review (type consistency, proportion) (`writing-plans`) | Planner lists files/tests/dependencies but not the signatures later phases rely on; ralph's prompt asks for "names exactly as the phase describes" without a structured place for them | Medium-high | Medium (planner + `/init:project-phases` + disk checks) | **Add** |
| G8 | Approaches step: 2–3 ways to build it, trade-offs, pick one, before writing the design; goals / non-goals / anti-goals (`brainstorming`) | `/plan` goes from the confirmed description straight to the SPEC; alternatives are never recorded | Medium | Low (router + specifier text) | **Add** |
| G9 | Worktree isolation recipe (detect existing isolation, native tool first, `.worktrees/` ignored, clean baseline) | Already an open item (handoff §5.5) | Medium | Low (docs) | **Add as docs**, using this recipe adapted to Windows/venv |
| G10 | TDD iron law (watch the test fail first) | Prompt doesn't ask for test-first; gate 2b checks the tests exist, not that they can fail | Medium | Low as prompt text; high as a mechanical check | **Prompt text only now**; mechanical RED check deferred (see §5) |
| G11 | receiving-code-review (verify a finding before applying it, push back with reasons) | Only relevant once G1 exists | Low alone | Very low | **Fold into G1's fix prompt** |
| G12 | finishing-a-development-branch (menu: merge / PR / keep; never delete uncommitted files) | Final report ends without next-integration guidance | Low | Very low | Optional one line in the final report |
| G13 | diagnosing-superpowers (7 parallel analysts over session transcripts, cited `path:line`) | `--summary` + the Desktop two-window routine cover the same need lightly | Low-medium | Medium | **Defer** |
| G14 | Auto-trigger via SessionStart hook, rationalization tables, visual companion, 15-harness portability, parallel agents | Different philosophy (explicit commands, Claude Code only, sequential phases) | — | — | **Don't add** |

## 4. Plan

Three releases, smallest risk first. Each follows the usual routine (handoff §5.0): red tests
first in `test_ralph_py.py`, bump both manifests, README "New in", tag, then the docs.

### 0.14.0 — decision trail, smarter fix cycles, branch guard (G2, G3, G4, G5, G10-text)

1. **`RALPH-RULING:` protocol (G2).** `PROMPT_TEMPLATE` gets a section: when the agent departs
   from the phase text (a name, an interface, a value, a skipped approach), write
   `RALPH-RULING: <what I decided> — <why> — <cost if wrong>`. ralph collects them like
   `RALPH-DISCOVERED` (live progress, phase log, `.phases/rulings.md`, `_summarize_events`,
   final report section "Rulings the agent made"). No gate: it's a trail, never a failure.
2. **Fix-cycle memory (G3).** `RETRY_TEMPLATE` gains "What earlier attempts tried": the
   `RALPH-FIX` lines and gate verdicts of every earlier attempt of this phase (already in the
   `.jsonl` since 0.8.0). Add the root-cause rules (G4): reproduce first, one hypothesis, one
   change, never edit a test to make it pass unless the test is wrong (say so with a ruling).
3. **Escalation (G3).** `--fix-model MODEL` / `RALPH_FIX_MODEL`: model of the **last** fix
   attempt (default: unset = same as `--model`). Startup line shows it.
4. **Branch guard (G5).** Before phase 1, if git is on and the branch is `main`/`master`
   (or the remote default), stop with the command to create a branch; `--allow-main` /
   `RALPH_ALLOW_MAIN=1` overrides. A non-interactive stop, no prompt (the user dislikes them).
5. **Test-first text (G10).** One rule in `PROMPT_TEMPLATE`: write each named test first and run
   it; a test that passes before the code exists tests nothing — fix the test.
6. Tests: `Rulings` (collected, in report and summary), `FixMemory` (2nd/3rd attempt prompt holds
   earlier RALPH-FIX lines), `FixModel` (last attempt gets `--model X`), `BranchGuard`.

### 0.15.0 — gate 4, code review (G1, G6, G11)

**Implemented 2026-12-21**, as planned, with these choices: default `--review warn` (to revisit after a
live run); in `fix` mode the review's fix cycle is one of the phase's three attempts, so it runs gates
2-3 again before the re-review (rather than a separate cycle outside the attempt budget), and on the last
attempt findings are only reported; the re-review reads the whole phase diff again with the earlier
findings listed first; a reviewer with no verdict is retried once, then the phase goes on unreviewed;
the reviewer reuses the verifier's tools and `--verify-access`. Findings: `.phases/reviews.md`.
Tests `ReviewGate` (17) and `FinalReview` (4); the older tests run with `RALPH_REVIEW=off`.

1. **Review package.** After gate 2/2b/3 pass, ralph writes `.phases/review/phase-N.diff`:
   commit list, `git diff --stat`, `git diff -U10` over the phase's own paths (the snapshot diff
   `git_commit` already computes), so the reviewer reads one file.
2. **`REVIEW_TEMPLATE`** adapted from superpowers' task reviewer (MIT; credit in the README):
   inputs = phase text, the diff file, the agent's RALPH-RULING lines; outputs one parsable line
   per finding, `REVIEW: CRITICAL|IMPORTANT|MINOR <file:line> — <what> — <why>`, then
   `REVIEW-VERDICT: APPROVED|NEEDS-FIXES`. Includes "plan-mandated" labelling, "don't trust the
   report", no full-suite runs, no subagents, read-only (same access choices as gate 3, default
   `shell`, settled).
3. **`--review off|warn|fix`** (default `warn` to start; decide default after a live run):
   `warn` logs findings and lists them in the final report; `fix` sends Critical/Important to a
   fix cycle (the receiving-code-review rules in its prompt: verify each finding, fix or rebut
   with `RALPH-RULING`), then one scoped re-review of the fix diff; after that, open findings are
   reported, never looped again. Minors only go to the report.
   `--review-model` (default sonnet, like the verifier).
4. **Cost.** The review session's cost goes into the phase cost and the appetite (0.12.0 code).
5. **Final review (G6)** `--final-review`: when the run completes the last pending phase, one
   review over `merge-base..HEAD` with the "Declined to judge" list; findings only reported
   (no automatic fix wave — the developer decides; keeps the run predictable).
6. Tests: `ReviewGate` (verdict parsing, warn vs fix, cap of one re-review, cost added),
   fake claude extended to emit REVIEW lines.

### 0.16.0 — better plans (G7, G8)

**Implemented 2026-12-21**, as planned, with these choices: the router drafts the approaches and the three
lists at the §3 checkpoint (as it drafts ACs) and the specifier records them in SPEC.md (`## Approaches`,
`## Goals and non-goals`); anti-goals become Global Constraints; PHASES.md carries `### Global Constraints`
and `### Review Focus` above Phase 1 (level 3, since only `## Phase N:` is allowed at level 2), and ralph
reads them there (`plan_sections`, also `##` for `/init:project-phases`, whose Overview gets both sections
and whose tasks get an optional `**Interfaces:**` line); constraints go to every implementation prompt,
constraints + focus + no-gos to the gate 4 reviewer; the verifier treats a missing Produces signature as
INCOMPLETE. Tests `PlanHeader` (6).

1. **Approaches (G8).** `/plan` step 3 checkpoint adds: 2–3 approaches with trade-offs and a
   recommendation (asked in the same question batch), and goals / non-goals / anti-goals.
   The specifier writes `## Approaches` (chosen + rejected, why) and `## Non-goals` into SPEC.md;
   non-goals become `<!-- no-go: … -->` lines in PHASES.md, which ralph already honours.
2. **Interfaces (G7).** Planner: each task gets `**Interfaces:** Consumes … / Produces …` with
   exact signatures; PHASES.md carries it as `Interfaces:` lines; ralph's prompt already says names
   are binding — point it at those lines. `/init:project-phases` template gets the same line.
3. **Global Constraints + Review Focus (G7).** PLAN.md sections; PHASES.md carries them in the
   header; gate 4's prompt receives both (this is what makes the review project-specific).
4. **Planner self-review** checklist: spec coverage, type/name consistency across tasks,
   proportion (a plan longer than the code is a transcript). Router disk check: every task has an
   Interfaces line when the tier is standard/complete.

### Docs (G9 and per release)

- Worktree isolation guide (closes handoff §5.5 together with the sandbox note): detect existing
  isolation, `.worktrees/` ignored, the venv question on Windows (a worktree needs its own `.venv`,
  or an editable install points back at the main tree), baseline run.
- Each release: READMEs (EN, pt-BR), tutorial, guide, deck **and** their HTML/PDF versions.

## 5. Deferred / not recommended

- **Mechanical RED check** (run the phase's new tests at the base commit in a temporary worktree;
  a test that passes there tests nothing): genuinely novel and fully external, but needs the
  worktree + venv work from G9 first and doubles suite time. Revisit after G9.
- **`/diagnose` command** over `.phases/logs/*.jsonl` (G13): `--summary` covers most of it.
- **Auto-triggered skills, visual companion, multi-harness packaging, parallel phases** (G14):
  conflict with the explicit-command, Claude-Code-only, one-phase-at-a-time design.
- Still deferred from before, untouched by this plan: `[c]hoose` tool restriction, ralph.sh parity,
  pytest exit code 5.

## 6. Decisions needed from the developer

1. Which releases to do, and in what order (proposed: 0.14.0 → 0.15.0 → 0.16.0).
2. Gate 4 default: `warn` (proposed) or `fix`.
3. Branch guard: stop (proposed) or only warn on main/master.
