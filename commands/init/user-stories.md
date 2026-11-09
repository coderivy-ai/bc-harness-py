---
description: Read the project description and derive structured, testable user stories at .spec/init/user-stories.md
argument-hint: "[optional focus area or extra context]"
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion
---

# init:user-stories

You are helping a developer turn a **project description** into a set of **clear, testable user stories**. This document is the second artifact of the project spec. It builds directly on the project description and becomes the backlog the team plans and builds from.

Optional focus or extra context from the developer (may be empty):

```
$ARGUMENTS
```

## Your goal

Read the existing project description and produce a single document at **`.spec/init/user-stories.md`** that:

1. Identifies every **user type** (persona) the system serves.
2. Groups functionality into **feature areas**.
3. Writes **user stories** in the `As a / I want to / So that` form, each with concrete **acceptance criteria** and an **expected result**.
4. Assigns a **priority** to each story and tracks status in an appendix table.
5. Turns every production layer the Operational Profile marks `in` into testable stories, tagged with its `Lnn` id.

## Process

### 1. Read the source of truth first

Before asking anything, read **`.spec/init/project-description.md`**. This is the input to this command.

- If the file is missing, stop and tell the developer to run `init:project-description` first.
- Extract from it: the user types, core concepts, core workflows, tech stack constraints, the MVP boundary, and the **Operational Profile** (deployment tier, profile items, and the decision for each of the twelve layers `L01`–`L12`).
- Also scan any other files already under `.spec/` for decisions already made.

Match the **language** of the project description (write the stories in the same language the developer used).

### If the target file already exists (re-run)

Re-running this command must **update** the existing document, never rebuild it from scratch — `.spec` belongs to the developer, and manual edits there are decisions, not noise.

- Read the existing `.spec/init/user-stories.md` **before** interviewing. Every decision recorded in it (stories, criteria, priorities, exclusions) is source of truth.
- Interview only about **deltas**: workflows or concepts added to the description since, new gaps, contradictions. Never re-ask what the document already answers.
- Update via **Edit**, not a full rewrite. Preserve every existing `US-x.y` ID and feature-area number: a new story takes the next free ID in its area, a new area takes the next `## N.` at the end; never renumber. Update the appendix by appending rows — existing rows keep their IDs.
- A story or section the developer deleted stays deleted — restore it only if the developer explicitly confirms.
- A document written before the Operational Profile existed gains the **Operations & Quality** area and the `**Layers:**` lines on its next re-run; existing stories keep their IDs and only receive a `**Layers:**` line where they realise a layer.

Line 3 of the existing file is its **input stamp** (see step 3). Verify it before interviewing:

```bash
# prints nothing when fresh; any output = that input changed after this document was generated
for pair in $(sed -n '3p' .spec/init/user-stories.md | grep -oE '[a-z0-9.-]+\.md@sha256:[0-9a-f]{12}'); do
  [ "$(sha256sum ".spec/init/${pair%%@*}" | cut -c1-12)" = "${pair##*:}" ] \
    || echo "stale: ${pair%%@*} changed after this document was generated"
done
```

Any output → warn the developer ("input changed after this artifact was generated — review before proceeding") and focus the delta interview on what changed in that input. Warn and proceed; never block. A file without a line-3 stamp predates this mechanism — nothing to verify.

### 2. Interview to close gaps

Derive as many stories as you can directly from the description, then find what's undefined. Ask the developer only about gaps that change the shape or scope of the stories — do not interrogate on things the description already answers. Focus on:

- **Persona boundaries** — who can do what; overlaps and permissions.
- **MVP vs deferred** — which stories are in the first version; what is explicitly out.
- **Priority** — which flows are must-have (High) vs nice-to-have (Medium/Low).
- **Acceptance edge cases** — limits, states, failure paths that make a story testable — including, for every production layer marked `in`, its limits, failure paths and recovery paths (what a throttled request returns, what is logged, how a restore is proven).
- **Missing flows** — anything implied by the concepts/workflows but not yet a story.

