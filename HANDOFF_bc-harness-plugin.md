# Handoff — bc-harness-py plugin, its tutorials and workshop material

Written 2026-12-03 from the files on disk; last updated 2026-12-21 (plugin 0.16.0: better plans — approaches, non-goals, Interfaces, Global Constraints / Review Focus, planner self-review, tag v0.16.0; tutorial, guide, deck and life-cycle document updated; 0.15.0: gate 4 code review, `--review warn|fix|off`, `--final-review`, tag v0.15.0; plugin 0.14.0: rulings, fix-cycle memory, `--fix-model`, branch guard — from the superpowers comparison in `docs/plans/superpowers-comparison.md`; earlier 2026-12-11: plugin 0.13.0, `--scope-check deny`; tutorial, guide and deck describe it and are restyled with the Coder Ivy Office templates; Coder Ivy-format PDFs + HTML sources in `docs/`; plugin lives in the bc-harness-py repo; install steps in the workshop material). Primary reader: a fresh Claude session.

## 1. How to use this file

- Read sections 2 and 3 before touching anything. They hold the settled decisions, so you don't reverse them.
- **Root folder:** `C:\Users\lcgue\Documents\DataMining\Recommender Systems\_CoderIvy\GitHub` (called `GitHub/` below).
- **Main folders:**
  - **The plugin:** `GitHub/bc-harness-py/` (since 2026-12-09). Edit it here: it is a git repo, and the
    `beer-and-code` marketplace the plugin is installed from points at this folder. The old working folder
    `GitHub/beer-and-code-harness-python/` is a stale copy at 0.9.0; don't edit it.
  - **The repo:** `GitHub/bc-harness-py/` is a clone of the private repo
    https://github.com/coderivy-ai/bc-harness-py (branch `main`, tracking `origin/main`). One commit and one
    annotated tag per version, `v0.3.6` … `v0.9.0`, plus a last commit with the 2026-12-08 handoff. Built
    2026-12-09 from the zips in `GitHub/bc-harness-archive/` (see §4 and §6).
  - **Workshop build:** `GitHub/workshop-tutorial-build/`
  - **The test project used with the harness:** `GitHub/search_project/`. It is a git repo on `feature/standalone-local`.
- **Shell:** Windows, with Git Bash and PowerShell both available. Use Bash for file work, and PowerShell for Word and PowerPoint COM.
- **Plugin tests.** There's no venv in the plugin folder, so borrow search_project's interpreter:
  ```bash
  cd "GitHub/bc-harness-py/scripts"
  ../../search_project/.venv/Scripts/python.exe -m pytest -q test_ralph_py.py   # 190 passed, 1 skipped (2026-12-21, with 0.16.0; ~5 min)
  bash test-venv-guard.sh ; bash test-ralph.sh ; bash check-shell.sh
  ```
- **Installed plugin:** 0.13.0, at `C:/Users/lcgue/.claude/plugins/cache/beer-and-code/bc-harness-py/0.13.0/`
  (updated 2026-12-11 with `claude plugin update bc-harness-py@beer-and-code`)
  (switched 2026-12-09: uninstall, `marketplace remove beer-and-code`, `marketplace add <bc-harness-py>`, install;
  settings.json `extraKnownMarketplaces` was rewritten to the new path by Claude Code). The install records the
  repo's commit (`gitCommitSha` in installed_plugins.json), but the plugin loads in place from the folder (§6).
  - Users run ralph from there, with one portable line (the user runs it in Git Bash; the same line works in
    PowerShell, both expand `$HOME` and accept `/`):
    ```bash
    .venv/Scripts/python.exe "$HOME/.claude/plugins/cache/beer-and-code/bc-harness-py/<version>/scripts/ralph.py" --step --input <PHASES.md>
    ```
  - After a source change, bump the version in both `.claude-plugin/plugin.json` and `marketplace.json`. Then the user runs `claude plugin update bc-harness-py@beer-and-code`.
    The marketplace here is a **directory** source (known_marketplaces.json → this folder), so `/reload-plugins`, `marketplace update` and `install` only re-read the folder: none of them creates the new `cache/.../<version>/` copy, and a ralph command with the new version in its path fails with "can't open file" (seen 2026-12-09 on 0.11.1). `plugin update` re-records the version and writes that copy. Participants install from GitHub, where `marketplace update` + `install` is right; their docs stay as they are.