Use `AskUserQuestion` for discrete decisions with clear options (e.g. priority, in/out of MVP). Ask real open questions in plain text when the answer is not a menu. Batch related questions; don't drip one at a time. When something stays undecided, mark it as an open question rather than inventing an answer.

### 3. Write the document

Write to `.spec/init/user-stories.md` (create the `.spec/init/` directories if missing). Use **exactly** this structure:

```markdown
# <Project Name> — User Stories

<!-- inputs: project-description.md@sha256:<first 12 chars> -->

## Overview

<1–2 paragraphs: what the product is and who it serves. Then a bullet list of user types.>

**User Types:**
- **<Persona>** - <one-line definition>
- ...

---

## 1. <Feature Area>

### US-1.1: <Short Story Title>
**As a** <persona>
**I want to** <capability>
**So that** <benefit>
**Layers:** <Lnn, Lnn — only on a story that realises a production layer; omit the line otherwise>

**Acceptance Criteria:**
- [ ] <specific, testable condition>
- [ ] <specific, testable condition>
- [ ] ...

**Expected Result:** <the end state when the story is done>

---

### US-1.2: <Short Story Title>
...

## 2. <Feature Area>
...

## Appendix: User Story Status

| ID | Story | Priority | Status |
|----|-------|----------|--------|
| US-1.1 | <title> | High/Medium/Low | Pending |
| ... | ... | ... | ... |
```

Rules for the document:

- **Title** = project name + `— User Stories`.
- **Line 3** is the machine-owned **input stamp**: `<!-- inputs: project-description.md@sha256:<12 chars> -->`, the checksum being `sha256sum .spec/init/project-description.md | cut -c1-12` over the file as read in step 1. Refresh it on **every** run, including re-run Edits — downstream commands use it to detect drift. Never preserve a stale stamp as a "developer edit".
- Number feature areas (`## 1.`, `## 2.` …) and stories within them (`US-1.1`, `US-1.2` …). Keep IDs stable.
- Every story uses the full `As a / I want to / So that` triple, an **Acceptance Criteria** checkbox list, and an **Expected Result** line.
- Acceptance criteria must be **concrete and testable** — state limits, states, and failure paths (e.g. "reset link valid for 60 minutes", "image max size 5MB"), not vague intent.
- Cover every user type and every core workflow from the project description. No invented features — keep each story traceable to the description or a developer decision.
- **Production layers.** Every layer the Operational Profile marks `in` is realised by at least one story, and that story carries a `**Layers:**` line right after the `So that` line, listing the layer ids it realises (`**Layers:** L08, L07`). Feature stories carry it too where they realise L01–L04 (e.g. sign-in → `L04`). Layers the functional stories don't cover — typically L05–L12 — get their stories in a feature area named **Operations & Quality** (the next free `## N.`). Their acceptance criteria are as concrete as any other: "the 6th sign-in attempt within 1 minute from one IP returns 429 with `Retry-After`", "every request logs one JSON line with a request id", "a restore of last night's backup reproduces the data". `deferred` and `n/a` layers get no story.
- The twelve layers, with the ids and names the whole init chain shares: `L01 Frontend` · `L02 APIs & backend logic` · `L03 Database & storage` · `L04 Authentication & permissions` · `L05 Hosting & deploy` · `L06 CI/CD & versioning` · `L07 Security` · `L08 Rate limiting` · `L09 Cache & CDN` · `L10 Load balancing & scale` · `L11 Observability: logs & errors` · `L12 Availability & recovery`.
- **Operator persona.** When L05, L06, L11 or L12 is `in`, `**User Types:**` includes the person who deploys, monitors and restores the system — an **Operator** — unless the description already gives that job to an existing persona; the operational stories use that persona.
- The **appendix table** lists every story with its priority and status (`Pending` by default). Order roughly by priority.
- If gaps remain unresolved, add a short `## Open Questions` section before the appendix. Otherwise omit it.