- **Scratchpad:** older scripts live in this session's scratchpad: `C:\Users\lcgue\AppData\Local\Temp\claude\2353b1fd61d3eeef\7a685b22-86d1-4a7a-92d7-4d750f564d0b\scratchpad\`.
  - **Tutorial edit scripts:** `edit_tutorial_07x.py` and `edit_tutorial_desktop.py`.
  - **Deck slide scripts:** `deck/make_slide.py` and `deck/make_arch_slide.py`.
  - **0.14.0 docs** (in this session's scratchpad, `C:\Users\lcgue\AppData\Local\Temp\claude\s\559737679225\scratchpad\`): `edit_tutorial_0140.py` (with `docxlib.py`, `docxio.py`: edits word/document.xml and rewrites the zip, other parts byte-for-byte), `guide_0140.py` (edits `build.py`), `deck_0140.py` (unpacked deck `d0140/`; not idempotent), `deckjs_0140.py`, `html_0140.py` (the three HTML sources in `docs/`), `dump_docx.py` (paragraph/table text dump, for diffing a .docx before and after).
  - **0.13.0 docs:** `edit_tutorial_0130.py`, `guide_0130.py`, `deck_0130.py` (unpacked deck `d0130/`), `handoff_0130.py`.
  - **0.12.0 docs:** `edit_tutorial_0120.py` (tutorial), `guide_0120.py` (edits `build.py` + its README),
    `deck_0120.py` (edits the unpacked deck `d0120/` and `deck.js`; not idempotent: re-unpack before a re-run).
  - A reboot can wipe the scratchpad. Section 3 says what each script did.

## 2. Goal & status

**Goal.** Harden the bc-harness-py Claude Code plugin, especially `scripts/ralph.py`, the phase loop. Keep three documents in step with it:
- the process tutorial;
- a workshop handout;
- a workshop slide deck.

search_project is the real project the harness is exercised on.

**Changes on 2026-12-09** (details in the DONE table below and in §4):
- **Version history:** `coderivy-ai/bc-harness-py` (private) built from `bc-harness-archive/`, one commit + tag per version; the plugin now lives in `GitHub/bc-harness-py/` and is installed from it (the old `beer-and-code-harness-python/` is a stale copy).
- **0.9.1:** install-from-GitHub docs (README Installation, the switch sequence for old local installs, where `ralph.py` is). **0.10.0:** `/plan` checks every feature against the 12 production layers. **0.10.1 / 0.10.2:** `/plan` and `/prepare` print a ralph command that exists — `ralph.py` from the installed plugin, as one portable line. **0.11.0:** gate 2 baseline — tests already failing before phase 1 warn, and only new failures fail a phase. **0.11.1:** from the first real baseline run (search_project Phase 2): the final report's next command is the portable one, a saved or committed log under `.spec/` no longer re-runs the baseline, and a phase commit holds only that phase's files. **0.11.2:** a session resumed after a background task (two `result` events) adds its tokens instead of reporting only the resumed part (tags v0.9.1–v0.11.2).
- **0.12.0 (2026-12-11):** cost cap — `--appetite-cost` / `--appetite-cost-unit usd|tokens`, or `cost-usd=` / `tokens=` in the appetite line; every phase reports its cost and the plan's, in dollars and tokens. From the gap check against Ritesh Gupta's "AI Agents Are Failing Without This Hidden Engineering Layer" (8 components, PDF in GitHub/): the remaining gaps are an app-level evaluation gate (`--smoke-cmd`, optional) and environment-enforced restrictions (sandbox/worktree docs, a protected-path deny hook).
- **0.13.0 (2026-12-11):** `--scope-check deny`, off by default — a PreToolUse hook (exec form, `ralph.py --protect-hook`) blocks the agent's Edit/Write of protected files the phase does not name; shell commands are not checked. Closes the article's protected-path gap; the sandbox/worktree docs remain.
- **search_project:** multimodal-search-input Phase 1 committed (`17fdc0c`), the stale `scripts/ralph.py` removed (`e3c3dd0`), the MPO plan changes (`6351e49`); all pushed on `feature/standalone-local`. Phase 2 ran clean with 0.11.0 (all gates on the first attempt, suite green before it) and is committed as `13f9d61`, not pushed; that commit also carries the Phase 1 log, swept in by `git add -A` (the reason for the 0.11.1 commit fix). Phase 3 ran clean with 0.11.1 (`1eb91f6`, not pushed; logs left out of the commit as intended); its report showed 170k tokens for $2.87 because the agent ran the suite in the background (the reason for 0.11.2). Phase 4 (ONNX export of the image towers, `--image` demo, docs) is the last one.
- **Workshop material:** how to install Claude Code and the plugin (guide ch. 2, deck slide 12, tutorial ch. 3); the harness vs an ad-hoc AI chat (deck slides 5-6, guide ch. 1, tutorial ch. 1, with the invisible-stack figure after CEIA-UFG p. 9). Deck 28 slides, guide 15 pp, meta tutorial 38 pp, basic tutorial 32 pp (current for 0.16.0 since 2026-12-21; restyled with the Coder Ivy templates on 2026-12-11).

**DONE**

| Item | Version / date |
|---|---|
| `/ai-context` keeps manual edits: sha256 stamp, `<manual>` blocks, `--adopt` / `--overwrite` | 0.7.0 |
| venv-guard.sh rewrite (PreToolUse hook that blocks the global Python) | 0.7.0 |
| ralph.py fix plan stages 0–2, plus gate 3 verifier (`--verify auto\|always\|off`, `--verify-access shell\|read-only`) | 0.7.0 |
| `/.phases/` registered in `.git/info/exclude` | 0.7.1 |
| Gate 3 re-verifies a phase that failed in an earlier run (`.phases/.failed`); discovered no-gos stay with their own plan | 0.7.2 |
| Progress line shows the test runner's real summary (`summarize_tests`) | 0.7.3 |
| `[c]hoose` plan edits can no longer change appetite, override or no-go lines (`restore_meta_lines`); final report says the next run stops at APPETITE | 0.7.4 (2026-11-30) |
| Cost and tokens: per session (`engine finished`), per phase (COMPLETE/FAILED/STOPPED, all attempts + verifier), per run and plan total (final report), ledger `cost_usd`/`tokens`; `[c]hoose` sessions use `--output-format json`. Cost is reported, not budgeted | 0.7.5 (2026-12-08) |
| Scope check, a warning gate (`scope_check`): after each phase, changed files that are protected (`DEFAULT_PROTECTED` + plan `<!-- protected: ... -->` lines; `none` drops defaults) or outside the phase's areas (`phase_areas`: backticked paths on Files/Arquivos/Tests/Testes/Areas lines) are listed, appended to the phase log, repeated in the final report. Never fails a phase. Prompt gets a `## Scope` section. `--scope-check off` / `RALPH_SCOPE_CHECK`. `/init` project-phases template now asks for `**Areas:**` on each Goal line | 0.7.6 (2026-12-08) |
| `--strict-mcp` (off by default; `RALPH_STRICT_MCP=1`): implementation and `[c]hoose` sessions get `--strict-mcp-config` (`session_mcp_args`); `--mcp-config FILE` (repeatable, implies strict, passed as `--mcp-config=FILE` because the Claude Code option is variadic; checked against 2.1.332) allows only that file's servers; a missing file stops the run; `describe_mcp` logs which applies. Verifier unchanged (always strict) | 0.7.7 (2026-12-08) |
| `--model` / `RALPH_MODEL` (`session_model_args`): model of implementation sessions, fix cycles and `[c]hoose` sessions; none = Claude Code default; verifier keeps `--verify-model`; startup line `Model: … (implementation) · … (gate 3 verifier)`. Empty `RALPH_VERIFY_MODEL` now falls back to sonnet | 0.7.8 (2026-12-08) |
| Session summary: `--summary [N]` (`build_summary`, `_summarize_events`, `SessionSummary`) prints per phase and session the outcome, time, turns, cost, tools, files edited, test runs, failed shell commands, RALPH-* lines, verifier verdicts and reply start; writes `.phases/summary.md`. The `.jsonl` is now appended per session after a `ralph_session` marker (fix cycles no longer overwrite). Final report points to the command. Checked on search_project's Phase 5 log | 0.8.0 (2026-12-08) |
| Gate 2b, named tests (`named_tests`, `missing_tests`, `check_named_tests`): after gate 2, every `test_…` on a pending task's Feature tests/Tests/Testes line (and lines under it) must exist (`def name(` in .py, word elsewhere), and every named test file. `--test-names fix` (default, user's choice) = fix cycle listing the misses; `warn`; `off`; `RALPH_TEST_NAMES`. Prompt asks for the plan's exact names; `/init:project-phases` template backticks names. Real-data check on search_project: recent plans 0 missing (query-age 0/20, query-gender 0/18); older plans show drift where code later changed (init plan 83/302, e.g. the HTTP API phases replaced by the in-process library) | 0.9.0 (2026-12-08) |
| meta-harness tutorial updated for 0.7.0–0.7.4, plus the "two windows" section | 2026-11-30 |
| Workshop guide (docx/pdf, 12 pp) and deck (26 slides, Coder Ivy brand template) for 0.7.4, plus the two-window routine | 2026-11-30 |
| How to install Claude Code, and the plugin from the repo, in the workshop material. Guide ch. 2: native installer (Windows `irm https://claude.ai/install.ps1 \| iex`, macOS/Linux/WSL `curl -fsSL https://claude.ai/install.sh \| bash`), `claude --version`, `claude auth login`, `claude doctor`, npm with Node 22+; plugin via `claude plugin marketplace add coderivy-ai/bc-harness-py` + `install bc-harness-py@beer-and-code` (private repo: read access, git signed in). Deck slide 10 panel "Install Claude Code + plugin" (deck.js in step). Tutorial ch. 3: new section "Installing Claude Code and the plugin" (requirements + 5 steps, also winget/brew), tutorial now 37 pp. Commands checked against code.claude.com setup/quickstart docs and the local CLI (2.1.332); the repo install tested with a throwaway CLAUDE_CONFIG_DIR | 2026-12-09 |
| Where ralph.py is: guide ch. 2 "Where ralph is" adds that the version is part of the cache path, so after a `marketplace update` a saved command keeps running the old ralph; tutorial install section step 6 "Find ralph.py" (path, example command, don't edit the cache) | 2026-12-09 |
| 0.9.1 (tag v0.9.1): installation and docs only, ralph.py unchanged. README Installation rewritten for the GitHub install (Claude Code first, `marketplace add coderivy-ai/bc-harness-py`, private repo, `main`, where ralph.py is, how to develop from a clone); "New in 0.9.1" in both READMEs; tutorial example path, guide version line, deck slide 1 and deck.js say 0.9.1. Bumped so `claude plugin list` tells a repo install apart from an older local copy | 2026-12-09 |
| Switching from an older local copy: the five-command sequence (uninstall, `marketplace remove beer-and-code`, `marketplace add coderivy-ai/bc-harness-py`, install, `marketplace list`) in both READMEs, the tutorial's install section and the guide's ch. 2 (commit e6c75f6, docs only) | 2026-12-09 |
| 0.10.0: `/plan` checks every feature against the 12 production layers. Router "Production layers" section: §1 lists touched layers from signals; §3 checkpoint decides each (Operational Profile → drafted AC from its target, or `deferred`/`n/a` reason; no profile → ask in / not now / n/a with reason); never edits the profile. Specifier: layer ACs → requirements tagged `RNF-02 (L08)` + `### Production Layers` table. Planner: each `in` layer → ≥ 1 task (`**Layers**:` in PLAN, `Camadas:` in PHASES) + `## Production Layers` table. Clarifier: untabled touched layer → Gap. Router disk checks tested on good/broken samples (multi-layer tag bug fixed). Not run live. `docs/plans/production-layers.md` §12; tutorial 4.5 sentence; READMEs table row + "New in 0.10.0" | 2026-12-09 |
| 0.10.1 (tag v0.10.1): `/plan` ended with `./ralph.sh …` and `python scripts/ralph.py …`, neither of which exists in a project. It now prints `/bc-harness-py:prepare --plan <PHASES.md>` and the ralph command with `ralph.py` from the installed plugin (`$CLAUDE_PLUGIN_ROOT`, else the newest cached version via `sort -V`, which puts 0.10.0 above 0.9.1). `/prepare` also prefers the installed plugin; a project copy is a last resort, with a warning. The planner's PHASES.md header names `ralph.py --input`, not `./ralph.sh` | 2026-12-09 |
| 0.10.2 (tag v0.10.2): the printed ralph command is one portable line — forward slashes, `"$HOME/.claude/plugins/cache/beer-and-code/bc-harness-py/<version>/scripts/ralph.py"`, `.venv/Scripts/python.exe` — because the user runs ralph in Git Bash and 0.10.1 printed Windows backslash paths. Tested in Git Bash and PowerShell. Tutorial step 6 example, guide and deck version lines updated (backups `.before-0.10.2`) | 2026-12-09 |
| 0.11.0: gate 2 baseline (`take_baseline`, `failing_tests`, `save_baseline`, `tree_fingerprint`). Before phase 1 ralph runs the suite once and records failing pytest ids (`FAILED`/`ERROR` summary lines, which must add up to the summary counts, else no baseline = old behaviour). Gate 2 passes a red suite whose failures are all in the baseline (warning), fails on new ones and tells the fix cycle to leave the old ones; fixed tests drop out; final report lists those still failing. `.phases/baseline.json` (preserved across splits) with a git HEAD+status fingerprint is reused by later `--step` runs. `--baseline auto|off`, `RALPH_BASELINE`. Tests `GateTwoBaseline`, `FailingTestsParsing` (9, red on 0.10.2); checked against real pytest output, parametrized ids with spaces included. Prompted by search_project's 2 stale age tests forcing a fix cycle into multimodal Phase 1 | 2026-12-09 |
| 0.11.1: fixes from the first real baseline run. `ralph_command()` prints the next command (and the `--summary` hint) as the portable line that runs this same `ralph.py`, never `python ralph.py`. `tree_fingerprint` = `git ls-files -s` + `git status --porcelain --untracked-files=all`, both excluding `.spec/` and `.phases/`, so a saved or committed log keeps the baseline. `git_commit(title, phase_paths)` stages only files in the snapshot diff (via `git status -z`, prefix-aware); files changed before the phase are listed as left out. 6 new tests in `GateTwoBaseline` (4 red on 0.11.0); two old assertions adjusted (`$` in `$HOME`, the `--summary` hint) | 2026-12-09 |
| 0.12.0: cost cap. `Appetite.cost` / `cost_unit` (`usd` or `tokens` = input + cache write + cache read + output), `parse_cost` (15, $15, 20M, 800k; k/M implies tokens; a k/M suffix with unit usd is refused), plan keys `cost-usd=` / `tokens=`, `--appetite-cost` + `--appetite-cost-unit` (validated before anything runs; CLI wins, "this run only"). `budget_status` adds spent/projected cost (same average-per-finished-phase projection as minutes) as a 4th appetite signal; `print_budget_report` shows `cost X/cap (projected Y)`; re-bet asks for a new cap (prompt shows spent/projected; a cost-only plan is asked for the cost only) and the run continues; a re-bet replaces the matching `--appetite-*` option for the rest of the run (before, a CLI cap won again after the re-bet, re-asked and stopped). `report_phase_cost` prints, after every phase (complete, failed or stopped), `cost: this phase …` and `cost: plan so far …` from `plan_usage` (the ledger), with `cap …, … left/over` when capped. Tests `CostCap` (11, 3 of them answering at a terminal via `run_ralph(answers=...)`), `CostCapRebet` (2) | 2026-12-11 |
| Word and PowerPoint files restyled with the Coder Ivy Office templates (2026-12-11, commit `14b2c3c`): templates `Coder Ivy - Documento técnico.dotx` and `Coder Ivy - Apresentação.potx` in `OneDrive/Documents/Modelos Personalizados do Office` (built by `GitHub/office-templates-build/`, README there; fonts Red Hat + Outfit must be installed, copies in `Fontes Coder Ivy` next to the templates). Tutorials restyled by `office-templates-build/restyle_docx.py` (palette map, Red Hat fonts, template margins, logo header, label + PAGE N footer, brand figures from `brand_figures.py`): meta-harness 40 to 34 pp., basic-harness 37 to 32 pp.; the guide is rebuilt by `build.py` from the restyled tutorial and restyled in the same build (14 pp.; its TOC needs two refreshes, else "Error! Bookmark not defined"). Deck restyled by an agent: slides moved onto the template's layouts (1 Capa; 3, 11, 15, 19, 23 Capítulo; 28 Fechamento; rest Conteúdo), eyebrows added, palette and fonts remapped, real footer and slide numbers; text and notes otherwise unchanged. Backups `.before-restyle` in `GitHub/`. The HTML/PDF versions in `docs/` were already in the skill format; the basic tutorial's PDF now also has the brand figures | 2026-12-11 |
| Coder Ivy formats (2026-12-11, commit `b4ebdac`): `docs/` now also has PDFs made with the user's `technical-document-layout` and `presentation-layout` skills (plugin folders under `%APPDATA%/Claude-CoderIvy/rpm/…/skills/`, not in the session's skill list: read their SKILL.md and follow it). `bc-harness-life-cycle.pdf` (15 pp., source `docs/life-cycle/`, the design-rationale document from `harness_studies/08_bc-harness-sdlc/`), `meta-harness-Tutorial.pdf` (35 pp., `docs/meta-harness-tutorial/`), `basic-harness-Tutorial.pdf` (34 pp., `docs/basic-harness-tutorial/`), `bc-harness-Workshop-Guide.pdf` (14 pp., `docs/workshop-guide/`), `bc-harness-Workshop-slides.pdf` (30 slides, `docs/workshop-slides/`, notes in `speaker-notes.md`). Each folder holds `documento.html`/`deck.html` + the skill's css/js/fonts; the documento.js copies are translated to English (PAGE N, continued, `bc-harness-py` as product) and keep h3/h4 with the next block. **The .docx/.pptx stay and remain sources too (user's choice): a content change now goes in both** — the Word/PowerPoint files (and `workshop-tutorial-build/build.py`, `deck.js`) and the HTML. Print with `python <skill>/imprimir_pdf.py <html> <pdf>` from a folder without a .venv; it must end with "Paginação ok" and "Fontes ok". The meta-harness tutorial's figures 1–4 and 6–8 are brand-palette versions (redrawn from `meta-harness-tutorial-build/figures.py` by recolouring it, as `workshop-tutorial-build/figures_brand.py` does; scratchpad script `brand_tutorial_figs.py`); 5 and 9 are the original bc-harness images. Known deviations: code blocks up to ~15 lines (skill: 3), chapter numbers kept, callouts as bold-label items, two deck slides split (5 and 27 of the pptx) | 2026-12-11 |
| 0.13.0 (tag v0.13.0): `--scope-check deny` (`RALPH_SCOPE_CHECK=deny`), off by default. `write_protect_files` writes `.phases/protect-rules.json` (root, plan, protected patterns, the phase's areas) and `.phases/protect-settings.json` before each phase; `protect_args()` adds `--settings <that file>` to implementation sessions and fix cycles only (not the verifier, not `[c]hoose`, which edits the spec by design). The PreToolUse hook (matcher `Edit|Write|MultiEdit|NotebookEdit`) is `ralph.py --protect-hook RULES` in **exec form** (`command` = the Python, `args` = script + flags): Claude Code starts it with no shell. The shell form failed on this machine because Claude Code didn't find Git Bash (it is a per-user install under `AppData/Local/Programs/Git`; `CLAUDE_CODE_GIT_BASH_PATH` fixes it). `protect_hook` reuses `is_protected` + `names_path` (factored out of `scope_findings`), exempts the plan, allows paths outside the root, exits 2 with the reason on stderr, logs `.phases/protect-blocks.log`; unreadable input exits 0 (fail open; the warning still runs). `report_protect_blocks` prints `scope check: blocked N edit(s) of protected files` after the phase and appends it to the phase log. Prompt's Scope section says the edits are blocked. Not checked: Bash/PowerShell commands. Live-checked with Claude Code 2.1.337 + Haiku (~$0.01): hooks run under `--dangerously-skip-permissions`, exit 2 blocks, the agent is told why and does not work around it; `tool_input.file_path` is absolute, with backslashes. Tests `ScopeDeny` (6) and `ProtectHook` (4); the fake claude now runs the `--settings` PreToolUse hooks before each write (9 red on 0.12.0) | 2026-12-11 |
| 0.14.0 (from the superpowers 7.1.0 comparison, `docs/plans/superpowers-comparison.md`, which also plans 0.15.0 gate 4 code review and 0.16.0 plan changes). `RALPH-RULING: decided — why — cost if wrong` in the phase prompt; `StreamProgress._collect` keeps RALPH-FIX/RALPH-RULING at any progress level, shows `ruling: …` live; `collect_rulings` → `.phases/rulings.md` (in PRESERVED_STATE, one line per ruling+plan), `RUN_RULINGS` in the final report, `--summary` lists them. Fix-cycle memory: `run_phase` keeps `history` (attempt, gate it failed at, its fixes and rulings) → `HISTORY_SECTION` in every retry prompt; RETRY_TEMPLATE has root-cause rules. `--fix-model` / `RALPH_FIX_MODEL`: last attempt only (`session_model_args(model)`, `run_engine(..., model)`). Branch guard `guard_branch`: on main/master a real run exits 1 before phase 1 with `git switch -c`; `--allow-main` / `RALPH_ALLOW_MAIN=1`; dry run warns; `--no-git` not guarded. Phase prompt asks for tests before code. Tests `Rulings` (5), `FixMemory` (5), `FixModel` (3), `BranchGuard` (7); `run_ralph` sets `RALPH_ALLOW_MAIN=1` for the older git tests. READMEs "New in 0.14.0". Docs: see the next row | 2026-12-21 |
| Docs for 0.14.0 (commit `544a2bd`, tag v0.14.0). **Tutorial** 38 pp (backup `.before-0.14.0.docx`, copies `meta-harness-Tutorial v0.14.0.docx/.pdf`): cover 0.7.7 note ends with "0.14.0 rulings, fix-cycle memory, `--fix-model` (6.1) and a stop on main (8)" ("as before" and the 0.13.0 aside dropped to fit; cover still p1–2), step 6 path 0.14.0, 6.1 fix-cycle bullet + new bullets *Rulings* and *Tests first*, 6.2 checklist row "Did the agent decide what the plan didn't?", options rows `--model`/`--fix-model` and `--allow-main`, ch. 8 git paragraph (branch guard), troubleshooting row "ralph stops before phase 1: on branch main", appendix `rulings.md`. **Guide** 15 pp (backups `.before-0.14.0` in `GitHub/` and `workshop-tutorial-build/`): version line, fix cycles remember (ch. 1), Watch-out on main, checklist row on rulings, stop row "on branch main", options `--fix-model` and `--allow-main`, `.phases/` row. **Deck** (backup `.before-0.14.0.pptx/.pdf`): slide 1 version, 13 "(ralph stops there)", 24 sixth checklist item (rulings), 25 row "on branch main (exit 1)" (9 rows, same table height), 27 row `--fix-model opus` (11 option rows, same height), notes of 13, 24, 25, 27; `deck.js` in step (backup `deck.before-0.14.0.js`); `GitHub/bc-harness-Workshop.pdf` re-exported. **HTML/PDF in `docs/`**: same changes in `meta-harness-tutorial/documento.html` (PDF 36 pp), `workshop-guide/documento.html` (14 pp), `workshop-slides/deck.html` + `speaker-notes.md` (30 slides); all three printed with "Paginação ok" and "Fontes ok" | 2026-12-21 |
| 0.15.0 (commit `8b3626d`, tag v0.15.0): gate 4, code review, from the superpowers comparison (G1, G6, G11). After gates 2/2b/3 pass, `gate4()` writes `.phases/review/<stem>.diff` (`write_review_package`: changed files; with git `git diff -U10 HEAD` of tracked ones, untracked files shown whole, cut at 300k chars) and runs a reviewer session (`role="review"`, `verifier_args(REVIEW_MODEL)`: the verifier's tools and `--verify-access`) with `REVIEW_TEMPLATE` (phase text, the attempts' rulings, earlier findings on a re-review). Output `REVIEW: CRITICAL|IMPORTANT|MINOR <file:line> — what — why` + `REVIEW-VERDICT: APPROVED|NEEDS-FIXES` (`parse_review`, deduped); no verdict → retried once, then the phase goes on unreviewed; a usage limit skips the review. `--review warn` (default, `RALPH_REVIEW`) reports; `fix` turns critical/important findings into one fix cycle (`REVIEW_FIX_CAUSE`: verify each, fix or rebut with RALPH-RULING) that is one of the phase's 3 attempts, so gates 2–3 run again, then one re-review; open findings only reported; none on the last attempt. Findings → `.phases/reviews.md` (PRESERVED_STATE) + `RUN_REVIEW` in the final report; cost counts in the phase. `--review-model` (default sonnet). `--final-review` (`RALPH_FINAL_REVIEW=1`, git only): after the run finishes the plan's last pending phase, `final_review()` reviews `merge-base(main|master|origin/…)..HEAD` (`.phases/review/branch.diff`, log `branch.review-final`), with `REVIEW-DECLINED:` lines; report only. `--summary` labels reviewer sessions. Tests `ReviewGate` (17), `FinalReview` (4); the fake claude has a review role (`MOCK_REVIEW`, default APPROVED) and `run_ralph` sets `RALPH_REVIEW=off` for the older tests. READMEs "New in 0.15.0", version 0.15.0. **Not done yet:** a live run to choose the default (warn vs fix) | 2026-12-21 |
| Docs for 0.15.0 (commit `8b3626d`, tag v0.15.0; scratchpad scripts `edit_tutorial_0150.py`, `guide_0150.py`, `deck_0150.py` on `d0150/`, `html_0150.py`). **Tutorial** 38 pp (backup `.before-0.15.0.docx`, copies `meta-harness-Tutorial v0.15.0.docx/.pdf`): cover note ends "0.15.0 gate 4, a code review of each phase (6.1)", step 6 path 0.15.0, Figure 7 table's Gates row, new H3 "Gate 4 — the code review (0.15.0+)" after gate 3's Rule (intro, sample output, five bullets), 6.2 row "Did the reviewer find something?", 6.3 row "ralph reports gate 4: NEEDS-FIXES", options `--review`, `--review-model`, `--final-review`, appendix `reviews.md, review/`. **Guide** 15 pp: version line, G4 row in the gates table (Figure 3 still draws G0–G3), checklist row, stop row "gate 4: NEEDS-FIXES" (not a stop), options `--review`, `--final-review`, `.phases/` row. **Deck** (backup `.before-0.15.0.pptx/.pdf`): slide 1 version; slide 10 "five gates", five narrower cards (shortened questions, 12.5 pt; the gates figure still shows G0–G3, said in the notes); slide 24 last checklist item "What did it decide, and the review find?"; slide 25 row "gate 4: NEEDS-FIXES" (10 rows, same height); slide 27 row `--review fix` (12 option rows, same height); notes of 10, 24, 25, 27; `deck.js` in step (backup `deck.before-0.15.0.js`); `GitHub/bc-harness-Workshop.pdf` re-exported. **HTML/PDF in `docs/`**: same changes; tutorial PDF 37 pp, guide 15, slides 30, all "Paginação ok" / "Fontes ok" | 2026-12-21 |
| 0.16.0 (commit `1b7c954`, tag v0.16.0): better plans, from the superpowers comparison (G7, G8). **`/plan`** (`commands/plan.md`): §3 checkpoint also presents 2–3 approaches (trade-off, recommendation) and drafted goals / non-goals / anti-goals (new section "Approaches and non-goals"); §5 passes them to the specifier and checks `## Approaches` + `## Goals and non-goals` in SPEC.md; §7 checks `## Global Constraints` / `## Review Focus` in PLAN.md, `### Global Constraints` / `### Review Focus` above Phase 1 in PHASES.md, one `<!-- no-go: -->` per non-goal, and (standard/complete) an Interfaces line per task in PLAN and PHASES; summary rows for approach and non-goals. **specifier**: inputs, step 4a, the two SPEC sections (always present). **planner**: Interfaces (Consumes/Produces, exact signatures, verified or copied verbatim) per task, step 5a Global Constraints (anti-goals, cross-cutting RNFs, architecture rules) + Review Focus (2–5 untested failure modes), step 5b self-review (coverage, consistency, non-goals, proportion, placeholders) reported in its summary; PHASES header sections + no-go lines; self-check extended. **`/init:project-phases`**: optional `**Interfaces:**` task line and `### Global Constraints` / `### Review Focus` under the Overview (CRLF kept; drift check OK). **ralph.py**: `plan_sections()` reads `##`/`###` Global Constraints / Review Focus above the first phase (a heading inside a phase stays the phase's); `CONSTRAINTS_SECTION` in every implementation prompt; `REVIEW_PLAN_SECTIONS` (constraints, focus, no-gos) in the gate 4 prompt; the mandatory rules and the verifier point at `Interfaces:` lines. Tests `PlanHeader` (6). The new /plan disk checks were run by hand on a sample PLAN/PHASES (pass, and catch a missing Interfaces line and a misplaced Review Focus); /plan itself was not run end to end. READMEs "New in 0.16.0", version 0.16.0. **Not done yet:** a real /plan run | 2026-12-21 |
| Docs for 0.16.0 (commit `1b7c954`, tag v0.16.0; scratchpad scripts `edit_tutorial_0160.py`, `guide_0160.py`, `deck_0160.py` on `d0160/`, `html_0160.py`). **Tutorial** 38 pp (backup `.before-0.16.0.docx`, copies `meta-harness-Tutorial v0.16.0.docx/.pdf`): cover note ends "0.16.0 better plans: approaches, non-goals, `Interfaces:` lines and Global Constraints (4.4, 11)"; step 6 path 0.16.0; 4.4 paragraph on `**Interfaces:**` and the Overview's Global Constraints / Review Focus; ch. 11 three paragraphs (approaches and the three lists; what the plan carries on; ralph and the planner self-review) with a PHASES.md header sample (code block + its empty spacing paragraph); gate 4's "What it looks for" bullet adds the plan's sections. **Guide** 15 pp: version line, `/plan` row in the pieces table, track B step 4 (kept at its old length: a longer one pushed ch. 5 onto a 16th page), track C step 1, a Workshop tip "What the plan pins down (0.16.0)" after track C's table. **Deck** (backup `.before-0.16.0.pptx/.pdf`): slide 1 version, slide 9 `/plan` card, slides 21 and 22 step text "criteria, approach, appetite, spec, questions, phases", notes of 9 and 22; `deck.js` in step (backup `deck.before-0.16.0.js`); `GitHub/bc-harness-Workshop.pdf` re-exported. **HTML/PDF in `docs/`**: same changes; tutorial PDF 38 pp, guide 15, slides 30, all "Paginação ok" / "Fontes ok" | 2026-12-21 |
| Life-cycle document updated from 0.13.0 to 0.16.0 (it was missed in the 0.14.0–0.16.0 docs passes). `docs/life-cycle/documento.html` → `docs/bc-harness-life-cycle.pdf` (16 pp). Source at that point: the HTML (now retired, see the next row). Changed: sixth wave in Table 1, rulings, fix-cycle history, gate 4, approaches / non-goals, interfaces, global constraints, review focus, branch guard, four rows in Table 3, limits (none of the three versions had run on a real feature), three appendix rows (32 versions, 14 external), references Meyer (1992) and Vincent (2026). Figures 2–4 of the text (`figura-1/2/4.png`) redrawn with G4 by `document/figures_life_cycle.py`; the shared figure scripts are unchanged, so the tutorial, guide and deck still show G0–G3. Rule of that document: keep *origin* (where an idea came from) apart from *support* (literature), cite only verified sources, and update `provenance.md` with it | 2026-12-21 |
| **Life-cycle document moved to Word.** The only source is now `docs/bc-harness-life-cycle.docx`; `docs/bc-harness-life-cycle.pdf` is printed from it (16 pp). The HTML in `docs/life-cycle/` and in `harness_studies/08_bc-harness-sdlc/document/` is retired (comment at the top); the conversion script was one-off, never rerun it. **For a release:** edit the .docx in Word (new row in Table 4 and in Table 1 if it is a new wave, the counts under Table 1, the mechanism's section, Table 3, limits, references), save, then `powershell -ExecutionPolicy Bypass -File ../office-templates-build/print_docx.ps1 docs/bc-harness-life-cycle.docx`, and update `provenance.md`. Built on the Coder Ivy template styles; figure/table numbers are SEQ fields and references REF fields (their bookmarks hold the number only: one that starts the caption paragraph swallows text inserted before it); footer date = SAVEDATE. Figures: redraw with `harness_studies/…/document/figures_life_cycle.py <folder>`, then Change Picture in Word. **Fonts:** static Red Hat cuts are embedded in the file (`office-templates-build/embed_static_fonts.py`), because Word prints the installed variable fonts without real bold; the tutorials and the guide were fixed the same way, see the next row | 2026-12-21 |
| **Real bold in the Word files.** Word prints only the regular outlines of the installed Red Hat variable fonts. `embed_static_fonts.py` applied to `meta-harness-Tutorial.docx`, `basic-harness-Tutorial.docx` and `bc-harness-Workshop-Guide.docx` (masters, `docs/` copies, the v0.16.0 snapshot, `workshop-tutorial-build/out.*`; backups `.before-bold`), PDFs in `GitHub/` reprinted: 38, 35 and 15 pp, same text on every page. **The font names in these files are now `Red Hat … Static`:** after a scripted edit or a guide rebuild (which write `Red Hat Mono` etc.), run `embed_static_fonts.py` again before printing; it only renames what is new. A guide rebuild from the fixed tutorial was tested. The deck was fixed too, see the next row. Both Office templates are fixed too; the Word one needs the static fonts installed (done on this machine 2026-12-21 with `office-templates-build/install-static-fonts.ps1`, run by the user; checked with a new document; see that folder's README) | 2026-12-21 |
| **Real bold in the deck.** `bc-harness-Workshop.pptx` embeds static Red Hat Text and Display (`office-templates-build/embed_static_fonts_pptx.py`; backups `.before-bold`); font names are now `Red Hat … Static`, so run the script again after an XML edit that adds text in `Red Hat Text` / `Red Hat Display`. `GitHub/bc-harness-Workshop.pdf` reprinted with `print_pptx.ps1`: 28 slides, same text and line breaks. The first save in PowerPoint embeds Consolas and others as well (a few MB) | 2026-12-21 |
| Docs for 0.13.0 (in the v0.13.0 commit). **Tutorial** 40 pp (backup `.before-0.13.0.docx`, copies `meta-harness-Tutorial v0.13.0.docx/.pdf`): the cover 0.7.7 note had to lose two asides ("Claude Code's `--strict-mcp-config`" and the `.mcp.json` example) to fit "0.13.0 `--scope-check deny`" — appending pushed Contents to p4; step 6 path 0.13.0; options row `--scope-check warn|deny|off`; 6.2 sentence on deny; ch. 8 Safety callout sentence. **Guide** 15 pp (backup `.before-0.13.0`): version line, checklist row "also the edits it blocked", cheat-sheet row. **Deck** (backup `.before-0.13.0.pptx`): slide 1 version, slide 27 `--scope-check deny` row (options rows now 0.54 in, ten rows), its notes. PDFs of the tutorial and the guide made | 2026-12-11 |
| Docs for 0.11.0–0.12.0 (commits `d9134d8` tutorial, `f32563e` guide + deck). **Tutorial** (39 pp, backup `.before-0.12.0.docx`, copy `meta-harness-Tutorial v0.12.0.docx`): cover 0.7.7 note shortened and ends with 0.11.0 (6.1) and 0.12.0 (6.4), 0.7.5 note "until 0.12.0", install step 6 path 0.12.0, 6.1 bullet "Cost after every phase" and H3 "Gate 2 baseline" (p24), options rows `--appetite-cost`/`--appetite-cost-unit` and `--baseline`, 6.4 four signals with a Cost burn row (p27), re-bet replaces the command line, ch. 8 phase-only commits. No PDF: Word's export hung that day. **Guide** (15 pp, backup `.before-0.12.0.docx/.pdf`, PDF made): version line, ch. 3 cost report and `--appetite-cost 5`, tracks A/B step 1 phase-only commits, ch. 7 intro cost, APPETITE row `[h]ammer`/`[r]e-bet`/`[s]top` incl. cost, new row "gate 2 PASSED — red only on N test(s) that already failed" (not a stop), cheat-sheet rows `--appetite-cost`, `--baseline`. **Deck** (backup `.before-0.12.0.pptx`): slide 1 version, slide 18 optional cost-cap line under the appetite, slide 25 APPETITE row, slide 27 `--appetite-cost CAP` row, notes of slides 18, 20, 25; changed slides checked as PNGs | 2026-12-11 |
| 0.11.2: `Usage.combine` — a session resumed after a background task emits a second `init` and a second `result`; `total_cost_usd` is the running total (same in both), `usage` covers only the resumed part. Live progress and `_summarize_events` now keep the larger cost and add tokens (summary also adds duration and turns, dedupes RALPH-DISCOVERED); the second `init` prints "session resumed". Seen on search_project Phase 3 (170k shown vs 4.7M real). Tests `CostAndTokens` resumed-session pair (red on 0.11.1) | 2026-12-09 |
| READMEs (EN and pt-BR): "Two windows" subsection in Workflow overview | 2026-11-30 |
| Deck slide 6: architecture diagram (slide 8 since 2026-12-09) | 2026-12-03 |
| Deck slides 5-6, the harness vs an ad-hoc AI chat: "What a harness adds to an AI chat" (six cards with an "In a chat:" contrast line: decisions kept in files, invisible stack decided, checks it runs itself, a fresh session per phase, your scope and budget, a trail you can review) and "The invisible stack" figure (prototype 2 layers vs production 12, after CEIA-UFG p. 9; where /init, /plan and the phases handle them). Speaker notes on both; deck.js and retheme_brand.py in step; deck.js syntax-checked but not test-built (the scratchpad's pptxgenjs copy was wiped) | 2026-12-09 |

**search_project, query-age feature.**
- All 5 phases are done.
- §15 is recorded: commit `b34be16`.
- The user then made commit `bd95e82` "added new age examples".
- The branch is in sync with origin, so the user pushed it.
- No reindex is needed: product age is computed in memory by `SellerIndex.build`. The running API needs a restart or redeploy, plus `QUERY_AWARE=true` (and `QUERY_AGE` true, the default).

**DEFERRED by the user. Don't propose these unless asked.**
- Stage 3: restricting the tools of the `[c]hoose` discovered-work sessions.
- The rest of stage 4 parity with ralph.sh: `--from`, `--max-cycles`, codex engine, dashboard state.
- The decision on pytest exit code 5 ("no tests collected").

**SETTLED. Don't reverse.**
- The verifier defaults to `--verify-access shell`, not read-only. The user dislikes permission prompts.
- Leave ralph.sh's permissions as they are. Its verifier isn't truly read-only, because `--dangerously-skip-permissions` overrides `--allowedTools`. The user knows and accepted this.
- ralph.py is the runner that `/prepare` points users to.

**PENDING.** Nothing is in flight; see section 5.

## 3. Results, decisions & formulas

### ralph.py 0.7.4 — the silent re-bet fix

- **The bug:** in Phase 4 of search_project, the `[c]hoose` apply session (APPLY_TEMPLATE) edited PHASES.md and quietly changed `<!-- appetite: phases=4 -->`.
- **The fix has two parts:**
  - APPLY_TEMPLATE now forbids touching `<!-- appetite: … -->`, `<!-- appetite-override: … -->` and `<!-- no-go: … -->` lines. It also says to add `## Phase N: Title` after the last phase when no pending phase fits.
  - `restore_meta_lines(input_file, before)` runs after the apply session. It compares the `_META` lines, and if they differ, it re-anchors the old meta lines by their index among the ordinary lines and warns.
- **The final loop** re-reads the appetite. The report prints "the next run stops at the appetite check" when there are over-budget reasons, the run wasn't stopped by the budget, and phases are still pending.
- **Tests:** class `PlanEditKeepsBudget`, 4 tests in `scripts/test_ralph_py.py`. They fail on 0.7.3 (proved with `RALPH_PY` pointing at the 0.7.3 cache copy).
- **Proven in practice:** Phase 5's run stopped at APPETITE (5/4), and the user recorded a re-bet: `appetite-override: phases=5 reason="computes the AC 8 counts…" date=2026-11-30`.

### Gate 3 rules

`--verify auto` skips the verifier only when the first attempt wrote code, the suite is green, and the phase never failed before.

### search_project §15 numbers (docs/verification.md, checked and committed)

- **Judged precision@10:** 1.0 for every query except "sunga menino", which went 0.3 → 1.0. The mean went 0.9 → 1.0.
- **RF-23:** homem aranha 0, mulher maravilha 0, so the exemption is off.
- **AC 8:** 0 masculine, 0 adult of 10. Judge Luiz, 2026-11-30.
- **Caveats** (stated to the user, not in the doc):
  - It's a ceiling effect: most queries were already at 1.0.
  - "pijama menina" had the same top 10 before and after.
  - The AC 8 count is circular with the age filter: it's computed with the engine's own classifier.
- **Judging rule the user confirmed:** for "sunga menino", a product showing an adult male counts as wrong.

### Two-window routine

The harness runs in the Claude Code CLI. One Claude Desktop session stays open on the project for the whole change.
- **What Desktop does:**
  - drafts `/init` and `/plan` descriptions;
  - explains the command questions;
  - checks the saved terminal log after every `--step`;
  - advises at APPETITE and DISCOVERED WORK stops.
- **Rule:** while ralph runs, Desktop only reads.
- **Why the terminal output is the log to save:** the gate verdicts, the file list and the final report appear only there, not in `.phases/logs/`.
- **Where it's documented:**
  - workshop guide: chapter 2 section and a chapter 7 tip;
  - deck: slide 14;
  - tutorial: chapter 3 "Two windows", the cover paragraph, the 6.1 step 3 sentence, and a chapter 13 checklist row;
  - both READMEs.

### Architecture slide (deck slide 8, was 6)

- **Source:** follows `docs/architecture.html`. Commands are thin routers (except `/init:*`, which interview you and write directly); 8 subagents; `venv-guard` PreToolUse hook (`hooks/hooks.json`); ralph.py outside Claude Code.
- **Three areas:** the plugin, the terminal/ralph, and the project's files with what writes each. The left column shows You and Claude Desktop.

## 4. Artifacts & locations (all under `GitHub/`)

**Version history (2026-12-09).** `bc-harness-py/` ↔ `coderivy-ai/bc-harness-py` (private).
- **Source:** `bc-harness-archive/`, 17 zips `beer-and-code-harness-python vX.Y.Z <date>.zip`. The two v0.6.0 zips are
  byte-identical, so 16 version commits. Commit dates are the zip dates (same-day versions spaced by hours);
  author Luiz Guedes with the coderivy.ai email (set in the repo's own git config, global config untouched).
- **Commit messages:** from the README's "New in"/"Fixed in" notes (0.6.4 on; 0.7.4 covers 0.7.1–0.7.4, which were
  not archived separately), and for 0.3.6–0.6.3 and 0.7.0 from ralph.py's docstring and the diffs between zips.
- **Docs moved, at the user's request:** `meta-harness-Tutorial vX.docx` (0.3.6–0.6.0, at the plugin root or next to
  it in the zip) → `docs/meta-harness-Tutorial.docx`; 0.6.1's `bc-harness Architecture.docx/.html/.md` → `docs/`. Each
  commit body lists what it moved.
- **Left out:** the tutorial PDFs (user's choice; up to 5.6 MB each), `__pycache__`, `.ruff_cache`, `.pytest_cache`.
- **Checked:** every tag's tree matches its zip file for file (minus those exclusions); HEAD matched the working folder.
- **Build scripts** (scratchpad): `build_history.py` (all commit messages are in it), `verify_history.py`.

**Plugin** (`bc-harness-py/`; formerly `beer-and-code-harness-python/`)

| File | Purpose |
|---|---|
| `scripts/ralph.py` | phase loop, 0.9.0: `named_tests`, `missing_tests`, `check_named_tests` (gate 2b); 0.8.0: `SessionSummary`, `_summarize_events`, `build_summary`, `print_summary`; 0.7.8: `MODEL`, `session_model_args`; 0.7.7: `session_mcp_args`, `describe_mcp`; 0.7.6: `phase_areas`, `read_protected`, `scope_findings`, `scope_check`, `scope_prompt` (scope check); 0.7.5: `Usage`, `parse_json_reply`, `engine_mark`/`record_engine_time` (cost and tokens); 0.7.4 `restore_meta_lines` |
| `scripts/test_ralph_py.py` | red/green suite with a fake claude (143 passed, 1 skipped with 0.13.0); `ScopeDeny`, `ProtectHook` are 0.13.0; `CostCap`, `CostCapRebet` are 0.12.0; `GateTwoBaseline`, `FailingTestsParsing` are 0.11.0 (+6 `GateTwoBaseline` tests in 0.11.1); `NamedTests`, `NamedTestsParsing` are 0.9.0; `SessionSummaryCommand` is 0.8.0 (the fake engine takes `events`); `ImplementationModel` is 0.7.8; `StrictMcp`, `SessionMcpArgs` are 0.7.7; `ScopeCheck`, `ScopeAreas` are 0.7.6; `CostAndTokens`, `UsageFormat` are 0.7.5 |
| `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | version 0.13.0 |
| `README.md`, `README.pt-BR.md` | "Fixed in 0.7.4" paragraphs, plus the "Two windows" subsection after Workflow overview |
| `docs/meta-harness-Tutorial.docx`, `docs/basic-harness-Tutorial.docx`, `docs/bc-harness-Workshop-Guide.docx`, `docs/bc-harness-Workshop.pptx` | copies of the masters in `GitHub/` (restyled, 2026-12-11) |
| `docs/*.pdf` + `docs/life-cycle/`, `meta-harness-tutorial/`, `basic-harness-tutorial/`, `workshop-guide/`, `workshop-slides/` | Coder Ivy-format PDFs and their HTML sources (skills `technical-document-layout`, `presentation-layout`); `bc-harness-life-cycle.pdf` is the design-rationale draft from `harness_studies` |
| `docs/architecture.html` | existing architecture page (mermaid); the slide-6 source of truth |
| `HANDOFF_bc-harness-plugin.md` | this file |

**Tutorial** (`GitHub/`)

| File | Purpose |
|---|---|
| `meta-harness-Tutorial.docx` | master tutorial, 34 pp since the Coder Ivy restyle (2026-12-11; backup `.before-restyle.docx`; `v0.13.0.docx/.pdf` updated too); before that 40 pp since 2026-12-11 for 0.13.0 (backup `.before-0.13.0.docx`, copies `v0.13.0.docx/.pdf`); 39 pp for 0.12.0 (0.12.0 edits, backup `.before-0.12.0.docx`, copy `meta-harness-Tutorial v0.12.0.docx`; no PDF of it yet); 38 pp since 2026-12-09 (ch. 3 install section, backup `.before-install.docx`; ch. 1 "What it adds to working in an AI chat" with the six-point table and the invisible stack as Figure 4, rId70, so the old Figures 4-8 are now 5-9, backup `.before-advantages.docx`); copied to `meta-harness-Tutorial v0.9.0.docx/.pdf` and the repo's `docs/`; Figure 3 is the architecture (rId60), Figures 4–8 renumbered. **Also the template that the workshop build unpacks** |
| `basic-harness-Tutorial.docx` | the basic tutorial (plugin 0.3.x era), 32 pp since the restyle (backup `.before-restyle.docx`); built by `basic-tutorial-build/` |
| `meta-harness-Tutorial.before-architecture.docx` | backup before the architecture figure |
| `meta-harness-Tutorial v0.7.4.docx` / `.pdf` | snapshot equal to the master |
| `meta-harness-Tutorial.before-desktop.docx` | backup before the two-window edit |
| `meta-harness-Tutorial v0.4.0…v0.7.2.*` | older snapshots (no 0.7.3) |

**Workshop** (`GitHub/` and `GitHub/workshop-tutorial-build/`)

| File | Purpose |
|---|---|
| `bc-harness-Workshop-Guide.docx` / `.pdf` | handout, 14 pp since the restyle (backup `.before-restyle.docx/.pdf`; the `.pdf` here is Word's export, the one in `docs/` is the skill-format PDF); before that 15 pp since 2026-12-11, for 0.13.0 (backup `.before-0.13.0`) and before that 0.12.0 (backup `.before-0.12.0.docx/.pdf`; page 13 holds only ch. 7's "Where to fix" callout and page 15 only the last two Files rows; cut words to get back to 13); 13 pp since 2026-12-09 (ch. 1 "What it adds to working in an AI chat": the six-point harness-vs-chat table and Figure 4, the invisible stack; tracks is now Figure 5; backup `.before-advantages.docx/.pdf`), built by `workshop-tutorial-build/build.py`; ch. 2 has the Claude Code install and the repo-based plugin install (backup `.before-install.docx/.pdf`) |
| `bc-harness-Workshop.pptx` | deck, 28 slides on the Coder Ivy template's layouts since 2026-12-11 (1 Capa; 3, 11, 15, 19, 23 Capítulo; 28 Fechamento; rest Conteúdo; eyebrow labels added; real footer and slide numbers; backup `.before-restyle.pptx`); slides 5-6 harness vs chat (cards, invisible stack), slide 8 architecture, slide 12 setup (install panel), slide 14 two windows, slide 24 review checklist (the setup slide is `slide9.xml` in the package: file names don't follow show order) |
| `bc-harness-Workshop.before-*.pptx` | backups at each step (`.before-restyle` is the newest) |
| `bc-harness-Workshop - 2026-11-30.pptx`, `… - Copy.pptx` | the user's own copies; leave them alone |
| `workshop-tutorial-build/build.py` (+ `build.before-*.py`; `deck.before-0.12.0.js`; not in any git repo) | guide text (tutlib helpers: H1/H2/P/TABLE/TIP/RULE/WARN/CODE) |
| `workshop-tutorial-build/deck.js` | pptxgenjs source of the deck (has the two-window, architecture and the two harness-vs-chat slides). Matches the deck's content, not its restyled look: a rebuild from it would lose the template |
| `office-templates-build/` (not in any git repo) | builds the Office templates (`make_dotx.py`, `make_potx.ps1`), restyles the tutorial-family .docx (`restyle_docx.py`), draws the brand figures (`brand_figures.py` into `figures/`), installs and checks the fonts (`install-fonts.ps1`, `check-fonts.ps1`); README has every command |
| `OneDrive/Documents/Modelos Personalizados do Office/` | the templates `Coder Ivy - Documento técnico.dotx` and `Coder Ivy - Apresentação.potx`, and `Fontes Coder Ivy/` (Red Hat Display/Text/Mono, Outfit, OFL; installed) |
| `workshop-tutorial-build/figures.py` | `tracks()`, `architecture()`, `frame()`; also copies stages/gates from `../meta-harness-tutorial-build/fig/` |
| `workshop-tutorial-build/figures_brand.py` | brand-palette versions: `fig/brand-{stages,gates,tracks,architecture}.png` |
| `workshop-tutorial-build/retheme_brand.py`, `recolor_company.py` | post-theme fix-ups; figures are now found **by alt text**, not slide number |
| `workshop-tutorial-build/README.md` | full rebuild recipe for the guide and the deck |

**search_project**
- `docs/verification.md` holds §15.
- `examples/age_manual_steps.py` is the runner (measure/record, AC8_SQL).
- `examples/runs/age_*.json` and `age_judgements.json` hold the runs and judgements.
- `.spec/logs/E0*-…txt` are the ralph logs the user saves.

**Rebuild the workshop guide** (Git Bash, from `workshop-tutorial-build/`):
```bash
python figures.py fig
rm -rf u && python -c "import zipfile; zipfile.ZipFile('../meta-harness-Tutorial.docx').extractall('u')"
PYTHONIOENCODING=utf-8 python build.py
rm -f out.docx && (cd u && python -c "
import zipfile, os
with zipfile.ZipFile('../out.docx','w',zipfile.ZIP_DEFLATED) as z:
    z.write('[Content_Types].xml')
    for root,_,files in os.walk('.'):
        for f in files:
            p=os.path.relpath(os.path.join(root,f)).replace(os.sep,'/')
            if p!='[Content_Types].xml': z.write(p,p)
")
```
Then, in PowerShell, update the TOC and export the PDF, and copy both files to `GitHub/`:
```powershell
$p=(Resolve-Path "out.docx").Path; $w=New-Object -ComObject Word.Application; $w.DisplayAlerts=0; $d=$w.Documents.Open($p); $d.TablesOfContents.Item(1).Update(); $d.Save(); $d.ExportAsFixedFormat(($p -replace 'docx$','pdf'),17); $d.Close(); $w.Quit()
```


### Harness gap analysis (2026-12-08, Meri Nova "What the Heck is Agent Harness")

Against the article's 8 components, the gaps found were, in order: (1) cost/tokens — DONE in 0.7.5; (2) scope check — DONE in 0.7.6 as a warning gate (a PreToolUse deny hook was not done: it would block mid-session, and the user asked for a warning); (3) MCP surface — DONE in 0.7.7 as `--strict-mcp`, off by default at the user's request; (4) implementation `--model` — DONE in 0.7.8; (5) lower: a `.jsonl` trajectory summary — DONE in 0.8.0 (`--summary`); container/worktree isolation docs — open. Not gaps by design: no mid-phase resume/branching, no compaction (fresh session per phase). Multi-provider = deferred codex item.

## 5. Open items / next steps

000. **Pending on the user (2026-12-11):** review draft 1 of the life-cycle document (`harness_studies/08_bc-harness-sdlc/document/`, also `docs/bc-harness-life-cycle.pdf`; that track's progress is in `harness_studies/00_progress.md`). (The Red Hat/Outfit fonts were installed on 2026-12-11.) The deck was checked with the real fonts the same day: titles fit (the cramping was the fallback font); slide 21's title box was widened to one line; the arrows on slides 12, 16, 24 and 28 (not in Red Hat) became words, as the skill asks; the four check-mark icons on slide 12 use Segoe UI Symbol. `deck.js` has the same wording; backups `.before-fontfix`.
00. **Try `--scope-check deny` on a real project** (released in 0.13.0, 2026-12-11): only the hook itself was checked live; a full ralph run with it has not been tried.
0. **A new plugin version** (ask before committing or pushing): edit in `GitHub/bc-harness-py/`, bump both
   manifests, commit with the README's "New in" text as the message, tag `vX.Y.Z`, push `main` with
   `--follow-tags`, and push the tag itself (`git push origin vX.Y.Z`: the tags are lightweight, which
   `--follow-tags` skips; seen on v0.13.0), then the user runs `claude plugin update bc-harness-py@beer-and-code` (not `marketplace update` +
   `install`: for this directory marketplace those don't create the new cache folder, §1). Keep caches and PDFs out of commits: `git add -A` picked up
   `scripts/__pycache__/ralph.cpython-312.pyc` in 0.11.0 (it stays in the `v0.11.0` tag); since `4ccb261` the
   `.gitignore` ignores `__pycache__/`, `*.pyc`, `.pytest_cache/` and `.ruff_cache/`. Check `git status` before committing.

1. **Before the workshop:** participants need read access to the private `coderivy-ai/bc-harness-py` (e.g. a coderivy-ai team), or `claude plugin marketplace add coderivy-ai/bc-harness-py` fails with "Repository not found". It installs the default branch `main`, not a tag; there is no option to pin one, and updates come with `claude plugin marketplace update beer-and-code`.
2. ~~**Deck: the advantages of the harness over ad-hoc chat**~~ DONE 2026-12-09: deck slides 5-6, guide ch. 1 (Figure 4), tutorial ch. 1 (Figure 4). Facts for it: `/init` forces an explicit decision on all 12 production layers (CEIA-UFG: coding is 11% of a developer's time, p. 8, and the report places the other 89% in the invisible stack, p. 9; it does not say 89% of the work is outside the prototype) and builds and verifies the `in` ones; since 0.10.0 `/plan` does the same per feature. `/prepare` and `/ai-context` don't use the layers. Also: gates 0-3 + 2b, scope check, appetite, cost, specs as the source of truth, one fresh session per phase.
3. ~~**search_project's stale `scripts/ralph.py`**~~ DONE 2026-12-09: deleted at the user's request in its own commit `e3c3dd0` on `feature/standalone-local` (not pushed), after ralph finished Phase 1 of `multimodal-search-input` (`17fdc0c`). `pyproject.toml`'s lint exclusion and `tests/test_lint_config.py` stay (they don't need the file; test passes).
3a. ~~**Gate 2 has no baseline of already-failing tests**~~ DONE in 0.11.0 (seen 2026-12-09): 2 tests in search_project's `tests/examples/test_age_manual_steps.py` were red since `b34be16` (§15 judged; tests still expected "pending"), so Phase 1 of `multimodal-search-input` went into a fix cycle that rewrote them inside the feature's commit. Since 0.11.0 ralph records them before phase 1, warns, and fails a phase only on new failures. Exercised on search_project Phase 2 (2026-12-09): the suite was green, the baseline said so (3 min), and the phase passed every gate; the run showed the three issues fixed in 0.11.1.
4. **Try 0.10.0's layer check on a real feature.** `/plan`'s new checkpoint has not run live (it needs the interactive question batch). On search_project, which has an Operational Profile: does it list the right layers, draft ACs from the profile, and produce `(Lnn)` requirements and `Layers:`/`Camadas:` tasks that pass its disk checks?
5. **Remaining harness gap** (lower priority, user picks): container/worktree isolation docs (see the gap analysis above); the protected-path deny hook is done in 0.13.0 (file tools only). Claude Code's sandbox (OS-enforced filesystem and network limits) does not run on native Windows: for this user it means WSL2 or a container. Tutorial/guide/deck mention 0.7.6–0.9.0 only briefly: tutorial cover sentences (all on the cover page, which is full — the next note must go elsewhere or a blank page 3 appears) plus notes in 6.1 (--summary) and 6.2 (scope check, gate 2b); guide checklist row "ralph checks the names (gate 2b)"; deck slide 1 version and slide 22 checklist line. Backups `*.before-0.7.6` … `*.before-0.9.0` (.docx/.pptx) sit in GitHub/; edit scripts `edit_tutorial_076.py` … `_090.py` are in the session scratchpad (may be gone).
6. **Check the deck title on the presenting machine.** The architecture slide's (now slide 8) title renders as "plug in" in the PowerPoint export; the XML text is "plugin". It's probably the template's title styling with Red Hat Display. Ask the user before changing anything.
7. ~~Architecture in the tutorial and guide~~ DONE 2026-12-03: tutorial Figure 3 (ch. 1 "How the harness is built"), guide Figure 2 (ch. 1 "How the pieces fit together"). Scratchpad script: `edit_tutorial_architecture.py`.
8. **Restart the search_project API.** If deployed, it needs a restart or redeploy for query age, with `QUERY_AWARE=true`. That's the user's action.
9. **The deferred plugin items** in section 2, only if the user asks.
10. **Old `.phases/` files in a commit.** search_project's Phase 2 commit included `.phases/` files, likely tracked before the 0.7.1 exclude. This was never raised with the user. Offer `git rm -r --cached .phases` on a branch if it matters.

## 6. Gotchas & environment

- **The installed plugin loads in place** from `GitHub/bc-harness-py`: edits take effect after `/reload-plugins` or a new session, without committing or reinstalling (`gitCommitSha` in installed_plugins.json is only bookkeeping). Participants who install from GitHub get changes only after a push to `main` and a `marketplace update`.
- **The tutorial's cover page is full** (version notes 0.7.5–0.9.0). Its page count is 38 since the harness-vs-chat section; check for a blank page 3 after any cover edit. The tutorial is 34 pp since the Coder Ivy restyle (cover p1–2, Contents p3) — but those PDFs were rendered in Cambria (Red Hat fonts not picked up by Word then); with the fonts installed Word gives 37 pp for the 0.13.0 tutorial and 38 for 0.14.0, and the guide 15 (was 14). Check a PDF's fonts with pypdf before comparing page counts; before it, the 0.13.0 cover note had to cut words to fit, so check the cover after any version note. The guide is 15 pp since 0.12.0, with two nearly empty pages (13 and 15); check each rebuild's pages.

- **History repo quirks.** The plugin's own `.gitignore` listed `docs` until 0.6.3, so those commits needed
  `git add -f docs`. The 0.6.1 zip had no tutorial, so `docs/meta-harness-Tutorial.docx` is deleted in 0.6.1 and
  back in 0.6.3 (faithful to the archive). v0.4.0's `plugin.json` still says 0.3.6. There is no `gh` CLI: the user
  creates GitHub repos on github.com; git pushes with the stored credential (user `Luiz-Guedes`), and a brand-new
  repo answered "Repository not found" until the user finished creating it.

- **venv-guard blocks bare `python`** when the shell's cwd is a project with `.venv/` (e.g. after `cd search_project`). Use `../../search_project/.venv/Scripts/python.exe` for the plugin's scripts; its ruff has more rules than the global one (12 pre-existing findings in ralph.py + tests, 0.8.0).

- **Edit the right ralph.py.** The plugin folder isn't git: no `git show HEAD:`. To prove a test red against an older version, point `RALPH_PY` at the cache copy, e.g. `…/cache/beer-and-code/bc-harness-py/0.7.3/scripts/ralph.py`.
  - Users run the **cache** copy, so source changes need a version bump and `claude plugin update` (here) or `marketplace update` + `install` (GitHub installs).
- **Line endings differ per file.** `ralph.py`, the READMEs and this handoff are CRLF; `test_ralph_py.py` is LF. A script that does `Path.read_text` + `write_text` on Windows rewrites every line ending as CRLF (seen 2026-12-21: a 4,000-line diff). Use `open(f, 'rb')` / `write_bytes`, or check `git diff --stat` after editing.
- **Don't write Python inside Bash heredocs.** `'\\n'` and escapes in them broke twice; use the Edit tool, or write a `.py` file and run it.
- **Pyright noise.** It flags `figures.py` with "Module is not callable" because `figures` is both a module and a file name. The scripts run fine; ignore it.
- **The deck can't simply be rebuilt.** The live pptx was themed in PowerPoint and then post-processed (`recolor_company.py`, then `retheme_brand.py`).
  - Add or edit slides by unpacking the zip and editing the XML.
  - Duplicate slides with the pptx skill's `scripts/add_slide.py un/ slideN.xml --after slideM.xml`. It doesn't create a notes slide, so copy `notesSlideN.xml` and its rels and add a Content_Types override yourself, as the `deck/make_*.py` scripts did.
  - Repack with `(cd un && zip -qXrD ../out.pptx '[Content_Types].xml' .)`.
  - Then run `python <pptx skill>/scripts/office/validate.py out.pptx --original <old deck>`.
  - Also update `deck.js` so a rebuild keeps the change.
- **Slide numbers shift** whenever a slide is added. Never map figures or slides by number; the re-theme scripts now use the picture alt text (`descr`).
- **The workshop build depends on the tutorial.** `build.py` unpacks `meta-harness-Tutorial.docx` as its template and finds the cover and TOC by structure. After editing the tutorial, rebuild the guide and diff the body text; only the TOC should differ.
- **Docx edits:**
  - Use lxml deep-copies of existing paragraphs, tables and callouts so the styles stay the template's: `Ttulo1` / `Ttulo2` are Heading 1/2. Since the restyle the Rule callout is a blue (`1D55C4`) left border with fill `E8EEF9`, Tips fill `EEF2F8`, code is Red Hat Mono (`0B1F5C` in blocks, `1D55C4` inline). A new edit made with the old colours is fixed by running `office-templates-build/restyle_docx.py` again (it only changes what is still old).
  - Strip bookmarks from cloned headings and remove duplicate `w14:paraId`s.
  - In tutlib's `TABLE`, backticks inside `*italic*` text are not parsed; they show up literally.
- **Exports and checks:**
  - Use Word or PowerPoint COM for the TOC update, PDF export and slide PNGs (`Slides.Item(n).Export(path,"PNG",1600,900)`).
  - Refresh a table of contents **twice**: one update left "Error! Bookmark not defined" on the guide's first three entries.
  - PowerPoint automation often leaves a POWERPNT process (and once an error popup) after `Quit()`: record the PIDs before, stop only the new ones after. PowerShell 5.1 scripts with accents must be saved as UTF-8 with BOM.
  - The Red Hat and Outfit fonts are installed for this Windows user since 2026-12-11, by `office-templates-build/install-fonts.ps1` run in the user's own terminal (the Terminal panel's `run_in_terminal`), not from the app's shell: the app's AppData and HKCU writes stay private to it, so Office would not see fonts installed there. `check-fonts.ps1` lists what Windows sees. Earlier Word/PowerPoint renders in this handoff used fallback fonts.
  - Word COM can hang on `SaveAs2` / `ExportAsFixedFormat` (2026-12-11: every try on the tutorial, even the unchanged original, with `/a`, in or out of the sandbox; the Acrobat add-in was loaded). Open + TOC update + `Save()` + `ComputeStatistics` still worked, and an hour later the guide's PDF export worked. Run Office COM in `Start-Job` with `Wait-Job -Timeout` and stop only the WINWORD processes that job started.
  - The deck's slide file names don't follow the show order: map them through `presentation.xml` `sldIdLst` before exporting by position (slide14.xml is slide 18).
  - `pdftotext` and `pdftoppm` work from Git Bash; the "No display font for Symbol" warnings are harmless.
- **search_project rules** (from its CLAUDE.md):
  - Use only `.venv/Scripts/python.exe`.
  - Tests use a MySQL testcontainer, so Docker must be running.
  - Never connect to the real MySQL, never write to `products`, and never run alembic or seeds against a real database.
- **Ask before:** committing or pushing anything; touching the user's own copies of files.

## Takeaways

- The plugin lives in `GitHub/bc-harness-py/` = `coderivy-ai/bc-harness-py` (tags v0.3.6–v0.13.0), and is installed from there.
- The plugin is at 0.13.0 (`--scope-check deny`, a PreToolUse hook that blocks edits of protected files; 0.12.0 cost cap `--appetite-cost`, per-phase cost report; 0.11.2 tokens of resumed sessions; 0.11.1 next command, baseline fingerprint and phase-only commits fixed; 0.11.0 gate 2 baseline; 0.10.2 portable ralph command; 0.10.1 ralph command from the installed plugin; 0.10.0 `/plan` checks the 12 production layers per feature; 0.9.1 install docs; 0.9.0 gate 2b named tests, `--test-names fix`; 0.8.0 `--summary`; 0.7.8 `--model`; 0.7.7 `--strict-mcp`, off by default; 0.7.6 scope check warning gate; 0.7.5 cost and tokens) and all its tests are green.
- The budget only grows through a re-bet the developer records; ralph undoes any silent change.
- The deck is edited by XML or in PowerPoint on the Coder Ivy template's layouts, never rebuilt; `deck.js` only matches its content.
- The tutorial is also the workshop guide's template: edit one, rebuild and check the other.
- Tutorial, guide and deck describe 0.16.0 (docs updated 2026-12-21; 0.13.0 released 2026-12-11) and use the Coder Ivy templates; each also exists as a Coder Ivy-format PDF with an HTML source in `docs/`. Both formats are sources: change both.
- **A release's docs are four documents, not three:** tutorial, guide, deck **and the life-cycle document** (`docs/bc-harness-life-cycle.docx`, Word only, printed to PDF).
- Shell verifier default and ralph.sh permissions are settled; don't reopen them.