### 4. Coverage check (workflows → stories)

Every numbered workflow in the project description must map to at least one story. List the workflows mechanically:

```bash
grep -E '^### [0-9]+\. ' .spec/init/project-description.md
```

For each workflow, name the story IDs that cover it. Only two outcomes are acceptable:

- **Covered** — at least one story ID.
- **Excluded** — the developer explicitly decided not to cover it. Record the reason; the decision must come from the interview, never assumed.

A workflow with no stories and no recorded decision is a gap: add the missing stories (or ask the developer) before closing out.

The same applies to the **production layers**. List the layers and their decisions mechanically, then name the stories whose `**Layers:**` line covers each `in` layer; `deferred` and `n/a` layers are listed with the description's reason and need no story:

```bash
grep -E '^\| L[0-9]{2} \|' .spec/init/project-description.md
```

| Layer | Stories |
|-------|---------|
| L08 Rate limiting | US-9.1 |
| L09 Cache & CDN | — deferred: <reason from the description> |

Build the coverage table for the close-out report:

| Workflow | Stories |
|----------|---------|
| 1. <name> | US-1.1, US-2.3 |
| 2. <name> | — excluded by developer: <reason> |

### 5. Self-checks (run until green)

After writing, run these checks. Any failure → fix the document via Edit and re-run until all pass. Never report completion with a failing check.

```bash
F=.spec/init/user-stories.md
test -f "$F"
head -1 "$F" | grep -qE '^# .+ — User Stories$'
# line 3 input stamp present and fresh
[ "$(sed -n '3p' "$F")" = "<!-- inputs: project-description.md@sha256:$(sha256sum .spec/init/project-description.md | cut -c1-12) -->" ]
grep -Fq '**User Types:**' "$F"
grep -Fq '## Appendix: User Story Status' "$F"
STORIES=$(grep -cE '^### US-[0-9]+\.[0-9]+:' "$F"); [ "$STORIES" -ge 1 ]
[ "$STORIES" -eq "$(grep -c '^\*\*As a\*\*' "$F")" ]                    # every story has the persona line
[ "$STORIES" -eq "$(grep -c '^\*\*Acceptance Criteria:\*\*' "$F")" ]    # every story has criteria
[ "$STORIES" -eq "$(grep -c '^\*\*Expected Result:\*\*' "$F")" ]        # every story has expected result
# body story IDs == appendix table IDs (diff must be empty)
diff <(grep -oE '^### US-[0-9]+\.[0-9]+' "$F" | sed 's/### //' | sort -u) \
     <(grep -oE '^\| US-[0-9]+\.[0-9]+ ' "$F" | grep -oE 'US-[0-9]+\.[0-9]+' | sort -u)
# layer coverage: every layer the profile marks `in` is on >=1 **Layers:** line (loop must print nothing)
IN=$(grep -E '^\| L[0-9]{2} \|' .spec/init/project-description.md | awk -F'|' '{id=$2; gsub(/ /,"",id); d=$4; gsub(/ /,"",d); if (d=="in") print id}')
for l in $IN; do grep -E '^\*\*Layers:\*\*' "$F" | grep -qw "$l" || echo "layer not covered by a story: $l"; done
# **Layers:** lines name only valid ids (must print nothing)
grep -E '^\*\*Layers:\*\*' "$F" | grep -oE 'L[0-9]+' | grep -vxE 'L(0[1-9]|1[0-2])' || true
```

### 6. Close out

After writing, report:

- The path written.
- The count of stories and how many are High priority.
- The coverage table from step 4 (Workflow | Stories) — every workflow covered or explicitly excluded.
- The layer coverage table from step 4 (Layer | Stories) — every `in` layer covered; `deferred`/`n/a` layers with their reason.
- Self-checks: all green — list any check that initially failed and how it was fixed (Red → Green).
- Any open questions still needing the developer's decision.
