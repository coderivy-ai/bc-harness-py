#!/usr/bin/env python3
"""
ralph.py — phase orchestrator.

Live progress (since 0.5.0). The engine runs with `--output-format stream-json`
and the prompt carries the same progress protocol as ralph.sh: the agent writes
`RALPH-TASK <n> START` before item n and `RALPH-TASK <n> DONE` when its code and
tests are ready (n = position of the `- [ ]` item in the phase). ralph prints a
"Starting" / "Finished" line for each, with the item's title from the plan, plus
the test runs, while the phase is running. `--progress` picks how much: `tasks`
(default), `tools` (also every edit and command) or `off`. The phase log
(.phases/logs/<phase>.log) keeps the readable progress lines and the agent's
final reply; the raw event stream goes to <phase>.jsonl beside it.

Choose a solution (since 0.6.0). Each open item of .phases/discovered.md is
decided with [n]o-go, [p]lanned, [l]eave open, or [c]hoose. [c]hoose asks a
read-only Claude session for 2-4 solutions (`plan` or `no-go`); the developer
picks one or types their own. A no-go is recorded as before. A plan solution is
written into the plan by a second session that edits only the plan and the spec
files, never a finished phase. The item becomes [planned] only when the plan
really changed, and the phases are re-split so the next prompt carries the task.

Fixed in 0.6.4 (tests: scripts/test_ralph_py.py). A fix cycle gets the whole
phase prompt under a header with the failure, not the failure alone. A phase ends
at the next non-phase `## ` heading. .progress belongs to one plan
(.progress-plan), with other plans' progress stashed as .progress@<key>. Gate 0
reads the session's `result` event instead of trusting the exit code.

Fixed in 0.6.5. --test-cmd is parsed with quotes and resolved through PATHEXT; a
detected pytest missing from its interpreter stops the run before phase 1. A
session past --engine-timeout (default 120 min) is killed with its process tree;
Ctrl+C kills it too and exits 130. A mid-run re-split keeps logs and prompts.
Files the test run writes don't count as the agent's work. No empty commits.

Fixed in 0.7.1. With git, /.phases/ is registered in .git/info/exclude (never the
project's .gitignore), so the per-phase `git add -A` no longer commits ralph's own
working files; a .phases/ that an earlier run already committed is reported.

Fixed in 0.7.2. Gate 3 remembers failures: a phase that failed in an earlier run
(.phases/.failed) is verified on its next run even when --verify auto would skip a
clean first attempt; the record is cleared once it passes. Discovered work records its
plan (`· plan <path>` in discovered.md): only that plan's no-gos are copied into it, and
only its open items (plus ones from before 0.7.2) are asked about.

Fixed in 0.7.3. A test run's progress line (and the gate 2 result the verifier is told)
shows the runner's real summary — the line with a duration, `1247 passed, 3 skipped in
186.6s` — instead of the last count mentioned anywhere in the output; "0 failed" is green.

New in 0.11.0. Gate 2 baseline: before the first phase of a run, ralph runs the suite once and
records which tests already fail (pytest's FAILED / ERROR lines; kept in .phases/baseline.json and
reused while git HEAD and status are unchanged). It warns about them up front, and gate 2 then fails
a phase only on new failures, telling the fix cycle which ones are new and to leave the old ones
alone. Tests a phase fixes drop out of the baseline; the final report lists those still failing.
When ralph cannot name the failing tests, any red suite fails a phase, as before. --baseline off
(RALPH_BASELINE=off) turns it off.

Fixed in 0.11.1. The final report's next command (and the --summary hint) runs this very ralph.py,
in the portable form /plan prints, instead of `python ralph.py`, which no project has. The baseline
fingerprint is the tracked contents plus git status, leaving out .spec/ and .phases/: saving or
committing a log or a plan no longer re-runs the suite. A phase commit holds only the files the
phase changed; files already changed or untracked before it (a saved log, your own edits) are left
out and listed.

Fixed in 0.11.2. A session the agent left waiting on a background task (a test suite, say) resumes
when it ends and reports a second `result`: its cost is the session's running total, but its tokens
cover only the resumed part. ralph now adds the tokens (and, in --summary, the time and turns) and
keeps the larger cost, so a resumed session no longer shows a fraction of its tokens. The second
`init` prints "session resumed", not a second "session started".

New in 0.9.0. Gate 2b, named tests: after the suite passes, ralph checks that every test
the phase names for a pending task exists — each `test_x` on a Feature tests / Tests /
Testes line or under it (`def test_x` in Python, the name as a word in other languages),
and each named test file. --test-names fix (default; RALPH_TEST_NAMES) turns a missing
test into a fix cycle that lists it; warn reports it and goes on; off skips the check.
The prompt now asks the agent to name every test exactly as the phase lists it.

New in 0.8.0. Session summary: `python ralph.py --summary [N]` reads the event streams of the
latest run (.phases/logs/*.jsonl) and prints, per phase and session, the outcome, time, turns,
cost and tokens, tools, files edited, test runs, failed shell commands, RALPH-TASK / FIX /
DISCOVERED lines, the verifier's verdicts and the start of the final reply; it also writes
.phases/summary.md. Each session now appends to the phase's .jsonl after a `ralph_session`
marker, so fix cycles no longer overwrite the attempt before them.

New in 0.7.8. --model (RALPH_MODEL) picks the model of the implementation sessions, their
fix cycles and the [c]hoose sessions; without it they use Claude Code's default, as before.
The verifier keeps --verify-model. The run's first lines name both models.

New in 0.7.7. --strict-mcp (off by default; RALPH_STRICT_MCP=1): implementation and
[c]hoose sessions run with --strict-mcp-config, so they load no MCP server, or only those of
each --mcp-config FILE (repeatable; implies --strict-mcp). Without it they load every server
you configured, as before. The verifier always ran strict. The run's first lines say which.

New in 0.7.6. Scope check, a warning gate after each phase: changed files that are
protected (.env, .env.*, .claude/, .spec/ except the plan, CLAUDE.md, AGENTS.md, plus the
plan's `<!-- protected: ... -->` lines) or outside the areas the phase names (the backticked
paths on its Files / Arquivos / Tests / Testes / Areas lines) are listed in yellow, appended
to the phase log and repeated in the final report. It never fails a phase. The prompt tells
the session the same areas and protected files. --scope-check off (RALPH_SCOPE_CHECK) turns it off.

New in 0.7.5. Cost and tokens: each session's `result` event reports total_cost_usd (at API
prices) and its token usage. The `engine finished` line shows the session's cost; the
COMPLETE / FAILED / STOPPED line the phase's (every attempt and the verifier); the final
report the run's cost and tokens plus the plan's total. The appetite ledger keeps cost_usd
and tokens per phase. [c]hoose sessions use --output-format json so their cost counts too.

Reads a phase plan (.spec/init/project-phases.md, or a feature's PHASES.md),
splits it into individual phases, and feeds each one to Claude Code for
implementation, retrying on failure and committing after each success (git is
optional: --no-git).

The Python counterpart of scripts/ralph.sh, the original bash runner, and the
runner /prepare and /plan point to. It began as a small, git-optional teaching
loop beside ralph.sh; since 0.7.0 it has the same four gates, the independent
verifier included, and it has added more since (gate 2b, the gate 2 baseline,
the scope check, the appetite, cost reports). It is Python rather than bash so
it runs natively on Windows without Git Bash, and so a Python project has one
less moving part. Both runners support Codex and Claude; ralph.sh keeps its live dashboard.

Usage limits are handled like ralph.sh does: when the account hits its limit, the
script waits for the reset and re-runs the same attempt without consuming a
retry (RALPH_MAX_LIMIT_WAITS, RALPH_LIMIT_WAIT_DEFAULT, RALPH_LIMIT_BUFFER).
Pass --no-limit-wait (or RALPH_NO_LIMIT_WAIT=1) to stop at once instead; the phase
stays pending and no retry is consumed.

Appetite (Shape Up's fixed time, variable scope). A plan may declare a budget on
a line of its own, anywhere outside the phases:
    <!-- appetite: phases=10 agent-minutes=120 -->
The budget is optional: with no line, or with `<!-- appetite: none -->` (a recorded
choice), ralph runs exactly as before, without any limit.
Before every phase the script checks three signals — the plan has more active
phases than the appetite, the projected agent time (spent + average per finished
phase x phases left) exceeds it, or a session reported work outside its phase
with a `RALPH-DISCOVERED: ...` line — and then asks you to decide: hammer the
scope (mark tasks `- [-]`, cut), record a no-go, re-bet (an
`<!-- appetite-override: ... reason="..." -->` line), or stop. Without a
terminal it stops with exit code 3 and leaves the phase pending; --yes never
answers this question. --on-budget ask|stop|ignore changes that, and
--appetite-phases / --appetite-minutes override the plan's values for one run.

New in 0.12.0. A cost cap: `cost-usd=15` or `tokens=20M` in the appetite line, or
--appetite-cost CAP for one run (15 or $15 = dollars at API prices; 20M or 800k =
tokens; --appetite-cost-unit usd|tokens says which). Tokens count everything: input,
cache writes, cache reads and output. The cap is the fourth appetite signal: spent,
or projected (spent + average per finished phase x phases left), above the cap.
At a terminal, [r]e-bet asks for the new cap (showing spent and projected), records it in the
plan and the run continues; a re-bet also replaces the --appetite-* option it changed for the
rest of the run. Without a cap nothing is capped. Either way, after every phase ralph prints what the
phase cost and what the plan has cost so far, always in dollars and tokens:
    cost: this phase $2.87 · tokens 4.7M in (4.6M from cache) · 36k out
    cost: plan so far $9.65 · tokens 15.2M in (14.9M from cache) · 120k out · cap $15.00, $5.35 left

New in 0.13.0. --scope-check deny (RALPH_SCOPE_CHECK=deny; off by default — warn, as before):
the implementation sessions, fix cycles included, get a PreToolUse hook (passed with
--settings .phases/protect-settings.json) that blocks Edit / Write / MultiEdit / NotebookEdit
of a protected file the phase does not name — the same rule the scope check warns about. The
agent gets the reason and goes on in the same session; after the phase ralph lists what was
blocked. The hook is this script (`ralph.py --protect-hook RULES`), started without a shell,
so Windows needs no Git Bash for it. Shell commands are not checked: the warning after the
phase still catches a protected file written through Bash. The verifier and the [c]hoose
sessions get no hook.

New in 0.14.0 (ideas from obra/superpowers, MIT). RALPH-RULING lines — where the agent
departed from the phase text or settled what it left open: decision — why — cost if wrong —
are shown live, kept in .phases/rulings.md and listed in the final report. Each fix cycle's
prompt lists every earlier attempt (the gate it failed at, its RALPH-FIX and RALPH-RULING
lines) and asks for the root cause first. --fix-model (RALPH_FIX_MODEL) runs a phase's last
attempt on another model. On main/master ralph stops before phase 1 unless --allow-main
(RALPH_ALLOW_MAIN=1). The phase prompt asks for each item's tests before its code.

New in 0.15.0 (ideas from obra/superpowers, MIT). Gate 4, a code review: after gates 2-3 pass,
a read-only reviewer session (the verifier's tools; --review-model, default sonnet) reads
.phases/review/<phase>.diff — the files the phase changed and, with git, their diff — and
reports `REVIEW: CRITICAL|IMPORTANT|MINOR <file:line> — <what> — <why>` lines and a
REVIEW-VERDICT. --review warn (default; RALPH_REVIEW) reports them and never fails a phase;
fix sends the critical and important ones to one fix cycle (verify each finding, fix it or
rebut it with a RALPH-RULING), which runs gates 2-3 again and gets one re-review; what is still
open is reported. off skips it. Findings are kept in .phases/reviews.md and listed in the final
report; the review's cost counts in the phase. --final-review (RALPH_FINAL_REVIEW=1): once the
plan's last phase is done, one review of the whole branch against main/master, with a
"declined to judge" list; its findings are only reported.

New in 0.16.0. A plan may carry `### Global Constraints` and `### Review Focus` (or `##`)
sections above its first phase, as /plan writes them into PHASES.md. ralph hands the
constraints to every implementation session and fix cycle, and the constraints, the review
focus and the plan's no-gos to the gate 4 reviewer. The phase prompt and the verifier point at
each task's `Interfaces:` line (Consumes / Produces, exact signatures) as binding.

New in 0.17.0. --engine codex (RALPH_ENGINE=codex) runs every session with the Codex CLI
(`codex exec --json`) instead of Claude Code, which stays the default. Codex reports tokens,
not dollars, so a cost cap must be in tokens. --strict-mcp, --mcp-config and --scope-check deny
work only with Claude and stop a Codex run. `.codex/` and `.agents/` are protected files too.

Gates implemented here:
    0. the engine actually finished
    1. did the session write code? — recorded as a signal, never a verdict,
       because a phase that was already correctly implemented writes nothing
    2. the project's test suite, run BY THIS SCRIPT rather than inside the
       agent's session — the gate that catches an agent reporting green after
       running a different command than the project actually uses
       (since 0.11.0 only new failures count: tests that already failed before the run are a baseline)
   2b. (since 0.9.0) every test the phase names exists, by name (--test-names)
    3. (since 0.7.0) an independent verifier session that reads the code and
       rules on every `- [ ]`/`- [x]` task: TASK <n>: DONE|INCOMPLETE. Any
       INCOMPLETE, or a task without a verdict, starts a fix cycle that carries
       the verifier's reasons. --verify auto (default) skips it only for a first
       attempt that wrote code and passed a real suite; always / off (also
       --no-verify, RALPH_VERIFY). Model: --verify-model (default sonnet).
       Access: --verify-access shell (default — Read, Glob, Grep plus a
       pre-approved shell for quick checks such as one test; told, not forced,
       to change nothing) or read-only (only Read, Glob, Grep exist in the
       session, so it cannot change anything). A verifier that
       crashes or gives no verdicts is retried once before the gate fails. Its
       time counts against the appetite. Logs: .phases/logs/<phase>.verify-<n>.log.
    4. (since 0.15.0) a code review of the phase's diff: findings by severity.
       --review warn (default) reports them; fix sends critical/important ones to
       one fix cycle and re-reviews once; off. Logs: .phases/logs/<phase>.review-<n>.log.

Usage:
    python ralph.py                                  # auto-resolves the phase plan
    python ralph.py --input .spec/features/x/PHASES.md
    python ralph.py --dry-run                        # split + build prompts, invoke nothing
    python ralph.py --summary                        # what each session of the last run did
    python ralph.py --summary 3                      # ... just phase 3
    python ralph.py --step                           # run the next pending phase, then stop
    python ralph.py --only 3                         # just phase 3
    python ralph.py --no-git                         # don't run any git command
    python ralph.py --test-cmd "pytest -q"           # override gate 2
    python ralph.py --yes                            # no confirmation prompt
    python ralph.py --progress tools                 # also show every edit and command
    python ralph.py --engine-timeout 60              # kill a session after 60 minutes
    python ralph.py --verify always                  # gate 3 on every attempt
    python ralph.py --verify-access read-only        # verifier can only read files
    python ralph.py --scope-check off                # no scope warnings
    python ralph.py --model opus                     # implementation sessions on Opus
    python ralph.py --fix-model opus                 # ... only the last fix attempt on Opus
    python ralph.py --allow-main                     # commit phases on main/master
    python ralph.py --review fix                     # gate 4 findings go to a fix cycle
    python ralph.py --final-review                   # review the whole branch at the end
    python ralph.py --strict-mcp                     # sessions load no MCP servers
    python ralph.py --mcp-config .mcp.json           # ... only the project's

After every phase it prints the files that were added, modified and removed, so
you can see what the phase produced without needing git.

Prerequisites:
    - npm install -g @anthropic-ai/claude-code   (and an authenticated `claude`)
    - git is optional: used for a commit per phase when available, skipped with
      --no-git or when the folder isn't a repository
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath

PHASES_DIR = Path(".phases")
LOG_DIR = PHASES_DIR / "logs"
PROMPT_DIR = PHASES_DIR / "prompts"
MANIFEST = PHASES_DIR / "manifest.txt"
PROGRESS_FILE = PHASES_DIR / ".progress"
PROGRESS_PLAN = PHASES_DIR / ".progress-plan"   # which plan .progress belongs to
APPETITE_LEDGER = PHASES_DIR / "appetite.json"   # agent time spent, per plan and phase
DISCOVERED_FILE = PHASES_DIR / "discovered.md"   # work reported outside its phase
# Files that carry state across runs and must survive the re-split of .phases/.
# Phases that failed in an earlier run, as `<plan>|<phase file>` lines: gate 3 in auto mode
# verifies them on their next run even when the first attempt looks clean (0.7.2).
FAILED_FILE = PHASES_DIR / ".failed"
BASELINE_FILE = PHASES_DIR / "baseline.json"   # tests that already failed before a phase (0.11.0)
RULINGS_FILE = PHASES_DIR / "rulings.md"      # the agent's departures from the plan (0.14.0)
REVIEWS_FILE = PHASES_DIR / "reviews.md"      # gate 4 and final review findings (0.15.0)
PRESERVED_STATE = (PROGRESS_FILE, APPETITE_LEDGER, DISCOVERED_FILE, FAILED_FILE, BASELINE_FILE, RULINGS_FILE,
                   REVIEWS_FILE)
BUDGET_STOP_EXIT = 3
MAX_RETRIES = 2
ENGINE = "claude"  # selected in main; also used by discovered-work sessions
ENGINE_SECONDS = 0.0   # engine wall time of the current process, read by run_phase
ENGINE_ERROR = ""      # why the last engine run failed gate 0 ("" = it did not)
# A session that runs longer than this is killed and fails gate 0. Seconds;
# --engine-timeout sets it in minutes.
ENGINE_TIMEOUT = float(os.environ.get("RALPH_ENGINE_TIMEOUT", str(2 * 3600)))
# Gate 3 — the independent verifier (see gate3()). Each can be set on the command
# line too: --verify / --no-verify, --verify-model, --verify-access.
VERIFY_MODE = os.environ.get("RALPH_VERIFY", "auto")             # always | auto | off
VERIFY_MODEL = os.environ.get("RALPH_VERIFY_MODEL", "").strip() or "sonnet"   # empty = the default
# Model of the implementation sessions (fix cycles included) and the [c]hoose sessions
# (0.7.8). Empty = no --model flag: Claude Code's own default, as before.
MODEL = os.environ.get("RALPH_MODEL", "").strip()
# Model of the LAST attempt of a phase (0.14.0): a fix cycle that two attempts could not
# close usually needs fresh eyes and more capability. Empty = same as MODEL.
FIX_MODEL = os.environ.get("RALPH_FIX_MODEL", "").strip()
# Phases are committed on the checked-out branch; on main/master ralph stops unless allowed (0.14.0).
ALLOW_MAIN = os.environ.get("RALPH_ALLOW_MAIN", "") not in ("", "0")
GUARDED_BRANCHES = ("main", "master")
# RALPH-FIX / RALPH-RULING lines of the latest implementation session (set by run_engine).
LAST_FIXES: list[str] = []
LAST_RULINGS: list[str] = []
RUN_RULINGS: list[tuple[str, str]] = []   # (phase title, ruling) recorded during this run
# Gate 4, the code review (0.15.0): warn | fix | off (--review), and the reviewer's model.
REVIEW_MODE = os.environ.get("RALPH_REVIEW", "").strip() or "warn"
REVIEW_MODEL = os.environ.get("RALPH_REVIEW_MODEL", "").strip() or "sonnet"
FINAL_REVIEW = os.environ.get("RALPH_FINAL_REVIEW", "") not in ("", "0")
RUN_REVIEW: list[tuple[str, str, str]] = []   # (phase title, severity, finding) still open after gate 4
FINAL_REVIEW_RESULT: list[tuple[str, str, str]] = []   # ("finding", severity, text) | ("declined", "", text)
VERIFY_ACCESS = os.environ.get("RALPH_VERIFY_ACCESS", "shell")  # shell | read-only
PROGRESS = "tasks"     # live progress while the engine runs: tasks | tools | off
SCOPE_CHECK = os.environ.get("RALPH_SCOPE_CHECK", "warn")        # warn | deny | off (--scope-check)
BASELINE_MODE = os.environ.get("RALPH_BASELINE", "auto").strip() or "auto"   # auto | off (--baseline)
# The tests that failed before this run, or None when unknown (no baseline): then any red suite
# fails a phase, as before 0.11.0. An empty set means the suite was green.
BASELINE: set[str] | None = None
LAST_TEST_OUTPUT = ""   # the full output of the latest suite run (run_tests keeps only a tail)
# MCP surface of the implementation and [c]hoose sessions (0.7.7). Off by default: they load
# every MCP server you have configured, as before. --strict-mcp (RALPH_STRICT_MCP=1) passes
# --strict-mcp-config, so they load none, or only those of each --mcp-config file. The
# verifier always runs with --strict-mcp-config.
STRICT_MCP = os.environ.get("RALPH_STRICT_MCP", "") not in ("", "0")
MCP_CONFIGS: list[str] = []

# bc-harness's contract is `## Phase N: Title`. Earlier Beer-and-Code repos used
# an em-dash, so both are accepted — but a heading that deviates further (wrong
# level, missing number, "Phase" translated) silently vanishes from the run,
# which is why split_phases() fails loudly when it finds nothing.
PHASE_HEADING = re.compile(r"^##\s+(Phase\s+\d+[^#]*?)\s*$")
# Any other level-2 heading ends the current phase. Headings inside a fenced code
# block (an example in the phase text) are content, not structure.
OTHER_H2 = re.compile(r"^##(?!#)\s")
FENCE = re.compile(r"^\s{0,3}(```+|~~~+)")

# Where a phase plan lives, in the order bc-harness resolves them.
DEFAULT_INPUTS = (
    Path(".spec/init/project-phases.md"),   # the init chain
    Path(".spec/project-phases.md"),        # pre-init repos
    Path("docs/project-phases.md"),         # first-generation layout
)


# Phase titles routinely contain em-dashes, and the report uses box-drawing
# characters. A Windows console defaults to cp1252 and raises UnicodeEncodeError
# on both, so force UTF-8 on the streams we write to before printing anything.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):  # already wrapped, or not a real stream
        pass

# Colors only when writing to a terminal — piping to a file or a CI log should
# not get raw escape sequences.
_TTY = sys.stdout.isatty()


class C:
    RED = "\033[0;31m" if _TTY else ""
    GREEN = "\033[0;32m" if _TTY else ""
    YELLOW = "\033[1;33m" if _TTY else ""
    BLUE = "\033[0;34m" if _TTY else ""
    OFF = "\033[0m" if _TTY else ""


def _stamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


def log(msg: str) -> None:
    print(f"{C.BLUE}[{_stamp()}]{C.OFF} {msg}")


def success(msg: str) -> None:
    print(f"{C.GREEN}[{_stamp()}] {msg}{C.OFF}")


def warn(msg: str) -> None:
    print(f"{C.YELLOW}[{_stamp()}] {msg}{C.OFF}")


def fail(msg: str) -> None:
    print(f"{C.RED}[{_stamp()}] {msg}{C.OFF}")


def format_duration(seconds: int) -> str:
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m {s}s"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"


# ---------------------------------------------------------------------------
# Cost and tokens (0.7.5). Every Claude Code session ends with a `result` event
# that reports what it cost (`total_cost_usd`, at API prices — on a subscription
# it is what the same work would cost through the API) and its token `usage`.
# ralph sums them per session, per phase (in the appetite ledger) and per run.
# ---------------------------------------------------------------------------


@dataclass
class Usage:
    cost_usd: float = 0.0
    input: int = 0         # fresh input tokens
    cache_write: int = 0   # input tokens written to the prompt cache
    cache_read: int = 0    # input tokens read from the prompt cache
    output: int = 0
    reported: bool = False  # at least one session reported its usage
    cost_known: bool = True  # Codex reports tokens, not dollar cost

    @classmethod
    def from_event(cls, event: dict) -> Usage | None:
        """The usage a `result` event reports, or None when it reports none."""
        tokens = event.get("usage")
        cost = event.get("total_cost_usd")
        if not isinstance(tokens, dict) and not isinstance(cost, (int, float)):
            return None
        tokens = tokens if isinstance(tokens, dict) else {}

        def count(key: str) -> int:
            value = tokens.get(key)
            return int(value) if isinstance(value, (int, float)) else 0

        return cls(float(cost) if isinstance(cost, (int, float)) else 0.0, count("input_tokens"),
                   count("cache_creation_input_tokens"), count("cache_read_input_tokens"),
                   count("output_tokens"), True, isinstance(cost, (int, float)))

    @staticmethod
    def combine(earlier: Usage | None, later: Usage | None) -> Usage | None:
        """One session's usage across its `result` events.

        A session resumed after a background task (a test suite the agent left
        running, say) ends with a second `result`. Its total_cost_usd is the
        session's running total, but its token counts cover only the resumed
        part: keep the larger cost, add the tokens.
        """
        if earlier is None or not earlier.reported:
            return later
        if later is None or not later.reported:
            return earlier
        return Usage(max(earlier.cost_usd, later.cost_usd), earlier.input + later.input,
                     earlier.cache_write + later.cache_write, earlier.cache_read + later.cache_read,
                     earlier.output + later.output, True, earlier.cost_known and later.cost_known)

    def add(self, other: Usage | None) -> None:
        if other is None or not other.reported:
            return
        self.cost_usd += other.cost_usd
        self.input += other.input
        self.cache_write += other.cache_write
        self.cache_read += other.cache_read
        self.output += other.output
        self.reported = True
        self.cost_known = self.cost_known and other.cost_known

    def copy(self) -> Usage:
        return Usage(self.cost_usd, self.input, self.cache_write, self.cache_read, self.output, self.reported, self.cost_known)

    def since(self, earlier: Usage) -> Usage:
        """What was spent after the `earlier` snapshot of the same running total."""
        return Usage(self.cost_usd - earlier.cost_usd, self.input - earlier.input,
                     self.cache_write - earlier.cache_write, self.cache_read - earlier.cache_read,
                     self.output - earlier.output, self.reported and self != earlier, self.cost_known)

    @property
    def total_input(self) -> int:
        return self.input + self.cache_write + self.cache_read

    def short(self) -> str:
        return f"${self.cost_usd:.2f}" if self.cost_known else "USD unavailable"

    def tokens_text(self) -> str:
        return (f"tokens {format_tokens(self.total_input)} in ({format_tokens(self.cache_read)} from cache)"
                f" · {format_tokens(self.output)} out")

    def ledger(self) -> dict:
        return {"input": self.input, "cache_write": self.cache_write, "cache_read": self.cache_read,
                "output": self.output}


ENGINE_USAGE = Usage()   # cost and tokens of every session of the current process


def format_tokens(n: int) -> str:
    if n < 1000:
        return str(n)
    if n < 1_000_000:
        return f"{n / 1000:.0f}k"
    return f"{n / 1_000_000:.1f}M"


def parse_json_reply(stdout: str) -> tuple[str, Usage | None]:
    """The reply text and usage of `claude -p --output-format json`; plain text passes through."""
    try:
        data = json.loads(stdout)
    except ValueError:
        return stdout, None
    if isinstance(data, list):   # some versions print every event as one array
        data = next((e for e in reversed(data) if isinstance(e, dict) and e.get("type") == "result"), None)
    if not isinstance(data, dict) or not isinstance(data.get("result"), str):
        return stdout, None
    return data["result"], Usage.from_event(data)


@dataclass
class Phase:
    filename: str      # e.g. "phase-01-foundation-database.md"
    title: str         # e.g. "Phase 1 — Foundation & Database"

    @property
    def path(self) -> Path:
        return PHASES_DIR / self.filename


# Directories whose churn says nothing about what a phase built.
SNAPSHOT_SKIP = {
    ".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", "node_modules", ".phases", "htmlcov", ".idea", ".vscode",
}


def snapshot(root: Path = Path(".")) -> dict[str, tuple[int, int]]:
    """Map every project file to (size, mtime_ns).

    This is how a phase's output is reported without depending on git: take one
    before the phase runs, one after, and diff them.
    """
    seen: dict[str, tuple[int, int]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SNAPSHOT_SKIP]
        for name in filenames:
            full = Path(dirpath) / name
            try:
                st = full.stat()
            except OSError:      # vanished mid-walk, or unreadable
                continue
            seen[full.relative_to(root).as_posix()] = (st.st_size, st.st_mtime_ns)
    return seen


def venv_python() -> str:
    """The project's interpreter — never the global one."""
    for candidate in (Path(".venv/Scripts/python.exe"), Path(".venv/bin/python")):
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def detect_test_cmd() -> list[str] | None:
    """Resolve the project's test command from its manifests.

    Mirrors bc-harness's gate-2 detection. Returning None is not fatal — it
    means gate 2 is skipped and the only thing standing between a bad phase and
    a commit is your own review.

    JavaScript is checked before Python so that a JS project which happens to
    carry a tests/ directory (a common name there too) doesn't get handed a
    pytest command it cannot run.
    """
    if Path("package.json").is_file():
        try:
            import json
            pkg = json.loads(Path("package.json").read_text(encoding="utf-8", errors="replace"))
            if isinstance(pkg.get("scripts"), dict) and "test" in pkg["scripts"]:
                npm = "npm.cmd" if os.name == "nt" else "npm"
                # Run the project's own script untouched. Appending flags here
                # (`-- --run` for vitest, say) corrupts any script that doesn't
                # expect them — it turns a green suite red, which is the worst
                # possible failure for a gate. Watch mode is handled by CI=true
                # in run_tests(), which every JS runner honours.
                return [npm, "test"]
        except (OSError, ValueError):
            pass

    py = venv_python()
    if Path("pytest.ini").is_file() or Path("tests").is_dir():
        return [py, "-m", "pytest", "-q"]
    if Path("pyproject.toml").is_file():
        text = Path("pyproject.toml").read_text(encoding="utf-8", errors="replace")
        if "[tool.pytest" in text:
            return [py, "-m", "pytest", "-q"]
    return None


def parse_cmd(text: str) -> list[str]:
    """Split --test-cmd like a shell: quotes group words, `"C:\\My Py\\python.exe" -m pytest`.

    str.split() broke any quoted argument. POSIX shlex would eat the backslashes of
    a Windows path, so on Windows backslash is not an escape character.
    """
    import shlex

    lexer = shlex.shlex(text, posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    if os.name == "nt":
        lexer.escape = ""
    return list(lexer)


def resolve_cmd(cmd: list[str]) -> list[str]:
    """Resolve the program the way a shell would, PATHEXT included.

    `npm test` on Windows is npm.cmd: without resolution the bare name raises
    OSError, and gate 2 fails every attempt for a reason that has nothing to do
    with the code. A resolved .cmd runs fine without a shell.
    """
    exe = shutil.which(cmd[0]) if cmd else None
    return [exe, *cmd[1:]] if exe else cmd


def runner_problem(test_cmd: list[str]) -> str:
    """Why `<python> -m pytest` cannot run, or "" when it can (or is not that shape)."""
    if len(test_cmd) < 3 or test_cmd[1:3] != ["-m", "pytest"]:
        return ""
    try:
        probe = subprocess.run(
            [test_cmd[0], "-c", "import pytest"], capture_output=True, text=True, timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"{test_cmd[0]} could not be started: {exc}"
    if probe.returncode != 0:
        where = "the project's .venv" if ".venv" in test_cmd[0] else f"{test_cmd[0]} (there is no .venv)"
        return f"pytest is not installed in {where}"
    return ""


def run_tests(test_cmd: list[str]) -> tuple[bool, str]:
    """Gate 2: run the suite from here, NOT inside the agent's session.

    This is the gate that catches the most common lie. An agent that ran its
    own command — a different path, a different interpreter, a subset of the
    suite — reports green in good faith while the project is red. Running the
    suite ourselves is the only way to know.
    """
    # CI=true is the convention every JS test runner honours to disable watch
    # mode. Without it a `vitest`/`jest` default script waits for input forever
    # and the whole loop hangs on the first phase that adds tests.
    env = os.environ.copy()
    env["CI"] = "true"

    try:
        proc = subprocess.run(
            resolve_cmd(test_cmd), capture_output=True, text=True, env=env,
            encoding="utf-8", errors="replace", timeout=1800,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"could not run {' '.join(test_cmd)}: {exc}"

    output = (proc.stdout or "") + (proc.stderr or "")
    global LAST_TEST_OUTPUT
    LAST_TEST_OUTPUT = output
    tail = "\n".join(output.splitlines()[-40:])
    return proc.returncode == 0, tail


# ---------------------------------------------------------------------------
# Gate 2 baseline (0.11.0). A test that already failed before a phase is not the
# phase's fault, yet a red suite used to fail it and start fix cycles that rewrote
# unrelated tests inside the feature's commit. Before the first phase ralph runs
# the suite once and records which tests fail (pytest's FAILED / ERROR summary
# lines); gate 2 then fails a phase only on failures that are new, and says which
# ones. The baseline is kept in .phases/baseline.json with a fingerprint of the
# git tree (HEAD + `git status`), so a later --step run reuses it while nothing
# changed outside ralph; it is refreshed after every accepted phase. When ralph
# cannot tell which tests fail (another runner, a crash, counts that do not add
# up), there is no baseline and any red suite fails the phase, as before.
# --baseline off (RALPH_BASELINE=off) turns it off.
# ---------------------------------------------------------------------------

_FAIL_LINE = re.compile(r"^(?:FAILED|ERROR) (\S.*?)(?: - .*)?\s*$", re.MULTILINE)
_FAIL_COUNT = re.compile(r"\b(\d+) (failed|errors?)\b", re.IGNORECASE)


def failing_tests(output: str) -> set[str] | None:
    """The ids of the failing tests in a pytest run, or None when they cannot all be named."""
    ids = {m.group(1).strip() for m in _FAIL_LINE.finditer(output)}
    summary, _ = summarize_tests(output)
    expected = sum(int(n) for n, _kind in _FAIL_COUNT.findall(summary))
    if not ids or expected != len(ids):
        return None
    return ids


def tree_fingerprint(use_git: bool) -> str | None:
    """The tracked contents plus the working-tree status: equal fingerprints mean the code is the same.

    .spec/ and .phases/ are left out: plans, notes and saved logs cannot change
    what the tests do, so saving or committing one keeps the baseline valid.
    Committing code does not change it either — the index holds the same blobs.
    """
    if not use_git:
        return None
    spec = ["--", ".", ":(exclude).spec", ":(exclude).phases"]
    index = subprocess.run(["git", "ls-files", "-s", *spec], capture_output=True, text=True,
                           check=False, encoding="utf-8", errors="replace")
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", *spec],
                            capture_output=True, text=True, check=False, encoding="utf-8", errors="replace")
    if index.returncode or status.returncode:
        return None
    return hashlib.sha1((index.stdout + status.stdout).encode("utf-8")).hexdigest()


def _show_tests(ids, limit: int = 10) -> None:
    for t in sorted(ids)[:limit]:
        print(f"    {C.YELLOW}- {t}{C.OFF}")
    if len(ids) > limit:
        print(f"    {C.YELLOW}... and {len(ids) - limit} more{C.OFF}")


def save_baseline(test_cmd: list[str] | None, use_git: bool) -> None:
    if BASELINE_MODE == "off" or test_cmd is None:
        return
    data = {"cmd": " ".join(test_cmd), "fingerprint": tree_fingerprint(use_git),
            "failures": sorted(BASELINE) if BASELINE is not None else None,
            "taken": datetime.now().isoformat(timespec="seconds")}
    BASELINE_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def take_baseline(test_cmd: list[str] | None, use_git: bool) -> None:
    """Record the tests that fail before the first phase of this run (reusing a saved baseline when valid)."""
    global BASELINE
    if BASELINE_MODE == "off":
        BASELINE = None
        return
    if test_cmd is None:
        BASELINE = set()   # no tests yet: nothing can already fail
        return
    fingerprint = tree_fingerprint(use_git)
    try:
        saved = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = None
    if (saved and fingerprint and saved.get("fingerprint") == fingerprint
            and saved.get("cmd") == " ".join(test_cmd)):
        BASELINE = set(saved["failures"]) if saved.get("failures") is not None else None
        log(f"Gate 2 baseline: reused from {saved.get('taken', 'an earlier run')} (nothing changed since)")
    else:
        log(f"Gate 2 baseline: running {' '.join(test_cmd)} once, to record the tests that already fail")
        passed, _ = run_tests(test_cmd)
        BASELINE = set() if passed else failing_tests(LAST_TEST_OUTPUT)
        save_baseline(test_cmd, use_git)
    if BASELINE is None:
        warn("Gate 2 baseline: the suite is red and ralph cannot tell which tests fail — any red suite")
        warn("fails a phase, as before. Fix the suite first, or run with --baseline off to silence this.")
    elif BASELINE:
        warn(f"Gate 2 baseline: {len(BASELINE)} test(s) already fail before phase 1. A phase fails only")
        warn("on new failures; these are reported, not fixed (fix them in a change of their own):")
        _show_tests(BASELINE)
    else:
        success("Gate 2 baseline: the suite is green")


def changed_paths(before: dict[str, tuple[int, int]], after: dict[str, tuple[int, int]]) -> set[str]:
    """Paths added, removed or modified between two snapshots."""
    return {p for p in set(before) | set(after) if before.get(p) != after.get(p)}


def report_changes(before: dict[str, tuple[int, int]], after: dict[str, tuple[int, int]]) -> None:
    """Print what a phase added, changed and removed."""
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    modified = sorted(p for p in set(before) & set(after) if before[p] != after[p])

    if not (added or removed or modified):
        warn("  NO FILE CHANGES — this phase almost certainly did nothing.")
        warn("  Check .phases/logs/ for what the agent actually replied. If it asked a")
        warn("  question instead of working, the phase is a no-op: remove its line from")
        warn("  .phases/.progress and re-run it.")
        return

    def line(mark: str, color: str, path: str, note: str = "") -> None:
        print(f"    {color}{mark} {path}{C.OFF}{note}")

    print()
    log("  Files changed by this phase:")
    for p in added:
        line("+", C.GREEN, p, f"  ({after[p][0]:,} bytes)")
    for p in modified:
        delta = after[p][0] - before[p][0]
        sign = "+" if delta >= 0 else ""
        line("~", C.YELLOW, p, f"  ({sign}{delta:,} bytes)")
    for p in removed:
        line("-", C.RED, p)
    print(
        f"    {len(added)} added, {len(modified)} modified, {len(removed)} removed"
    )


# ---------------------------------------------------------------------------
# Scope check (since 0.7.6) — a warning gate, never a verdict. After a phase, the
# files its sessions changed are compared with two lists:
#   - protected files, which no phase should touch: DEFAULT_PROTECTED, plus each
#     `<!-- protected: path ... -->` line of the plan (`<!-- protected: none -->`
#     drops the defaults); a phase that names a protected path itself may touch it;
#   - the areas the phase names: the backticked paths on its Files / Arquivos /
#     Tests / Testes / Areas / Áreas lines. A named file opens its folder (new
#     siblings and tests next to it are in scope); a path ending in / is a folder.
# A phase that names no areas is checked for protected files only. The warning
# is printed after the file list, appended to the phase log and repeated in the
# final report; the phase still completes or fails on gates 0-3 alone.
# ---------------------------------------------------------------------------

DEFAULT_PROTECTED = (".env", ".env.*", ".claude/", ".codex/", ".agents/", ".spec/", "CLAUDE.md", "AGENTS.md")
# `.env.example` and friends are templates, meant to be edited — not secrets.
_TEMPLATE_SUFFIXES = (".example", ".sample", ".template", ".dist")
_AREA_LABEL = re.compile(
    r"(?:^|[\s*·(-])(?:files|arquivos|tests|testes|areas|áreas)\s*\**\s*:\s*\**(.*)$",
    re.IGNORECASE,
)
_BACKTICK = re.compile(r"`([^`\s]+)`")
SCOPE_WARNINGS: list[tuple[str, int]] = []   # (phase title, files flagged), for the final report
_SCOPE_NOTED_NO_AREAS = False


def _clean_area(token: str) -> str | None:
    """A backticked token as a project-relative path, or None when it is not a path."""
    token = token.split("::", 1)[0].strip().strip("\"'")
    while token.startswith("./"):
        token = token[2:]
    if not token or token.startswith(("/", "-", "$")) or "://" in token:
        return None
    if any(c in token for c in "{}<>|=,;()"):
        return None
    if "/" not in token and not PurePosixPath(token).suffix[1:].isalnum():
        return None   # a name (`log_dir`, `test_x`), not a path
    return token


def phase_areas(phase_text: str) -> list[str]:
    """The paths a phase names on its Files / Tests / Areas lines, in order, deduplicated."""
    found: list[str] = []
    in_fence = False
    for line in phase_text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        label = None if in_fence else _AREA_LABEL.search(line)
        if not label:
            continue
        # The rest of the line, up to the next `·` field of a one-line header.
        for token in _BACKTICK.findall(label.group(1).split("·", 1)[0]):
            area = _clean_area(token)
            if area and area not in found:
                found.append(area)
    return found


def read_protected(input_file: Path) -> list[str]:
    """DEFAULT_PROTECTED plus the plan's `<!-- protected: ... -->` lines."""
    patterns = list(DEFAULT_PROTECTED)
    if input_file.is_file():
        for line in _read_lines(input_file)[0]:
            meta = _META.match(line)
            if not meta or meta.group(1).lower() != "protected":
                continue
            value = meta.group(2).strip()
            if value.lower() == "none":
                patterns = []
                continue
            patterns += [_clean_area(t) or t for t in value.replace(",", " ").split()]
    return patterns


def in_area(path: str, area: str) -> bool:
    if any(c in area for c in "*?["):
        return fnmatch.fnmatchcase(path, area)
    if area.endswith("/"):
        return path.startswith(area)
    if path == area or path.startswith(area + "/"):
        return True
    parent = PurePosixPath(area).parent.as_posix()
    # A named file opens its folder; a file at the root opens only itself.
    return bool(PurePosixPath(area).suffix) and parent != "." and path.startswith(parent + "/")


def is_protected(path: str, patterns: list[str]) -> bool:
    name = PurePosixPath(path).name
    for pattern in patterns:
        if pattern.endswith("/"):
            if path.startswith(pattern):
                return True
        elif "/" in pattern:
            if fnmatch.fnmatchcase(path, pattern):
                return True
        elif fnmatch.fnmatchcase(name, pattern) and not name.endswith(_TEMPLATE_SUFFIXES):
            return True
    return False


def _project_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except (OSError, ValueError):
        return path.as_posix()


def names_path(path: str, areas: list[str]) -> bool:
    """A protected path is allowed only when the phase names it: the file, or a folder holding it."""
    return any(path == a or (a.endswith("/") and in_area(path, a)) for a in areas)


def scope_findings(changed: set[str], areas: list[str], protected: list[str], plan: str) -> list[tuple[str, str]]:
    """(path, reason) for every changed file that is protected or outside the named areas."""
    findings = []
    for path in sorted(changed):
        if path == plan:
            continue   # the plan itself: ticking its boxes is part of the work
        if is_protected(path, protected) and not names_path(path, areas):
            findings.append((path, "protected"))
        elif areas and not any(in_area(path, a) for a in areas):
            findings.append((path, "outside the areas the phase names"))
    return findings


def scope_check(phase: Phase, input_file: Path, changed: set[str], log_path: Path) -> None:
    """Warn about protected or out-of-area changes. Never fails the phase."""
    global _SCOPE_NOTED_NO_AREAS
    if SCOPE_CHECK == "off" or not changed:
        return
    areas = phase_areas(phase.path.read_text(encoding="utf-8", errors="replace"))
    findings = scope_findings(changed, areas, read_protected(input_file), _project_path(input_file))
    if not areas and not _SCOPE_NOTED_NO_AREAS:
        _SCOPE_NOTED_NO_AREAS = True
        log("  scope check: this phase names no file areas (Files: / Areas: lines) — only")
        log("  protected files are checked")
    if not findings:
        if areas:
            success("  scope check: every change is inside the phase's areas")
        return
    print()
    warn(f"  scope check: WARNING — {len(findings)} file(s) this phase was not expected to change:")
    for path, reason in findings:
        print(f"    {C.YELLOW}! {path}{C.OFF}  ({reason})")
    if areas:
        log(f"  areas the phase names: {', '.join(areas)}")
    warn("  a warning, not a failure: review these changes before the next phase")
    SCOPE_WARNINGS.append((phase.title, len(findings)))
    try:
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(f"\n[scope check] {len(findings)} file(s) outside the phase's scope:\n")
            fh.writelines(f"  {path} ({reason})\n" for path, reason in findings)
    except OSError:
        pass


def scope_prompt(phase: Phase, input_file: Path) -> str:
    """The prompt's Scope section: what the check will compare the session's changes with."""
    if SCOPE_CHECK == "off":
        return ""
    areas = phase_areas(phase.path.read_text(encoding="utf-8", errors="replace"))
    protected = read_protected(input_file)
    if not areas and not protected:
        return ""
    text = "\n## Scope\n"
    if areas:
        text += (
            "This phase works in: " + ", ".join(f"`{a}`" for a in areas) + " (a named file\n"
            "includes its folder). Change files elsewhere only when the work really needs it,\n"
            "and say which and why in your final reply: the orchestrator reports every change\n"
            "outside these areas to the developer.\n"
        )
    if protected:
        text += (
            "Do not change these unless this phase names them: "
            + ", ".join(f"`{p}`" for p in protected) + ".\n"
        )
        if SCOPE_CHECK == "deny":
            text += (
                "Edits of them through Edit / Write are blocked in this session; if the work\n"
                "really needs one, leave it as it is and say which change and why in your final reply.\n"
            )
    return text


# ---------------------------------------------------------------------------
# Protected-path deny hook (0.13.0) — --scope-check deny. The scope check above
# warns after a phase; with deny, edits of protected files are also blocked while
# the implementation sessions run (fix cycles included). Each session gets
# `--settings .phases/protect-settings.json`, which adds a PreToolUse hook on
# Edit / Write / MultiEdit / NotebookEdit; the hook is this script, run as
# `ralph.py --protect-hook .phases/protect-rules.json`, and it applies the same
# rules as the warning: DEFAULT_PROTECTED plus the plan's `<!-- protected: -->`
# lines, minus what the phase names, never the plan itself. Exit code 2 blocks
# the call and hands the reason to the agent, which goes on in the same session.
# Hooks run under --dangerously-skip-permissions too (checked with Claude Code
# 2.1.337). A hook that fails to start or crashes lets the call through (Claude
# Code's default onFailure): a broken hook must not block every edit of a phase. Limits: Bash / PowerShell commands are not checked (a shell redirect
# can still write a protected file; the warning after the phase still lists it),
# nor are the verifier (it cannot edit) and the [c]hoose sessions (they edit the
# plan and the spec next to it, by design). Off by default: warn, as before.
# ---------------------------------------------------------------------------

PROTECT_RULES = PHASES_DIR / "protect-rules.json"
PROTECT_SETTINGS = PHASES_DIR / "protect-settings.json"
PROTECT_BLOCKS = PHASES_DIR / "protect-blocks.log"   # one `tool<TAB>path` line per blocked call
PROTECT_TOOLS = "Edit|Write|MultiEdit|NotebookEdit"


def _slashed(path: object) -> str:
    return str(path).replace("\\", "/")


def write_protect_files(phase: Phase, input_file: Path) -> None:
    """The deny hook's rules for this phase, and the settings file that installs it."""
    if SCOPE_CHECK != "deny":
        return
    PHASES_DIR.mkdir(exist_ok=True)
    rules = {
        "root": str(Path.cwd().resolve()),
        "plan": _project_path(input_file),
        "protected": read_protected(input_file),
        "areas": phase_areas(phase.path.read_text(encoding="utf-8", errors="replace")),
    }
    PROTECT_RULES.write_text(json.dumps(rules, indent=1), encoding="utf-8")
    # Exec form (`args` present): Claude Code starts this Python directly, with no shell, so
    # the hook needs neither Git Bash on Windows nor any quoting. A shell-form hook fails to
    # start on a Windows machine where Claude Code cannot find Git Bash (seen with 2.1.337).
    settings = {"hooks": {"PreToolUse": [{"matcher": PROTECT_TOOLS, "hooks": [{
        "type": "command",
        "command": _slashed(sys.executable),
        "args": [_slashed(Path(__file__).resolve()), "--protect-hook", _slashed(PROTECT_RULES.resolve())],
        "timeout": 30,
    }]}]}}
    PROTECT_SETTINGS.write_text(json.dumps(settings, indent=1), encoding="utf-8")
    PROTECT_BLOCKS.unlink(missing_ok=True)


def protect_args() -> list[str]:
    """--settings for an implementation session when --scope-check deny is on."""
    if SCOPE_CHECK != "deny" or not PROTECT_SETTINGS.is_file():
        return []
    return ["--settings", str(PROTECT_SETTINGS.resolve())]


def protect_hook(rules_path: str) -> int:
    """The PreToolUse hook (`ralph.py --protect-hook RULES`): exit 2 blocks the call.

    Reads the hook's JSON on stdin. A hook that cannot read its input allows the call
    (exit 0, a note on stderr): the scope check after the phase still reports it.
    """
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
        rules = json.loads(Path(rules_path).read_text(encoding="utf-8"))
        root = Path(rules["root"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ralph protect hook: cannot read its input ({exc}); the call is allowed", file=sys.stderr)
        return 0
    tool_input = data.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if not target:
        return 0
    path = Path(target)
    if not path.is_absolute():
        path = Path(data.get("cwd") or root) / path
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
    except (OSError, ValueError):
        return 0   # outside the project: not the scope check's business
    if rel == rules.get("plan") or not is_protected(rel, rules.get("protected") or []):
        return 0
    if names_path(rel, rules.get("areas") or []):
        return 0
    try:
        with (root / PROTECT_BLOCKS).open("a", encoding="utf-8") as fh:
            fh.write(f"{data.get('tool_name') or '?'}\t{rel}\n")
    except OSError:
        pass
    print(
        f"ralph: `{rel}` is a protected file (--scope-check deny) and this phase does not name it, "
        "so the edit was blocked. Leave it as it is; if the work really needs it, say which change "
        "and why in your final reply.",
        file=sys.stderr,
    )
    return 2


def report_protect_blocks(log_path: Path) -> None:
    """After a phase: the edits the deny hook blocked, if any."""
    if SCOPE_CHECK != "deny" or not PROTECT_BLOCKS.is_file():
        return
    lines = [ln.split("\t", 1) for ln in PROTECT_BLOCKS.read_text(encoding="utf-8").splitlines() if "\t" in ln]
    PROTECT_BLOCKS.unlink(missing_ok=True)
    if not lines:
        return
    counts: dict[str, int] = {}
    for _tool, rel in lines:
        counts[rel] = counts.get(rel, 0) + 1
    warn(f"  scope check: blocked {len(lines)} edit(s) of protected files while the sessions ran:")
    for rel, n in counts.items():
        print(f"    {C.YELLOW}✋ {rel}{C.OFF}" + (f"  ({n} times)" if n > 1 else ""))
    try:
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(f"\n[scope check] blocked {len(lines)} edit(s) of protected files:\n")
            fh.writelines(f"  {rel} ({n})\n" for rel, n in counts.items())
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Named tests (0.9.0) — gate 2b. The plan names the tests each task needs:
# `/init` plans on a **Feature tests:** line and the bullets under it, `/plan`'s
# PHASES.md on a `Testes:` / `Tests:` line, sometimes as `tests/x.py::test_name`.
# A green suite cannot show that a named test was never written, so after gate 2
# ralph searches the project's test files for each name (`def test_x` in Python,
# the name as a word elsewhere) and checks each named test file exists. Only
# pending `- [ ]` tasks are checked. --test-names fix (default) turns a missing
# test into a fix cycle that lists it; warn only reports it; off skips the check.
# ---------------------------------------------------------------------------

TEST_NAMES = os.environ.get("RALPH_TEST_NAMES", "fix").strip() or "fix"   # fix | warn | off
TEST_NAME_WARNINGS: list[tuple[str, int]] = []   # (phase title, missing), for the final report
_TESTS_LABEL = re.compile(r"(?:^|[\s*·(-])(?:feature tests|tests|testes)\s*\**\s*:", re.IGNORECASE)
# A test name, backticked or not — but not the `test_x` inside a path such as `tests/test_x.py`.
_TEST_NAME = re.compile(r"(?<![\w/.\-])test_\w+(?![\w.(/\-])")
_TEST_EXTS = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".php", ".go", ".rb", ".rs", ".java", ".kt"}
_TEST_DIRS = {"tests", "test", "__tests__", "spec", "specs"}


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def named_tests(phase_text: str) -> list[tuple[int, str, list[str], list[str]]]:
    """(n, title, test names, test file paths) for each pending task that names tests.

    n counts the pending `- [ ]` items, as RALPH-TASK does. Names and paths come from
    the backticked tokens on a tests line and the lines indented under it.
    """
    out: list[tuple[int, str, list[str], list[str]]] = []
    n = 0
    current: list | None = None
    task_indent = 0
    label_indent: int | None = None
    in_fence = False
    for line in phase_text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        mark = _TASK.match(line)
        if mark or line.startswith("#") or (current is not None and line.strip()
                                            and _indent(line) <= task_indent and not line.lstrip().startswith(("-", "*"))):
            if current is not None and (current[2] or current[3]):
                out.append((current[0], current[1], current[2], current[3]))
            current, label_indent = None, None
            if mark and mark.group(1) == " ":
                n += 1
                raw = _TASK_ITEM.match(line)
                current = [n, _clean_title(raw.group(1)) if raw else f"task {n}", [], []]
                task_indent = _indent(line)
            continue
        if current is None:
            continue
        label = _TESTS_LABEL.search(line)
        if label:
            label_indent = _indent(line)
            text = line[label.end():]
        elif label_indent is not None and (not line.strip() or _indent(line) > label_indent):
            text = line
        else:
            label_indent = None
            continue
        for name in _TEST_NAME.findall(text):
            if name not in current[2]:
                current[2].append(name)
        for token in _BACKTICK.findall(text):
            path, _, name = token.partition("::")
            if name or "/" in path or "." in path:
                cleaned = _clean_area(path)
                # A test file: test-named, with a source extension (not `@pytest.mark.models`).
                if cleaned and "test" in PurePosixPath(cleaned).name.lower() \
                        and PurePosixPath(cleaned).suffix in _TEST_EXTS and cleaned not in current[3]:
                    current[3].append(cleaned)
    if current is not None and (current[2] or current[3]):
        out.append((current[0], current[1], current[2], current[3]))
    return out


def _test_files(root: Path = Path(".")) -> list[Path]:
    """The project's test files: test-named files, and every source file under a tests folder."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SNAPSHOT_SKIP]
        in_tests = any(part.lower() in _TEST_DIRS for part in Path(dirpath).parts)
        for name in filenames:
            path = Path(dirpath) / name
            if path.suffix not in _TEST_EXTS:
                continue
            if in_tests or "test" in name.lower() or "spec" in name.lower():
                found.append(path)
    return found


def missing_tests(phase_text: str) -> list[tuple[int, str, str]]:
    """(task n, task title, what is missing) for every named test or test file not in the project."""
    tasks = named_tests(phase_text)
    if not tasks:
        return []
    sources = {}
    for path in _test_files():
        try:
            sources[path] = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    missing = []
    for n, title, names, paths in tasks:
        for name in names:
            py_def = re.compile(rf"^\s*(?:async\s+)?def\s+{re.escape(name)}\s*\(", re.MULTILINE)
            word = re.compile(rf"\b{re.escape(name)}\b")
            if not any((py_def if p.suffix == ".py" else word).search(text) for p, text in sources.items()):
                missing.append((n, title, f"test `{name}`"))
        for path in paths:
            if not Path(path).is_file():
                missing.append((n, title, f"test file `{path}`"))
    return missing


def check_named_tests(phase: Phase, log_path: Path) -> tuple[bool, str]:
    """Gate 2b. (passed, fix-cycle cause). With --test-names warn a miss is reported and passes."""
    if TEST_NAMES == "off":
        return True, ""
    text = phase.path.read_text(encoding="utf-8", errors="replace")
    named = sum(len(names) + len(paths) for _, _, names, paths in named_tests(text))
    if not named:
        return True, ""
    missing = missing_tests(text)
    if not missing:
        success(f"  gate 2b PASSED — all {named} test(s) the plan names exist")
        return True, ""
    lines = [f"  - {what} (task {n}: {title})" for n, title, what in missing]
    try:
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(f"\n[gate 2b] {len(missing)} of {named} named test(s) not found:\n" + "\n".join(lines) + "\n")
    except OSError:
        pass
    if TEST_NAMES == "warn":
        warn(f"  gate 2b: WARNING — {len(missing)} of {named} test(s) the plan names do not exist:")
        for line in lines:
            print(f"  {C.YELLOW}{line}{C.OFF}")
        TEST_NAME_WARNINGS.append((phase.title, len(missing)))
        return True, ""
    fail(f"  gate 2b FAILED — {len(missing)} of {named} test(s) the plan names do not exist:")
    for line in lines:
        print(f"  {C.RED}{line}{C.OFF}")
    cause = (
        "The phase names tests that do not exist in the code (searched by the orchestrator in the "
        "project's test files, by exact name):\n" + "\n".join(lines) + "\n\n"
        "Write them, with exactly these names and the assertions the phase describes, then run the "
        "suite. If a test exists under another name, rename it to the plan's name."
    )
    return False, cause


def slugify(title: str) -> str:
    """'Phase 1 — Foundation & Database' -> 'phase-01-foundation-database'."""
    slug = title.lower()
    slug = re.sub(r"phase\s*", "phase-", slug, count=1)
    slug = re.sub(r"[^a-z0-9-]", "-", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    # Zero-pad the phase number so files sort correctly: phase-1- -> phase-01-.
    slug = re.sub(r"^phase-(\d)(-|$)", r"phase-0\1\2", slug)
    return slug


def exclude_phases_dir() -> None:
    """Keep .phases/ out of every per-phase commit, as ralph.sh does.

    git_commit() stages with `git add -A`, so without this every phase commit
    would carry ralph's own working files — split phases, prompts, logs. The
    entry goes in the repository's local exclude file, never in the project's
    .gitignore. `--git-path` resolves it correctly inside a git worktree too.
    """
    found = subprocess.run(["git", "rev-parse", "--git-path", "info/exclude"],
                           capture_output=True, text=True)
    if found.returncode != 0 or not found.stdout.strip():
        warn("could not locate .git/info/exclude — add .phases/ to .gitignore yourself")
        return
    exclude = Path(found.stdout.strip())
    lines = exclude.read_text(encoding="utf-8", errors="replace").splitlines() if exclude.is_file() else []
    if "/.phases/" not in lines:
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a", encoding="utf-8") as fh:
            if lines and not exclude.read_bytes().endswith(b"\n"):
                fh.write("\n")
            fh.write("/.phases/\n")
        log("Registered /.phases/ in .git/info/exclude (the project's .gitignore is untouched)")
    # An exclude cannot untrack files that an earlier run already committed.
    tracked = subprocess.run(["git", "ls-files", "--", ".phases"], capture_output=True, text=True).stdout
    if tracked.strip():
        warn(".phases/ is already tracked by git, so phase commits will keep updating it.")
        warn("Untrack it once (the files stay on disk): git rm -r --cached .phases")


def current_branch() -> str:
    """The checked-out branch ('' when HEAD is detached), unborn branches included."""
    out = subprocess.run(["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
                         capture_output=True, text=True, check=False)
    return out.stdout.strip() if out.returncode == 0 else ""


def guard_branch(dry_run: bool) -> None:
    """Stop before phase 1 when the phases would be committed on main/master (0.14.0).

    A run asked to do the work, not to put it on main: the developer merges when ready.
    --allow-main (RALPH_ALLOW_MAIN=1) runs anyway; a dry run only warns.
    """
    branch = current_branch()
    if ALLOW_MAIN or branch not in GUARDED_BRANCHES:
        return
    if dry_run:
        warn(f"On '{branch}': a real run stops here, before committing phases on it.")
        warn("  Create a branch first (git switch -c <feature>), or run with --allow-main.")
        return
    fail(f"On '{branch}': ralph commits every phase, and it does not commit on {branch} unless told to.")
    log("  Create a branch for this plan and run again:")
    log("      git switch -c <feature-name>")
    log("  Or run on it anyway: --allow-main (or RALPH_ALLOW_MAIN=1). --no-git makes no commits at all.")
    sys.exit(1)


def preflight(engine: str, input_file: Path, dry_run: bool, no_git: bool) -> bool:
    """Validate the environment. Returns whether git commits will be made."""
    if not input_file.is_file():
        fail(f"Phase plan not found: {input_file}")
        sys.exit(1)

    if not dry_run and engine == "claude" and shutil.which("claude") is None:
        fail("Claude Code CLI not found. Install: npm install -g @anthropic-ai/claude-code")
        sys.exit(1)

    if not dry_run and engine == "codex" and shutil.which("codex") is None:
        fail("Codex CLI not found. Install: npm install -g @openai/codex and run codex login")
        sys.exit(1)

    # Git is a convenience, not a requirement. If it's unavailable or the user
    # opted out, phases still run — the per-phase file report below is what
    # actually tells you what changed.
    use_git = False
    if no_git:
        log("Git disabled (--no-git): no commits will be made")
    elif shutil.which("git") is None:
        warn("git not found — running without commits")
    elif subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"], capture_output=True
    ).returncode != 0:
        warn("Not a git repository — running without commits")
    else:
        use_git = True
        exclude_phases_dir()
        guard_branch(dry_run)

    if not use_git and not dry_run:
        warn("Nothing will be committed, so there is no automatic undo for a bad phase.")
        warn("Back up the folder, or run one phase at a time with --step.")

    modes = [engine]
    if dry_run:
        modes.append("dry-run")
    modes.append("git" if use_git else "no-git")
    success(f"Pre-checks OK ({', '.join(modes)})")
    return use_git


def split_phases(input_file: Path, keep_logs: bool = False) -> list[Phase]:
    """Split the plan on '## Phase N' headings into one file per phase.

    keep_logs: a re-split in the MIDDLE of a run (after the plan changed) rewrites
    only the phase files and the manifest. Wiping .phases/ there would delete the
    logs and prompts of phases this run already finished — the only record of
    what they did when there is no git.
    """
    log(f"Splitting {input_file} into phases...")
    if keep_logs and PHASES_DIR.is_dir():
        for old in PHASES_DIR.glob("phase-*.md"):
            old.unlink()
        return _split_into_files(input_file)

    # Preserve run state across re-splits: .progress so a resumed run skips finished
    # phases, the appetite ledger so spent time is not forgotten, and the list of
    # discovered work so an undecided item is not silently dropped.
    # Also the record of which plan .progress belongs to, and the progress other
    # plans left stashed (`.progress@<key>`), so switching plans loses nothing.
    keep = [*PRESERVED_STATE, PROGRESS_PLAN, *PHASES_DIR.glob(".progress@*")]
    preserved = {p: p.read_bytes() for p in keep if p.is_file()}
    if PHASES_DIR.exists():
        shutil.rmtree(PHASES_DIR)
    for d in (PHASES_DIR, LOG_DIR, PROMPT_DIR):
        d.mkdir(parents=True, exist_ok=True)
    for path, data in preserved.items():
        path.write_bytes(data)
    return _split_into_files(input_file)


def _split_into_files(input_file: Path) -> list[Phase]:
    for d in (PHASES_DIR, LOG_DIR, PROMPT_DIR):
        d.mkdir(parents=True, exist_ok=True)
    phases: list[Phase] = []
    current: Path | None = None
    fence: str | None = None   # the ``` / ~~~ marker of the code block we are in

    with input_file.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            opener = FENCE.match(line)
            if opener and (fence is None or opener.group(1)[0] == fence[0] and len(opener.group(1)) >= len(fence)):
                fence = None if fence else opener.group(1)
            match = None if fence or opener else PHASE_HEADING.match(line)
            if not match and not fence and not opener and OTHER_H2.match(line):
                # Any other level-2 heading ends the phase, as in ralph.sh and the
                # /plan contract: a trailing `## Open Questions` with `- [ ]` items
                # would otherwise be fed to the last phase as work to do.
                current = None
                continue
            if match:
                title = match.group(1).strip()
                phase = Phase(filename=f"{slugify(title)}.md", title=title)
                phases.append(phase)
                current = phase.path
                current.write_text(line + "\n", encoding="utf-8")
                continue
            if current is not None:
                with current.open("a", encoding="utf-8") as out:
                    out.write(line + "\n")

    MANIFEST.write_text(
        "".join(f"{p.filename}|{p.title}\n" for p in phases), encoding="utf-8"
    )

    if not phases:
        fail(
            "No phases found. Every top-level phase must be an H2 heading of the form\n"
            "  ## Phase 1 — Title\n"
            "Check the headings in your plan file and re-run."
        )
        sys.exit(1)

    success(f"{len(phases)} phases extracted")
    return phases


# The stack deliberately is NOT stated here. Naming it in two places — this
# template and CLAUDE.md — guarantees they eventually disagree, and then every
# phase is told two different truths. CLAUDE.md is the single source; this
# template only points at it. (Both eval agents caught an earlier version of
# this template advertising a stack the project didn't use.)
PROMPT_TEMPLATE = """You are a senior software engineer working on this project.

## Where the project's rules live
Read CLAUDE.md (or AGENTS.md) first — it defines the language, framework,
commands, folder layout and conventions. It overrides any assumption you might
carry in from similar projects.

## Reference files
- {input_file} — the complete phase plan
- the specification chain next to it (project-description, user-stories,
  database-schema) — read whichever exist
- CLAUDE.md — the project's conventions

## Your task now
Implement COMPLETELY the phase described below.

For each item:
1. Write the item's listed tests first and run them: each must fail
   before the code that makes it pass exists. A test that already passes tests
   nothing — fix the test.
2. Write the complete code (leave no TODOs or placeholders)
3. Run the tests with the test-runner subagent
4. If a test fails, fix the code and run again
5. Only move to the next item once its tests pass

## Progress protocol (mandatory)
The orchestrator reads your output while you work to show the developer which
item of this phase you are on. The channel is plain text and needs no tool:
write, as a standalone line of your reply,

    RALPH-TASK <n> START     before you start item n
    RALPH-TASK <n> DONE      once the code AND the tests of item n are ready

where `<n>` is the position of the `- [ ]` item in this phase (1 for the first,
2 for the second, and so on; items marked [-] and [x] are not counted).

Rules:
- work on one item at a time, in order;
- write START before any reading or editing for that item, and DONE only when
  it is really finished;
- never write DONE for an item you did not implement;
- both lines are mandatory, even for a small item and for the last one.

## Mandatory rules
- READ CLAUDE.md before starting — it contains the project's conventions
- Use the project's own environment for every command (for Python, the .venv
  interpreter — never the global one). Installing into a global environment can
  break unrelated tooling on this machine.
- Class, file and method names must follow EXACTLY what the phase describes —
  later phases refer to them by name. A task's `Interfaces:` line gives the exact
  signatures it consumes and produces: match them, or report a RALPH-RULING
- Do not skip any item marked with [ ]
- Items marked [-] were cut from scope by the developer: do not implement them
- Test fixtures must create all their own dependencies, not assume prior state
- Name every test exactly as the phase lists it: the orchestrator checks that each
  named test exists, by name, after the suite passes
- At the end, use the test-runner subagent to validate that the whole suite passes

The orchestrator re-runs the suite itself after you finish, outside this
session. A phase does not pass because you believe it does — so if you cannot
get the suite green, say so plainly rather than reporting success.

## Work you discover outside this phase
If you find work that is needed but is not part of this phase — an endpoint or
field the code depends on that does not exist, a rule the spec never states, a
gap between the plan and the code — do NOT implement it and do NOT stop to ask.
Build everything else you can, and in your FINAL reply put one standalone line
per item, exactly in this form:
RALPH-DISCOVERED: <what is missing, and which task needs it>
The developer decides whether it gets planned or becomes a no-go.

## Decisions you make (mandatory to report)
When you depart from the phase text — a different name, signature, value, file or
approach than it states — or settle something it leaves open that later phases will
rely on, do not stop to ask: decide, keep going, and write one standalone line:
RALPH-RULING: <what you decided> — <why> — <cost if wrong>
The developer reviews these after the phase; a departure you do not report is a decision
made in secret. Work outside the phase is not a ruling: report it as RALPH-DISCOVERED.
{scope}{constraints}{no_gos}
## Phase to implement
{phase_body}
"""

CONSTRAINTS_SECTION = """
## Global constraints (the whole plan — every phase follows them)
{text}
"""

REVIEW_PLAN_SECTIONS = {
    "constraints": "\n## Global constraints (the whole plan) — a change that breaks one is a finding\n{text}\n",
    "focus": "\n## Review focus — the failure modes the plan expects to bite; check each against this change\n"
             "{text}\n",
    "no_gos": "\n## No-gos — the plan rules these out; an implementation of one is a finding\n{text}\n",
}

NO_GOS_SECTION = """
## No-gos (excluded on purpose — never implement these, never report them again)
{items}
"""

# A fix cycle is a FRESH session (`claude -p`, no --continue): it knows nothing
# but this prompt. So the retry header goes on top of the full phase prompt —
# rules, protocols and the phase itself — never in place of it. Without the
# phase, the fix session sees only a test failure and guesses what it was for.
RETRY_TEMPLATE = """## This is a fix cycle — a previous attempt at this phase failed

A previous session already worked on the phase below. Its work is already in the
files on disk: continue from it, do not start over and do not undo it.

What failed (checked by the orchestrator, outside that session):

{output}
{history}
Fix what is needed so the whole phase is implemented and the full test suite
passes. Before each fix, write one standalone line so the developer can follow along:
RALPH-FIX: <what you are fixing>

How to fix:
- Find the root cause before changing anything: read the whole failure, reproduce it
  with the single failing test, and state in one line what you think causes it and why.
- Make one change at a time and re-run the failing test after each; do not stack guesses.
- Fix the code, not the test — unless the test itself is wrong; then say so in a
  RALPH-RULING line.
- If the failure survives your fix, the cause you named was wrong: go back to the cause
  instead of adding a second fix on top.

Everything below is the original phase prompt — the rules and protocols still
apply in full.

---

"""


_PLAN_SECTION = re.compile(r"^#{2,3}\s+(Global Constraints|Review Focus)\s*$", re.IGNORECASE)
_ANY_HEADING = re.compile(r"^#{1,6}\s")


def plan_sections(input_file: Path) -> dict[str, str]:
    """The plan's `Global Constraints` and `Review Focus` sections (0.16.0), read above its first phase.

    Keys "constraints" and "focus"; a missing section is absent. A section ends at the next heading;
    the same heading inside a phase belongs to that phase, not to the plan.
    """
    if not input_file.is_file():
        return {}
    found: dict[str, list[str]] = {}
    current: list[str] | None = None
    in_fence = False
    for line in _read_lines(input_file)[0]:
        if FENCE.match(line):
            in_fence = not in_fence
        if not in_fence and PHASE_HEADING.match(line):
            break
        heading = None if in_fence else _PLAN_SECTION.match(line)
        if heading:
            current = found.setdefault("focus" if heading.group(1).lower() == "review focus" else "constraints", [])
            continue
        if not in_fence and _ANY_HEADING.match(line):
            current = None
            continue
        if current is not None:
            current.append(line)
    return {key: "\n".join(lines).strip() for key, lines in found.items() if "\n".join(lines).strip()}


def phase_prompt(phase: Phase, input_file: Path) -> str:
    no_gos = read_no_gos(input_file)
    constraints = plan_sections(input_file).get("constraints", "")
    return PROMPT_TEMPLATE.format(
        input_file=input_file.as_posix(),
        phase_body=phase.path.read_text(encoding="utf-8"),
        scope=scope_prompt(phase, input_file),
        no_gos=NO_GOS_SECTION.format(items="\n".join(f"- {n}" for n in no_gos)) if no_gos else "",
        constraints=CONSTRAINTS_SECTION.format(text=constraints) if constraints else "",
    )


def build_prompt(phase: Phase, input_file: Path) -> Path:
    prompt_path = PROMPT_DIR / f"{phase.path.stem}.txt"
    prompt_path.write_text(phase_prompt(phase, input_file), encoding="utf-8")
    return prompt_path


HISTORY_SECTION = """
## What earlier attempts of this phase tried
{items}
Their changes are on disk. Do not repeat a fix that already failed: find what it missed.
"""


def build_retry_prompt(phase: Phase, input_file: Path, output: str, history: list[str] | None = None) -> Path:
    """The fix-cycle prompt; `history` has one line per earlier attempt (0.14.0)."""
    prompt_path = PROMPT_DIR / f"{phase.path.stem}-retry.txt"
    past = HISTORY_SECTION.format(items="\n".join(f"- {h}" for h in history)) if history else ""
    prompt_path.write_text(
        RETRY_TEMPLATE.format(output=output, history=past) + phase_prompt(phase, input_file), encoding="utf-8"
    )
    return prompt_path


def kill_tree(proc: subprocess.Popen) -> None:
    """Kill a process and everything it started."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        # proc is claude.cmd's cmd.exe; node and the tools hang below it.
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()


def verifier_args(model: str | None = None) -> list[str]:
    """Flags of a gate-3 verifier session, and of a gate-4 reviewer (with its own `model`).

    Never --dangerously-skip-permissions: that flag approves EVERY tool, and then
    --allowedTools restricts nothing (checked against Claude Code 2.1: a verifier
    run that way wrote files through PowerShell). `--tools` instead decides which
    built-in tools exist in the session at all; --strict-mcp-config drops MCP
    servers, some of which can write elsewhere (GitHub, docs).
    """
    tools = ["Read", "Glob", "Grep"]
    extra: list[str] = []
    if VERIFY_ACCESS == "shell":
        shells = ["Bash", "PowerShell"] if os.name == "nt" else ["Bash"]
        tools += shells
        # Without pre-approval a headless session's shell call is refused.
        extra = ["--allowedTools", ",".join(shells)]
    return ["--model", model or VERIFY_MODEL, "--strict-mcp-config", "--tools", ",".join(tools), *extra]


def session_model_args(model: str | None = None) -> list[str]:
    """--model for an implementation or [c]hoose session; nothing when no model was chosen.

    `model` overrides MODEL for one session (the last fix attempt's --fix-model, 0.14.0).
    """
    chosen = model or MODEL
    return ["--model", chosen] if chosen else []


def session_mcp_args() -> list[str]:
    """MCP flags of an implementation or [c]hoose session: none unless --strict-mcp is on."""
    if not STRICT_MCP:
        return []
    args = ["--strict-mcp-config"]
    for config in MCP_CONFIGS:
        # One file per flag, as `--mcp-config=<file>`: the option is variadic, and the
        # `=` form keeps it from swallowing whatever argument follows.
        args.append(f"--mcp-config={config}")
    return args


def describe_mcp() -> str:
    if ENGINE == "codex":
        return "MCP: Codex implementation uses configured servers; read-only sessions ignore user config and are instructed not to use any MCP. Trusted project/system MCP cannot be sandboxed by Ralph."
    if not STRICT_MCP:
        return "MCP: sessions load every MCP server you have configured (--strict-mcp limits them)"
    if not MCP_CONFIGS:
        return "MCP: strict — implementation sessions load no MCP servers"
    return "MCP: strict — implementation sessions load only the servers in " + ", ".join(MCP_CONFIGS)


class CodexEvents:
    """Translate Codex exec JSONL into Ralph's existing internal event protocol.

    The original Codex JSONL is kept on disk. Each adapter owns exactly one turn.
    """
    def __init__(self) -> None:
        self.reply = ""
        self.failed = False
        self.commands = set()

    @staticmethod
    def assistant(block: dict) -> dict:
        return {"type": "assistant", "message": {"content": [block]}}

    def translate(self, event: dict) -> list[dict]:
        kind = event.get("type")
        if kind == "thread.started":
            return [{"type": "system", "subtype": "init"}]
        if kind == "turn.failed":
            self.failed = True
            detail = event.get("error") or {}
            return [{"type": "result", "subtype": "turn.failed", "is_error": True,
                     "result": str(detail.get("message", detail) if isinstance(detail, dict) else detail)}]
        if kind == "turn.completed":
            usage = event.get("usage") or {}
            total = usage.get("input_tokens", 0)
            cached = usage.get("cached_input_tokens", 0)
            # Codex input_tokens includes cached input; avoid counting it twice.
            return [{"type": "result", "subtype": "turn.failed" if self.failed else ("success" if self.reply else "missing agent reply"), "is_error": self.failed or not bool(self.reply),
                     "result": self.reply, "num_turns": 1,
                     "usage": {"input_tokens": max(0, total - cached),
                               "cache_read_input_tokens": cached, "output_tokens": usage.get("output_tokens", 0)}}]
        if kind in ("item.started", "item.completed"):
            item = event.get("item") or {}
            item_kind, ident = item.get("type"), item.get("id", "")
            if item_kind == "agent_message" and kind == "item.completed":
                self.reply = item.get("text") or ""
                return [self.assistant({"type": "text", "text": self.reply})]
            if item_kind == "command_execution":
                out = []
                if ident not in self.commands:
                    self.commands.add(ident)
                    out.append(self.assistant({"type": "tool_use", "id": ident, "name": "Bash",
                                               "input": {"command": item.get("command", "")}}))
                if kind == "item.completed":
                    out.append({"type": "user", "message": {"content": [
                        {"type": "tool_result", "tool_use_id": ident,
                         "content": item.get("aggregated_output", ""), "is_error": item.get("exit_code") != 0}]}})
                return out
            if item_kind == "file_change" and kind == "item.completed":
                return [self.assistant({"type": "tool_use", "name": "Edit", "id": ident,
                                        "input": {"file_path": change.get("path", "")}})
                        for change in item.get("changes", [])]
        return []


def codex_command(role: str, model: str | None = None) -> list[str]:
    """Native non-interactive Codex; keep implementation inside the workspace."""
    read_only = role in ("verify", "review", "choose")
    cmd = [shutil.which("codex") or "codex", "exec", "--json", "--skip-git-repo-check",
           "--sandbox", "read-only" if read_only else "workspace-write", "-c", 'approval_policy="never"']
    chosen = {"verify": VERIFY_MODEL, "review": REVIEW_MODEL}.get(role, model or MODEL)
    if chosen:
        cmd += ["--model", chosen]
    if read_only:
        # Do not load user MCP/plugin configuration for independent readers.
        # Trusted project/system configuration may still contain MCP servers.
        cmd += ["--ignore-user-config"]
    return cmd + ["-"]


def codex_prompt(prompt: str, role: str) -> str:
    if role in ("verify", "review", "choose"):
        return ("Use only local read/search operations in the read-only sandbox. "
                "Do not call MCP, plugins, or services; do not modify anything.\n\n" + prompt)
    prompt = prompt.replace("READ CLAUDE.md before starting", "READ AGENTS.md (or CLAUDE.md if absent) before starting")
    return ("This is Codex, not Claude Code. Read AGENTS.md first (CLAUDE.md is a fallback). "
            "If a Claude test-runner subagent is not available, read its instructions in "
            ".claude/agents/test-runner.md if present and run the exact project test command "
            "yourself; keep the same compact report. Run the approved formatter/linter on edited in-scope files; the Claude PostToolUse hook is not active. Follow all phase checks.\n\n" + prompt)


def run_engine(
    engine: str, prompt_path: Path, log_path: Path, dry_run: bool, tasks: list[str] | None = None,
    role: str = "impl", model: str | None = None,
) -> bool:
    if role == "impl":
        LAST_FIXES.clear()
        LAST_RULINGS.clear()
    if dry_run:
        log(f"[dry-run] would invoke {engine} with {prompt_path} ({prompt_path.stat().st_size} bytes)")
        log_path.write_text("[dry-run] no engine invoked\n", encoding="utf-8")
        return True

    prompt = prompt_path.read_text(encoding="utf-8")

    # CLAUDECODE is set when this script itself runs inside a Claude Code session;
    # leaving it set confuses the nested invocation, so drop it (the bash original
    # does the same with `env -u CLAUDECODE`).
    env = os.environ.copy()
    env.pop("CLAUDECODE", None)

    # The prompt goes in on STDIN, never as an argv element.
    #
    # Passing it as `-p "<prompt>"` requires shell=True on Windows to resolve
    # claude.CMD, and cmd.exe then truncates the argument at its first newline —
    # the agent silently receives only the first line of the phase prompt, asks
    # what you want, and exits 0. That looks like a successful phase that
    # produced no files. Resolving the executable's full path lets us drop the
    # shell entirely and stream the prompt in instead.
    exe = shutil.which("claude") or "claude"
    cmd = [exe, "-p", "--output-format", "stream-json", "--verbose"]
    if role == "verify":
        cmd += verifier_args()
    elif role == "review":
        cmd += verifier_args(REVIEW_MODEL)
    else:
        cmd.insert(1, "--dangerously-skip-permissions")
        cmd += session_model_args(model) + session_mcp_args() + protect_args()

    if engine == "codex":
        cmd = codex_command(role, model)
        prompt = codex_prompt(prompt, role)
    adapter = CodexEvents() if engine == "codex" else None

    global ENGINE_SECONDS
    engine_started = time.time()
    events_path = log_path.with_suffix(".jsonl")
    timed_out = threading.Event()
    with log_path.open("w", encoding="utf-8") as logfh, \
            events_path.open("a", encoding="utf-8") as evfh:
        # Appended after a marker, so a fix cycle no longer overwrites the attempt before it (0.8.0).
        evfh.write(json.dumps({"type": "ralph_session", "role": role,
                               "started": datetime.now().isoformat(timespec="seconds"), "engine": engine}) + "\n")
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            # Own process group on POSIX, so the whole tree can be killed at once
            # (claude spawns node, which spawns tools). Windows uses taskkill /T.
            start_new_session=(os.name != "nt"),
        )
        assert proc.stdin is not None and proc.stdout is not None

        # A hung session would otherwise hang the whole loop, forever. The timer
        # kills the process tree; that closes stdout and ends the read loop below.
        def on_timeout() -> None:
            timed_out.set()
            kill_tree(proc)

        timer = threading.Timer(ENGINE_TIMEOUT, on_timeout)
        timer.daemon = True
        timer.start()
        progress: StreamProgress | None = None
        try:
            # Prompts are a few KB — comfortably inside the pipe buffer, so writing
            # it all before reading any output cannot deadlock.
            try:
                proc.stdin.write(prompt)
                proc.stdin.close()
            except OSError:   # the engine died before reading its prompt
                pass

            # A verifier's reply is parsed and reported by gate 3, not echoed raw.
            progress = StreamProgress(logfh, PROGRESS if role == "impl" else "off", tasks,
                                      echo_result=(role == "impl"))
            for line in proc.stdout:
                evfh.write(line)
                if adapter is None:
                    progress.feed(line)
                else:
                    try:
                        event = json.loads(line)
                    except ValueError:
                        progress.feed(line)
                        continue
                    if isinstance(event, dict):
                        if event.get("type") in ("error", "turn.failed"):
                            logfh.write(line + "\n")
                        for normalized in adapter.translate(event):
                            progress.feed(json.dumps(normalized))

            proc.wait()
            progress.finish()
        except KeyboardInterrupt:
            # Ctrl+C: never leave a session running unattended behind us.
            kill_tree(proc)
            raise
        finally:
            timer.cancel()
            # Only the engine's own wall time counts against the appetite — never
            # the time spent sleeping through a usage limit, which happens outside
            # this call. Counted even when interrupted: that time was spent.
            ENGINE_SECONDS += time.time() - engine_started
            if progress is not None:
                ENGINE_USAGE.add(progress.usage)
                if role == "impl":
                    LAST_FIXES.extend(progress.fixes)
                    LAST_RULINGS.extend(progress.rulings)

    # Gate 0. The exit code alone is not proof the session finished: claude -p
    # can exit 0 after an error result (max turns, an execution error), and a
    # session cut off mid-stream never emits its `result` event at all. Read the
    # result event, as ralph.sh does.
    global ENGINE_ERROR
    if timed_out.is_set():
        ENGINE_ERROR = (
            f"the engine timed out after {format_duration(int(ENGINE_TIMEOUT))} and was killed "
            "(raise it with --engine-timeout MINUTES)"
        )
    elif proc.returncode != 0:
        ENGINE_ERROR = f"the engine exited with code {proc.returncode}"
    elif not progress.saw_result:
        ENGINE_ERROR = "the session ended without a result event (it was cut off before finishing)"
    elif progress.error:
        ENGINE_ERROR = f"the session ended with an error result ({progress.error})"
    else:
        ENGINE_ERROR = ""
    return not ENGINE_ERROR


# ---------------------------------------------------------------------------
# Live progress. `claude -p --output-format text` prints nothing until the session
# ends, so a phase looked frozen for its whole run. With stream-json every
# assistant message and tool call arrives as one JSON line while it happens; this
# turns them into a few readable lines. The phase log stays plain text — the
# progress lines plus the final reply — because collect_discovered, the usage-
# limit detector and the retry prompt all read it.
# ---------------------------------------------------------------------------

# The same markers ralph.sh reads (`task_protocol_block` there).
_TASK_EVENT = re.compile(r"RALPH-TASK\s+(\d+)\s+(START|DONE)\b", re.IGNORECASE)
_FIX_MARK = re.compile(r"^\s*[*`_]*RALPH-FIX[*`_]*\s*:\s*(.+?)[*`_]*\s*$", re.MULTILINE)
_RULING_MARK = re.compile(r"^\s*[-*`_]*\s*[*`_]*RALPH-RULING[*`_]*\s*:\s*(.+?)[*`_]*\s*$", re.MULTILINE)
_TASK_ITEM = re.compile(r"^\s*[-*]\s+\[ \]\s+(.+?)\s*$", re.MULTILINE)


def task_titles(phase_text: str) -> list[str]:
    """Titles of the phase's pending `- [ ]` items, in order — what RALPH-TASK <n> counts."""
    return [_clean_title(raw) for raw in _TASK_ITEM.findall(phase_text)]


def _clean_title(raw: str) -> str:
    """A task line without its `**Task:**` label and markdown, at most 80 characters."""
    title = re.sub(r"\*\*(?:Task|Tarefa)\s*:?\*\*\s*:?\s*", "", raw, flags=re.IGNORECASE)
    title = title.replace("**", "").replace("`", "").strip()
    return title if len(title) <= 80 else title[:77].rstrip() + "..."
_TEST_COUNT = re.compile(
    r"\b(\d+) (passed|failed|errors?|skipped|deselected|xfailed|xpassed)\b", re.IGNORECASE
)
_TEST_TIME = re.compile(r"\bin (\d+(?:\.\d+)?)\s?s\b")


def summarize_tests(text: str) -> tuple[str, bool]:
    """The runner's summary in `text` and whether anything failed: ("54 passed in 9.8s", False).

    Test-run output often mentions counts in prose too ("the 3 skipped are guards"), so the
    last count found is not the summary. The summary is the line that carries a duration
    (pytest's `... in 9.87s`), the later one on a tie; without any, the line with the most
    counts. Only a failed/error count above 0 is a failure: "0 failed" is green.
    """
    best: tuple[tuple[bool, int], str, bool] | None = None
    for line in text.splitlines():
        counts = _TEST_COUNT.findall(line)
        if not counts:
            continue
        timed = _TEST_TIME.search(line)
        rank = (bool(timed), len(counts))
        if best is None or rank >= best[0]:
            summary = ", ".join(f"{n} {kind}" for n, kind in counts)
            if timed:
                summary += f" in {timed.group(1)}s"
            failed = any(int(n) > 0 and kind.lower().startswith(("failed", "error")) for n, kind in counts)
            best = (rank, summary, failed)
    return (best[1], best[2]) if best else ("finished", False)
_EDIT_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
_SHELL_TOOLS = {"Bash", "PowerShell"}
_AGENT_TOOLS = {"Task", "Agent"}


def _block_text(content: object) -> str:
    """Text of a message/tool_result `content`, which is a string or a list of blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"
        )
    return ""


class StreamProgress:
    """Reads Claude Code's stream-json output; prints progress, writes the text log."""

    def __init__(self, logfh, level: str, tasks: list[str] | None = None, echo_result: bool = True) -> None:
        self.echo_result = echo_result
        self.logfh = logfh
        self.level = level
        self.titles = tasks or []
        self.highest = 0               # highest item number announced so far
        self.started = time.time()
        self.tests: set[str] = set()   # tool_use ids of running test commands
        self.edits = 0
        self.result: str | None = None
        self.saw_result = False        # gate 0: a session that really ended emits one `result`
        self.error: str | None = None  # its subtype when that result says is_error
        self.usage: Usage | None = None  # cost and tokens the result event(s) report
        self.inits = 0                   # a second `init` is the session resuming after a background task
        self.fixes: list[str] = []       # RALPH-FIX lines, in order (0.14.0: fed to the next fix cycle)
        self.rulings: list[str] = []     # RALPH-RULING lines, deduplicated (0.14.0)
        # The task in progress: (label, number or None for a fix, started_at, edits at start).
        self.current: tuple[str, int | None, float, int] | None = None

    def _elapsed(self) -> str:
        return format_duration(int(time.time() - self.started))

    def _label(self, number: int) -> str:
        total = f"/{len(self.titles)}" if self.titles else ""
        title = self.titles[number - 1] if 0 < number <= len(self.titles) else ""
        return f"task {number}{total}: {title}" if title else f"task {number}{total}"

    def _close_task(self, implied: bool = False) -> None:
        """Report the task in progress as finished."""
        if self.current is None:
            return
        label, number, began, edits_before = self.current
        took = format_duration(int(time.time() - began))
        note = ", no DONE marker" if implied and number is not None else ""
        self._emit(
            f"✔ Finished {label}  (took {took}, {self.edits - edits_before} edits{note})", C.GREEN
        )
        self.current = None

    def _open(self, label: str, number: int | None) -> None:
        self._emit(f"▶ Starting {label}  (+{self._elapsed()})", C.YELLOW)
        self.current = (label, number, time.time(), self.edits)

    def _task_start(self, number: int) -> None:
        if self.current and self.current[1] == number:
            return                     # repeated START for the item already running
        self._close_task(implied=True)
        if number > self.highest + 1:
            first, last = self.highest + 1, number - 1
            which = f"task {first} was" if first == last else f"tasks {first}–{last} were"
            self._emit(f"  ({which} not announced)", C.YELLOW)
        self.highest = max(self.highest, number)
        self._open(self._label(number), number)

    def _task_done(self, number: int) -> None:
        if self.current and self.current[1] == number:
            self._close_task()
            return
        # DONE without a matching START: report it on its own.
        self.highest = max(self.highest, number)
        self._emit(f"✔ Finished {self._label(number)}", C.GREEN)

    def _markers(self, text: str) -> None:
        for number, kind in _TASK_EVENT.findall(text):
            if kind.upper() == "START":
                self._task_start(int(number))
            else:
                self._task_done(int(number))
        for fix in _FIX_MARK.findall(text):
            self._close_task(implied=True)
            self._open(f"fix: {fix}", None)
        for ruling in _RULING_MARK.findall(text):
            self._emit(f"  ruling: {ruling}", C.YELLOW)

    def _collect(self, text: str) -> None:
        """Keep the RALPH-FIX and RALPH-RULING lines, whatever the progress level."""
        self.fixes += [f.strip() for f in _FIX_MARK.findall(text)]
        for ruling in _RULING_MARK.findall(text):
            if ruling.strip().lower() not in {r.lower() for r in self.rulings}:
                self.rulings.append(ruling.strip())

    def _emit(self, msg: str, color: str = "") -> None:
        tail = C.OFF if color else ""
        print(f"{C.BLUE}[{_stamp()}]{C.OFF}   {color}{msg}{tail}", flush=True)
        self.logfh.write(f"[{_stamp()}]   {msg}\n")
        self.logfh.flush()

    def feed(self, raw: str) -> None:
        line = raw.strip()
        if not line:
            return
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            event = None
        if not isinstance(event, dict):
            # Not an event — claude's own startup/error output. Pass it through.
            sys.stdout.write(raw)
            self.logfh.write(raw)
            return
        kind = event.get("type")
        top_level = event.get("parent_tool_use_id") is None   # subagent chatter is skipped
        if kind == "system" and event.get("subtype") == "init" and self.level != "off":
            if self.inits:
                self._emit("session resumed — a background task the agent started has finished")
            else:
                self._emit("session started — the agent reads the conventions and sources first")
            self.inits += 1
        elif kind == "assistant" and top_level:
            for block in (event.get("message") or {}).get("content") or []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "text":
                    self._collect(block.get("text", ""))
                    if self.level != "off":
                        self._markers(block.get("text", ""))
                elif block.get("type") == "tool_use":
                    self._tool_use(block)
        elif kind == "user" and top_level:
            content = (event.get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    self._tool_result(block)
        elif kind == "result":
            self.result = event.get("result") or ""
            self._collect(self.result)
            self.saw_result = True
            self.usage = Usage.combine(self.usage, Usage.from_event(event))
            if event.get("is_error"):
                self.error = str(event.get("subtype") or "error")
            if event.get("is_error") or event.get("api_error_status"):
                # Keep the raw event: the usage-limit detector matches api_error_status.
                self.logfh.write(line + "\n")

    def _tool_use(self, block: dict) -> None:
        name = block.get("name", "")
        args = block.get("input") or {}
        if name in _EDIT_TOOLS:
            self.edits += 1
            if self.level == "tools":
                target = args.get("file_path") or args.get("notebook_path") or ""
                self._emit(f"  edit {self._short_path(target)}")
        elif name in _AGENT_TOOLS:
            sub = str(args.get("subagent_type", ""))
            if "test" in sub:
                self.tests.add(block.get("id", ""))
                if self.level != "off":
                    self._emit(f"  tests: running ({sub}) {args.get('description', '')}".rstrip())
            elif self.level == "tools":
                self._emit(f"  agent {sub or 'general'}: {args.get('description', '')}")
        elif name in _SHELL_TOOLS:
            command = str(args.get("command", "")).strip().splitlines()
            first = command[0] if command else ""
            if "pytest" in first:
                self.tests.add(block.get("id", ""))
                if self.level != "off":
                    self._emit(f"  tests: {first[:100]}")
            elif self.level == "tools":
                self._emit(f"  $ {first[:100]}")

    def _tool_result(self, block: dict) -> None:
        tool_id = block.get("tool_use_id", "")
        if tool_id not in self.tests:
            return
        self.tests.discard(tool_id)
        if self.level == "off":
            return
        summary, bad = summarize_tests(_block_text(block.get("content")))
        self._emit(f"  tests: {summary}", C.RED if bad else C.GREEN)

    @staticmethod
    def _short_path(path: str) -> str:
        try:
            return Path(path).resolve().relative_to(Path.cwd().resolve()).as_posix()
        except (ValueError, OSError):
            return path

    def finish(self) -> None:
        """Print and log the agent's final reply — what --output-format text used to show."""
        if self.level != "off":
            self._close_task(implied=True)
            cost = f", {self.usage.short()}" if self.usage else ""
            self._emit(f"engine finished (+{self._elapsed()}, {self.edits} edits{cost})")
        if self.result:
            text = self.result if self.result.endswith("\n") else self.result + "\n"
            if self.echo_result:
                sys.stdout.write(text)
            self.logfh.write(text)


# ---------------------------------------------------------------------------
# Session summary (0.8.0). Every session's raw event stream is appended to
# .phases/logs/<phase>.jsonl (the verifier's to <phase>.verify-<n>.jsonl) after a
# `{"type": "ralph_session", ...}` marker line, so fix cycles no longer overwrite
# each other. `python ralph.py --summary [N]` reads those files (no engine, no
# git) and prints, per phase and per session: the outcome, time, turns, cost and
# tokens, the tools used, the files edited, the test runs, the shell commands that
# failed, the RALPH-TASK / RALPH-FIX / RALPH-DISCOVERED lines, the verifier's
# verdicts and the start of the final reply. It also writes .phases/summary.md, so
# a Claude Desktop session can read one file instead of the raw logs. The logs
# cover the latest run: ralph clears .phases/logs/ when a run starts.
# ---------------------------------------------------------------------------

SUMMARY_FILE = PHASES_DIR / "summary.md"
_DISCOVERED_LINE = re.compile(r"^\s*\**RALPH-DISCOVERED\**\s*:\s*(.+?)\s*$", re.MULTILINE)
_TEST_COMMAND = re.compile(r"\b(pytest|unittest|vitest|jest|phpunit|go test|cargo test|npm (?:run )?test)\b")


@dataclass
class SessionSummary:
    role: str = "impl"                   # impl | verify | review
    started: str = ""
    outcome: str = "no result event"     # success, or the error subtype
    seconds: float | None = None
    turns: int | None = None
    usage: Usage | None = None
    reply: str = ""
    tasks_started: int = 0
    tasks_done: int = 0

    def __post_init__(self) -> None:
        self.tools: dict[str, int] = {}
        self.files: list[str] = []
        self.tests: list[tuple[str, str, bool]] = []   # (command, summary, failed)
        self.failed_commands: list[str] = []
        self.fixes: list[str] = []
        self.discovered: list[str] = []
        self.rulings: list[str] = []


def _project_relative(path: str) -> str:
    if not path:
        return ""
    p = Path(path)
    if not p.is_absolute():
        return p.as_posix()
    try:
        return p.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except (OSError, ValueError):
        return p.as_posix()


def _summarize_events(lines: list[str], role: str) -> list[SessionSummary]:
    """One SessionSummary per session in a .jsonl; a file without markers is one session."""
    sessions: list[SessionSummary] = []
    pending: dict[str, tuple[str, str]] = {}   # tool_use_id -> (kind, command)
    current: SessionSummary | None = None
    def normalized_lines():
        adapter = None
        for raw in lines:
            try:
                event = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("type") == "ralph_session":
                adapter = CodexEvents() if event.get("engine") == "codex" else None
                yield raw
            elif adapter is not None:
                for item in adapter.translate(event):
                    yield json.dumps(item)
            else:
                yield raw

    for raw in normalized_lines():
        try:
            event = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        if kind == "ralph_session" or current is None:
            current = SessionSummary(role=str(event.get("role") or role), started=str(event.get("started") or ""))
            sessions.append(current)
            pending.clear()
            if kind == "ralph_session":
                continue
        s = current
        if kind == "assistant":
            for block in (event.get("message") or {}).get("content") or []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "text" and event.get("parent_tool_use_id") is None:
                    text = block.get("text", "")
                    for _number, what in _TASK_EVENT.findall(text):
                        if what.upper() == "START":
                            s.tasks_started += 1
                        else:
                            s.tasks_done += 1
                    s.fixes += [m.strip() for m in _FIX_MARK.findall(text)]
                    s.rulings += [r for r in (m.strip() for m in _RULING_MARK.findall(text))
                                  if r.lower() not in {x.lower() for x in s.rulings}]
                elif block.get("type") == "tool_use":
                    name = str(block.get("name", ""))
                    args = block.get("input") or {}
                    s.tools[name] = s.tools.get(name, 0) + 1
                    if name in _EDIT_TOOLS:
                        target = _project_relative(str(args.get("file_path") or args.get("notebook_path") or ""))
                        if target and target not in s.files:
                            s.files.append(target)
                    elif name in _SHELL_TOOLS:
                        command = (str(args.get("command", "")).strip().splitlines() or [""])[0][:120]
                        kind_of = "test" if _TEST_COMMAND.search(command) else "shell"
                        pending[block.get("id", "")] = (kind_of, command)
                    elif name in _AGENT_TOOLS and "test" in str(args.get("subagent_type", "")):
                        pending[block.get("id", "")] = ("test", f"{args.get('subagent_type')} subagent")
        elif kind == "user":
            content = (event.get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                if not (isinstance(block, dict) and block.get("type") == "tool_result"):
                    continue
                what, command = pending.pop(block.get("tool_use_id", ""), ("", ""))
                if what == "test":
                    summary, bad = summarize_tests(_block_text(block.get("content")))
                    s.tests.append((command, summary, bad or bool(block.get("is_error"))))
                elif what == "shell" and block.get("is_error"):
                    s.failed_commands.append(command)
        elif kind == "result":
            s.outcome = "success" if not event.get("is_error") else str(event.get("subtype") or "error")
            # A session resumed after a background task has a second `result`:
            # time, turns and tokens add up; the reply is the last one.
            if isinstance(event.get("duration_ms"), (int, float)):
                s.seconds = (s.seconds or 0) + event["duration_ms"] / 1000
            if isinstance(event.get("num_turns"), int):
                s.turns = (s.turns or 0) + event["num_turns"]
            s.usage = Usage.combine(s.usage, Usage.from_event(event))
            s.reply = str(event.get("result") or "")
            s.discovered += [d for d in _DISCOVERED_LINE.findall(s.reply) if d not in s.discovered]
            s.rulings += [r for r in (m.strip() for m in _RULING_MARK.findall(s.reply))
                          if r.lower() not in {x.lower() for x in s.rulings}]
    return sessions


def _phase_title(stem: str) -> str:
    if stem == "branch":
        return "The whole branch (--final-review)"
    path = PHASES_DIR / f"{stem}.md"
    if path.is_file():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            heading = PHASE_HEADING.match(line)
            if heading:
                return heading.group(1)
    return stem


def _session_lines(s: SessionSummary, label: str) -> list[str]:
    head = [label, s.outcome]
    if s.seconds is not None:
        head.append(format_duration(int(s.seconds)))
    if s.turns is not None:
        head.append(f"{s.turns} turns")
    if s.usage is not None and s.usage.reported:
        head.append(s.usage.short())
    out = [f"### {' · '.join(head)}", ""]
    if s.role == "impl" and (s.tasks_started or s.tasks_done):
        out.append(f"- Tasks: {s.tasks_started} started, {s.tasks_done} done")
    if s.tools:
        edits = sum(n for t, n in s.tools.items() if t in _EDIT_TOOLS)
        shells = sum(n for t, n in s.tools.items() if t in _SHELL_TOOLS)
        parts = [f"{n} {t}" for t, n in sorted(s.tools.items(), key=lambda kv: (-kv[1], kv[0]))]
        out.append(f"- Tools: {sum(s.tools.values())} calls ({', '.join(parts)}); {edits} edits, "
                   f"{shells} shell commands")
    if s.files:
        shown = ", ".join(f"`{f}`" for f in s.files[:15])
        more = f" and {len(s.files) - 15} more" if len(s.files) > 15 else ""
        out.append(f"- Files edited ({len(s.files)}): {shown}{more}")
    if s.tests:
        last_cmd, last, bad = s.tests[-1]
        reds = sum(1 for *_, b in s.tests if b)
        out.append(f"- Test runs: {len(s.tests)} ({reds} red); last: {last}{' (red)' if bad else ''} "
                   f"from `{last_cmd}`")
    if s.failed_commands:
        out.append(f"- Shell commands that failed ({len(s.failed_commands)}): "
                   + "; ".join(f"`{c}`" for c in s.failed_commands[:5]))
    for fix in s.fixes:
        out.append(f"- RALPH-FIX: {fix}")
    for item in s.discovered:
        out.append(f"- RALPH-DISCOVERED: {item}")
    for ruling in s.rulings:
        out.append(f"- RALPH-RULING: {ruling}")
    if s.role == "review":
        findings, verdict = parse_review(s.reply)
        out += [f"- REVIEW: {sev} {text}" for sev, text in findings]
        out.append(f"- REVIEW-VERDICT: {verdict or 'none'}")
    elif s.role == "verify":
        verdicts = parse_verdicts(s.reply)
        for n in sorted(verdicts):
            status, reason = verdicts[n]
            out.append(f"- TASK {n}: {status}" + (f" — {reason}" if reason else ""))
    elif s.reply.strip():
        flat = " ".join(s.reply.strip().split())
        out.append(f"- Final reply: {flat[:240]}{'…' if len(flat) > 240 else ''}")
    return out + [""]


def build_summary(only: str | None = None) -> str | None:
    """The markdown summary of every phase's sessions in .phases/logs/, or None when there are none."""
    files = sorted(LOG_DIR.glob("*.jsonl")) if LOG_DIR.is_dir() else []
    by_phase: dict[str, list[Path]] = {}
    for f in files:
        by_phase.setdefault(re.split(r"\.(?:verify|review)-", f.stem)[0], []).append(f)
    wanted = re.compile(rf"^phase-0*{re.escape(only)}-") if only else None
    out = ["# Session summary", "",
           "From `.phases/logs/*.jsonl` (the latest run). Cost is at API prices.", ""]
    found = False
    for stem in sorted(by_phase):
        if wanted and not wanted.match(stem):
            continue
        found = True
        sessions: list[tuple[str, SessionSummary]] = []
        for f in (f for f in by_phase[stem] if ".verify-" not in f.name and ".review-" not in f.name):
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
            for i, s in enumerate(_summarize_events(lines, "impl"), 1):
                sessions.append((f"Implementation session {i}", s))
        for f in sorted(f for f in by_phase[stem] if ".verify-" in f.name):
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
            # verify-<n>: the verifier of attempt n; a trailing "b" is its one retry.
            tag = f.stem.split(".verify-")[1]
            label = f"Verifier after attempt {tag.rstrip('b')}" + (" (retry)" if tag.endswith("b") else "")
            for s in _summarize_events(lines, "verify"):
                sessions.append((label, s))
        for f in sorted(f for f in by_phase[stem] if ".review-" in f.name):
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
            tag = f.stem.split(".review-")[1]
            label = ("Final review of the branch" if tag.rstrip("b") == "final"
                     else f"Reviewer after attempt {tag.rstrip('b')}") + (" (retry)" if tag.endswith("b") else "")
            for s in _summarize_events(lines, "review"):
                sessions.append((label, s))
        total = Usage()
        seconds = 0.0
        for _, s in sessions:
            total.add(s.usage)
            seconds += s.seconds or 0
        n_impl = sum(1 for _, s in sessions if s.role == "impl")
        n_review = sum(1 for _, s in sessions if s.role == "review")
        n_verify = len(sessions) - n_impl - n_review
        head = (f"{n_impl} implementation, {n_verify} verifier and {n_review} reviewer session(s) · " if n_review
                else f"{n_impl} implementation and {n_verify} verifier session(s) · ") + format_duration(int(seconds))
        if total.reported:
            head += f" · {total.short()} · {total.tokens_text()}"
        out += [f"## {_phase_title(stem)}", "", head, ""]
        for label, s in sessions:
            out += _session_lines(s, label)
    if not found:
        return None
    return "\n".join(out).rstrip() + "\n"


def print_summary(only: str | None) -> int:
    text = build_summary(only)
    if text is None:
        what = f"phase {only}" if only else "any phase"
        fail(f"No session logs for {what} in {LOG_DIR.as_posix()}/: run a phase first "
             "(ralph clears the logs when a run starts).")
        return 1
    print(text)
    SUMMARY_FILE.write_text(text, encoding="utf-8")
    log(f"Written to {SUMMARY_FILE.as_posix()}")
    return 0


# ---------------------------------------------------------------------------
# Usage-limit resilience — the same invariant as ralph.sh: an account limit is
# not a phase failure. Wait for the reset and re-run the SAME attempt, without
# consuming a retry. Without this, the engine refuses in under a second and all
# retries are gone before the limit could possibly have reset.
# ---------------------------------------------------------------------------

LIMIT_MAX_WAITS = int(os.environ.get("RALPH_MAX_LIMIT_WAITS", "20"))
LIMIT_WAIT_DEFAULT = int(os.environ.get("RALPH_LIMIT_WAIT_DEFAULT", "1800"))
LIMIT_BUFFER = int(os.environ.get("RALPH_LIMIT_BUFFER", "60"))
# --no-limit-wait: stop at the first limit hit instead of sleeping until the reset.
NO_LIMIT_WAIT = os.environ.get("RALPH_NO_LIMIT_WAIT", "") not in ("", "0")

# Claude Code has no single limit message. Seen so far:
#   "Claude AI usage limit reached|1753362600"                (raw epoch)
#   "You've hit your session limit · resets 9pm (America/Sao_Paulo)"
#   "You've hit your session limit · resets 11:10am"
#   "5-hour limit reached"
# plus api_error_status 429 in JSON output. Only the END of the output is
# searched: the project's own test output can print "429" or "rate limit", and
# matching that would put a healthy run to sleep for half an hour.
_LIMIT_PATTERN = re.compile(
    r"usage limit reached|hit your (?:[A-Za-z0-9-]+ ){1,2}limit|\d+-hour limit reached"
    r'|"api_error_status"\s*:\s*429',
    re.IGNORECASE,
)
_EPOCH_PATTERN = re.compile(r"(?:usage limit reached|reset)[^0-9\n]*(\d{10,13})", re.IGNORECASE)
# "resets 9pm", "resets at 11:10am", "resets Sep 27, 12am (America/Sao_Paulo)"
_HUMAN_PATTERN = re.compile(
    r"resets?\s+(?:at\s+)?(?:([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(?:at\s+)?)?"
    r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)(?:\s*\(([A-Za-z_]+/[A-Za-z_/]+)\))?",
    re.IGNORECASE,
)
_MONTHS = {m: i for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def detect_usage_limit(output: str, now: datetime | None = None) -> tuple[bool, datetime | None]:
    """(limit hit?, reset time if the message gave one) from the end of the engine output."""
    tail = "\n".join(output.splitlines()[-20:])
    if not _LIMIT_PATTERN.search(tail):
        return False, None

    epoch = _EPOCH_PATTERN.search(tail)
    if epoch:
        value = int(epoch.group(1))
        return True, datetime.fromtimestamp(value / 1000 if value >= 10**12 else value).astimezone()

    human = _HUMAN_PATTERN.search(tail)
    if not human:
        return True, None
    month_name, day, hour, minute, meridiem, zone = human.groups()
    hour = int(hour) % 12 + (12 if meridiem.lower() == "pm" else 0)
    tz = None
    if zone:
        try:
            from zoneinfo import ZoneInfo

            tz = ZoneInfo(zone)
        except Exception:  # unknown zone, or no tz database on this machine
            tz = None
    current = (now or datetime.now().astimezone()).astimezone(tz)
    reset = current.replace(hour=hour, minute=int(minute or 0), second=0, microsecond=0)
    month = _MONTHS.get((month_name or "")[:3].lower())
    if month and day:
        # A dated reset ("Sep 27, 12am" — weekly limits): this year, or next year
        # when that date has already gone by.
        reset = reset.replace(month=month, day=int(day))
        if reset <= current:
            reset = reset.replace(year=reset.year + 1)
    elif reset <= current:
        reset += timedelta(days=1)
    return True, reset


def wait_for_reset(reset: datetime | None, wait_number: int) -> None:
    if reset is not None:
        seconds = max(int((reset - datetime.now().astimezone()).total_seconds()) + LIMIT_BUFFER, LIMIT_BUFFER)
        warn(f"  usage limit reached — reset expected at {reset:%d/%m %H:%M} ({reset.tzname()})")
    else:
        seconds = LIMIT_WAIT_DEFAULT
        warn("  usage limit reached — no reset time in the output; waiting the fallback period")
    warn(
        f"  wait {wait_number}/{LIMIT_MAX_WAITS}: sleeping {format_duration(seconds)}, "
        "then re-running the SAME attempt (no retry consumed)"
    )
    while seconds > 0:
        chunk = min(60, seconds)
        time.sleep(chunk)
        seconds -= chunk
        if seconds > 0:
            log(f"  resuming in {format_duration(seconds)}...")
    success("  limit window should be over — resuming")


def run_engine_through_limits(
    engine: str, prompt_path: Path, log_path: Path, dry_run: bool, tasks: list[str] | None = None,
    role: str = "impl", model: str | None = None,
) -> tuple[bool, bool]:
    """Run the engine, sleeping through usage limits. Returns (engine_ok, gave_up_on_limit)."""
    waits = 0
    while True:
        ok = run_engine(engine, prompt_path, log_path, dry_run, tasks, role, model)
        if dry_run or not log_path.is_file():
            return ok, False
        hit, reset = detect_usage_limit(log_path.read_text(encoding="utf-8", errors="replace"))
        if not hit:
            return ok, False
        if NO_LIMIT_WAIT:
            when = f" (resets {reset:%d/%m %H:%M})" if reset else ""
            fail(f"  usage limit reached{when} — not waiting (--no-limit-wait); the phase stays pending")
            return False, True
        waits += 1
        if waits > LIMIT_MAX_WAITS:
            fail(f"  usage limit hit {waits} times in a row on this phase (cap: {LIMIT_MAX_WAITS})")
            fail("  giving up instead of sleeping indefinitely; the phase stays pending")
            return False, True
        wait_for_reset(reset, waits)


def _shell_arg(text: str) -> str:
    return f'"{text}"' if re.search(r"[\s$'\"]", text) else text


def ralph_command(extra: list[str]) -> str:
    """The command that runs this very ralph.py again, with forward slashes.

    It works as typed in Git Bash and in PowerShell: the interpreter is the one
    running now (relative when it lives in the project), and the script path
    starts at $HOME when it can, quoted so both shells expand it.
    """
    def posix(path: Path) -> str:
        try:
            return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
        except ValueError:
            return path.resolve().as_posix()

    python = posix(Path(sys.executable))
    script = Path(__file__).resolve()
    try:
        shown = '"$HOME/' + script.relative_to(Path.home().resolve()).as_posix() + '"'
    except ValueError:
        shown = _shell_arg(posix(script))
    if ENGINE != "claude" and "--engine" not in extra and "--summary" not in extra:
        extra = ["--engine", ENGINE, *extra]
    return " ".join([_shell_arg(python), shown, *(_shell_arg(a) for a in extra)])


def _git_changes() -> list[str] | None:
    """Paths git sees as changed or untracked, relative to the current directory."""
    prefix = subprocess.run(["git", "rev-parse", "--show-prefix"], capture_output=True, text=True,
                            check=False)
    status = subprocess.run(["git", "status", "--porcelain", "-z", "--untracked-files=all", "--", "."],
                            capture_output=True, check=False)
    if prefix.returncode or status.returncode:
        return None
    root_prefix = prefix.stdout.strip()
    entries = status.stdout.decode("utf-8", errors="replace").split("\0")
    paths, i = [], 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if len(entry) < 4:
            continue
        paths.append(entry[3:])
        if entry[0] in "RC":        # a rename or copy: the next entry is the old path
            paths.append(entries[i])
            i += 1
    return [p[len(root_prefix):] if p.startswith(root_prefix) else p for p in paths]


def git_commit(title: str, phase_paths: set[str] | None = None) -> None:
    """Commit what the phase changed.

    With `phase_paths` (the snapshot diff), files that were already changed or
    untracked before the phase started — your notes, a saved log — stay out of
    the commit and are listed instead. A file you had edited and the phase
    edited too goes in whole.
    """
    # A phase that was already implemented changes nothing: it is marked done,
    # but gets no commit — an empty `feat:` commit would claim work nobody did
    # (ralph.sh behaves the same way).
    changes = _git_changes() if phase_paths is not None else None
    if phase_paths is None or changes is None:
        subprocess.run(["git", "add", "-A"], check=False)
    else:
        ours = sorted(p for p in set(changes) if p in phase_paths)
        left = sorted(p for p in set(changes) if p not in phase_paths)
        for start in range(0, len(ours), 100):
            subprocess.run(["git", "add", "-A", "--", *ours[start:start + 100]], check=False)
        if left:
            log(f"Left out of the commit — changed before this phase started ({len(left)}):")
            for p in left[:10]:
                print(f"    - {p}")
            if len(left) > 10:
                print(f"    ... and {len(left) - 10} more")
    if subprocess.run(["git", "diff", "--cached", "--quiet"], check=False).returncode == 0:
        log("Nothing changed — no commit (the phase was already implemented)")
        return
    subprocess.run(["git", "commit", "-q", "-m", f"feat: {title}"], check=False)
    log("Commit created")


def is_done(phase: Phase) -> bool:
    if not PROGRESS_FILE.is_file():
        return False
    return phase.filename in PROGRESS_FILE.read_text(encoding="utf-8").splitlines()


_PENDING_TASK = re.compile(r"^\s*[-*]\s+\[ \]", re.MULTILINE)


def pending_tasks(phase: Phase) -> int:
    """How many `- [ ]` items the phase text still has (plans mark done work `[x]`)."""
    if not phase.path.is_file():
        return 0
    return len(_PENDING_TASK.findall(phase.path.read_text(encoding="utf-8", errors="replace")))


def _failed_entry(input_file: Path, phase: Phase) -> str:
    return f"{plan_key(input_file)}|{phase.filename}"


def _failed_entries() -> list[str]:
    return FAILED_FILE.read_text(encoding="utf-8").splitlines() if FAILED_FILE.is_file() else []


def failed_before(input_file: Path, phase: Phase) -> bool:
    """Did this phase fail in an earlier run? (gate 3 then verifies it even in auto mode)"""
    return _failed_entry(input_file, phase) in _failed_entries()


def remember_failure(input_file: Path, phase: Phase) -> None:
    if not failed_before(input_file, phase):
        PHASES_DIR.mkdir(parents=True, exist_ok=True)
        with FAILED_FILE.open("a", encoding="utf-8") as fh:
            fh.write(_failed_entry(input_file, phase) + "\n")


def forget_failure(input_file: Path, phase: Phase) -> None:
    entry = _failed_entry(input_file, phase)
    kept = [e for e in _failed_entries() if e != entry]
    if FAILED_FILE.is_file():
        FAILED_FILE.write_text("".join(e + "\n" for e in kept), encoding="utf-8")


def mark_done(phase: Phase) -> None:
    with PROGRESS_FILE.open("a", encoding="utf-8") as fh:
        fh.write(phase.filename + "\n")


# .progress lists finished phase FILE NAMES, one per line — the format ralph.sh
# reads too, so it stays as is. A file name is only unique inside one plan,
# though: "Phase 1: Setup" in the init plan and in a feature's PHASES.md both
# become phase-01-setup.md. So .progress always belongs to exactly one plan,
# named in .progress-plan; switching plans stashes it as `.progress@<key>` and
# brings back the new plan's own stash. The key is the plan's PATH, not its
# hash: ralph itself edits the plan mid-run (cut tasks, re-bets, no-gos), and
# that must not throw away the plan's progress.
def plan_key(input_file: Path) -> str:
    try:
        return Path(os.path.relpath(input_file.resolve(), Path.cwd().resolve())).as_posix()
    except ValueError:   # another drive on Windows
        return input_file.resolve().as_posix()


def _progress_stash(key: str) -> Path:
    return PHASES_DIR / f".progress@{hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]}"


def select_progress(input_file: Path) -> None:
    """Make .progress the progress of `input_file`'s plan."""
    key = plan_key(input_file)
    owner = PROGRESS_PLAN.read_text(encoding="utf-8").strip() if PROGRESS_PLAN.is_file() else None
    if owner == key:
        return
    has_progress = PROGRESS_FILE.is_file() and PROGRESS_FILE.read_text(encoding="utf-8").strip()
    if owner is None:
        if has_progress:
            warn(f"{PROGRESS_FILE} has no record of which plan its phases belong to")
            warn(f"(written before 0.6.4, or by ralph.sh) — assuming {key}.")
            warn(f"If that is wrong, delete {PROGRESS_FILE} and re-run.")
    else:
        if has_progress:
            PROGRESS_FILE.replace(_progress_stash(owner))
            log(f"Progress of {owner} set aside — it comes back when that plan runs again")
        elif PROGRESS_FILE.is_file():
            PROGRESS_FILE.unlink()
        stash = _progress_stash(key)
        if stash.is_file():
            stash.replace(PROGRESS_FILE)
            log(f"Progress of {key} restored")
    PROGRESS_PLAN.write_text(key + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Appetite — Shape Up's fixed time, variable scope. The plan declares a budget;
# three signals say when the work is about to blow through it; the developer,
# never the loop, decides what gives: scope (cut tasks), a no-go, or the budget
# itself (a re-bet that is written down, with its reason).
# ---------------------------------------------------------------------------

_META = re.compile(r"^\s*<!--\s*(appetite|appetite-override|no-go|protected)\s*:\s*(.*?)\s*-->\s*$", re.IGNORECASE)
_KV = re.compile(r'([A-Za-z-]+)=(?:"([^"]*)"|(\S+))')
_TASK = re.compile(r"^\s*[-*]\s+\[([ xX-])\]")
_PENDING_LINE = re.compile(r"^(\s*[-*]\s+)\[ \]")
_DISCOVERED_MARK = re.compile(r"^\s*\**RALPH-DISCOVERED\**\s*:\s*(.+?)\s*$", re.MULTILINE)
# Each item records the plan it was found in (`· plan <path>`, since 0.7.2), so one plan's
# no-gos and open items never leak into another plan sharing .phases/. Items written before
# that carry no plan: they are still asked about, but no longer copied into any plan.
_DISCOVERED_ITEM = re.compile(
    r"^- \[(open|no-go|planned)\] (.+?) — found in (.+?)(?: · plan (\S+))? on (\S+)\s*$"
)


@dataclass
class Appetite:
    phases: int | None = None
    minutes: float | None = None
    history: list[str] | None = None   # the declared line plus every re-bet, in order
    none: bool = False                 # `<!-- appetite: none -->`: no budget, by explicit choice
    cost: float | None = None          # cost cap (0.12.0), in cost_unit
    cost_unit: str = "usd"             # "usd" (API prices) or "tokens" (all tokens, in + out)

    @property
    def declared(self) -> bool:
        return self.phases is not None or self.minutes is not None or self.cost is not None

    def cost_text(self, value: float) -> str:
        return format_cap(value, self.cost_unit)


def format_cap(value: float, unit: str) -> str:
    return f"${value:.2f}" if unit == "usd" else f"{format_tokens(int(value))} tokens"


def parse_cost(text: str, unit: str | None) -> tuple[float, str]:
    """'15', '$15', '2.5M', '800k' -> (value, unit). A k/M suffix means tokens unless a unit says otherwise."""
    m = re.fullmatch(r"\s*\$?\s*([0-9]+(?:\.[0-9]+)?)\s*([kKmM]?)\s*", text)
    if not m:
        raise ValueError(f"not a cost: {text!r} (use e.g. 15, $15, 2.5M or 800k)")
    value = float(m.group(1)) * {"": 1, "k": 1_000, "m": 1_000_000}[m.group(2).lower()]
    if unit is None:
        unit = "tokens" if m.group(2) else "usd"
    if unit == "usd" and m.group(2):
        raise ValueError(f"{text!r} has a k/M suffix, which is for tokens: use --appetite-cost-unit tokens")
    return value, unit


def _read_lines(path: Path) -> tuple[list[str], str]:
    raw = path.read_bytes().decode("utf-8", errors="replace")
    newline = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n").split("\n"), newline


def _write_lines(path: Path, lines: list[str], newline: str) -> None:
    path.write_bytes(newline.join(lines).encode("utf-8"))


def read_appetite(input_file: Path, cli_phases: int | None, cli_minutes: float | None,
                  cli_cost: str | None = None, cli_cost_unit: str | None = None) -> Appetite:
    """The plan's appetite line, updated by each appetite-override in order, then the CLI.

    A cost cap is `cost-usd=15` or `tokens=20M` in the plan, or --appetite-cost
    (with --appetite-cost-unit) for one run.
    """
    appetite = Appetite(history=[])
    if input_file.is_file():
        for line in _read_lines(input_file)[0]:
            meta = _META.match(line)
            if not meta or meta.group(1).lower() not in ("appetite", "appetite-override"):
                continue
            appetite.history.append(f"{meta.group(1).lower()}: {meta.group(2)}")
            if meta.group(2).strip().lower() == "none":
                appetite.none = True
                continue
            for key, quoted, bare in _KV.findall(meta.group(2)):
                value = quoted or bare
                try:
                    if key == "phases":
                        appetite.phases = int(value)
                    elif key == "agent-minutes":
                        appetite.minutes = float(value)
                    elif key == "cost-usd":
                        appetite.cost, appetite.cost_unit = parse_cost(value, "usd")
                    elif key == "tokens":
                        appetite.cost, appetite.cost_unit = parse_cost(value, "tokens")
                except ValueError:
                    warn(f"  ignoring unreadable appetite value {key}={value}")
    if cli_cost is not None:
        appetite.cost, appetite.cost_unit = parse_cost(cli_cost, cli_cost_unit)
        appetite.history.append(f"--appetite-cost {appetite.cost_text(appetite.cost)} (this run only)")
    if cli_phases is not None:
        appetite.phases = cli_phases
        appetite.history.append(f"--appetite-phases {cli_phases} (this run only)")
    if cli_minutes is not None:
        appetite.minutes = cli_minutes
        appetite.history.append(f"--appetite-minutes {cli_minutes:g} (this run only)")
    return appetite


def read_no_gos(input_file: Path) -> list[str]:
    if not input_file.is_file():
        return []
    found = []
    for line in _read_lines(input_file)[0]:
        meta = _META.match(line)
        if meta and meta.group(1).lower() == "no-go":
            found.append(meta.group(2))
    return found


def _insert_meta(input_file: Path, comment: str) -> None:
    """Add a meta comment outside every phase: after the last one, else before Phase 1."""
    lines, newline = _read_lines(input_file)
    first_phase = next((i for i, l in enumerate(lines) if PHASE_HEADING.match(l)), len(lines))
    metas = [i for i, l in enumerate(lines[:first_phase]) if _META.match(l)]
    if metas:
        lines.insert(metas[-1] + 1, comment)
    else:
        lines[first_phase:first_phase] = [comment, ""]
    _write_lines(input_file, lines, newline)


def phase_is_cut(phase: Phase) -> bool:
    """A phase whose every task was cut (`- [-]`) no longer counts against the appetite."""
    if not phase.path.is_file():
        return False
    marks = [m.group(1) for m in map(_TASK.match, phase.path.read_text(encoding="utf-8").splitlines()) if m]
    return bool(marks) and all(mark == "-" for mark in marks)


def active_phases(phases: list[Phase]) -> list[Phase]:
    return [p for p in phases if not phase_is_cut(p)]


def _load_ledger() -> dict:
    if APPETITE_LEDGER.is_file():
        try:
            import json

            return json.loads(APPETITE_LEDGER.read_text(encoding="utf-8"))
        except ValueError:
            warn(f"  {APPETITE_LEDGER} is unreadable — starting a new ledger")
    return {"plans": {}}


def engine_mark() -> tuple[float, Usage]:
    """Where the running totals stand now; pass it to record_engine_time after a session."""
    return ENGINE_SECONDS, ENGINE_USAGE.copy()


def record_engine_time(input_file: Path, phase: Phase, mark: tuple[float, Usage]) -> None:
    """Add the agent time, cost and tokens spent since `mark` to the phase's ledger entry."""
    import json

    seconds = ENGINE_SECONDS - mark[0]
    usage = ENGINE_USAGE.since(mark[1])
    ledger = _load_ledger()
    entry = ledger["plans"].setdefault(input_file.as_posix(), {}).setdefault(
        phase.filename, {"seconds": 0.0, "runs": 0}
    )
    entry["seconds"] = round(entry["seconds"] + seconds, 1)
    entry["runs"] += 1
    if usage.reported:
        if usage.cost_known:
            entry["cost_usd"] = round(entry.get("cost_usd", 0.0) + usage.cost_usd, 6)
        else:
            entry["cost_known"] = False
        tokens = entry.setdefault("tokens", {k: 0 for k in usage.ledger()})
        for key, value in usage.ledger().items():
            tokens[key] = tokens.get(key, 0) + value
    PHASES_DIR.mkdir(parents=True, exist_ok=True)
    APPETITE_LEDGER.write_text(json.dumps(ledger, indent=2), encoding="utf-8")


def entry_usage(entry: dict) -> Usage:
    """A ledger entry's cost and tokens as a Usage (not reported when it has none)."""
    tokens = entry.get("tokens") or {}
    return Usage(float(entry.get("cost_usd", 0.0)), int(tokens.get("input", 0)), int(tokens.get("cache_write", 0)),
                 int(tokens.get("cache_read", 0)), int(tokens.get("output", 0)),
                 "cost_usd" in entry or bool(tokens), entry.get("cost_known", True))


def plan_usage(input_file: Path) -> Usage:
    """Everything the plan's sessions have cost so far, across runs."""
    total = Usage()
    for entry in _load_ledger()["plans"].get(input_file.as_posix(), {}).values():
        total.add(entry_usage(entry))
    return total


def usage_in(usage: Usage, unit: str) -> float:
    """A usage in the cap's unit: dollars, or every token (in, cache and out)."""
    return usage.cost_usd if unit == "usd" else float(usage.total_input + usage.output)


def report_phase_cost(phase_usage: Usage, input_file: Path, appetite: Appetite | None) -> None:
    """After every phase: what it cost and what the plan has cost so far, in dollars and tokens."""
    if not phase_usage.reported:
        return
    log(f"  cost: this phase {phase_usage.short()} · {phase_usage.tokens_text()}")
    total = plan_usage(input_file)
    line = f"  cost: plan so far {total.short()} · {total.tokens_text()}"
    if appetite is not None and appetite.cost is not None:
        spent = usage_in(total, appetite.cost_unit)
        left = appetite.cost - spent
        line += (f" · cap {appetite.cost_text(appetite.cost)}, "
                 + (f"{appetite.cost_text(left)} left" if left >= 0 else f"{appetite.cost_text(-left)} over"))
    log(line)


@dataclass
class BudgetStatus:
    active: int
    pending: int
    spent_min: float
    avg_min: float | None
    projected_min: float | None
    reasons: list[str]
    spent_cost: float = 0.0              # in the cap's unit (0.12.0)
    projected_cost: float | None = None


def budget_status(input_file: Path, all_phases: list[Phase], appetite: Appetite) -> BudgetStatus:
    spent_by_phase = _load_ledger()["plans"].get(input_file.as_posix(), {})
    spent = sum(e["seconds"] for e in spent_by_phase.values()) / 60
    active = active_phases(all_phases)
    pending = [p for p in active if not is_done(p)]
    finished = [
        spent_by_phase[p.filename]["seconds"] / 60
        for p in active
        if is_done(p) and spent_by_phase.get(p.filename, {}).get("seconds", 0) > 0
    ]
    avg = sum(finished) / len(finished) if finished else None
    projected = spent + avg * len(pending) if avg is not None else None

    reasons = []
    if appetite.phases is not None and len(active) > appetite.phases:
        reasons.append(
            f"the plan has {len(active)} active phases, the appetite is {appetite.phases}"
        )
    if appetite.minutes is not None:
        if spent > appetite.minutes:
            reasons.append(f"{spent:.0f} agent-minutes spent, the appetite is {appetite.minutes:g}")
        elif projected is not None and pending and projected > appetite.minutes:
            reasons.append(
                f"projected {projected:.0f} agent-minutes ({spent:.0f} spent + {avg:.1f} per phase "
                f"x {len(pending)} left), the appetite is {appetite.minutes:g}"
            )

    # The cost cap: what the plan has spent, and the same projection as for minutes —
    # the average of the finished phases times the phases left.
    unit = appetite.cost_unit
    spent_cost = sum(usage_in(entry_usage(e), unit) for e in spent_by_phase.values())
    done_costs = [usage_in(entry_usage(spent_by_phase[p.filename]), unit)
                  for p in active if is_done(p) and entry_usage(spent_by_phase.get(p.filename, {})).reported]
    projected_cost = (spent_cost + sum(done_costs) / len(done_costs) * len(pending)) if done_costs else None
    if appetite.cost is not None:
        cap = appetite.cost_text(appetite.cost)
        if spent_cost > appetite.cost:
            reasons.append(f"{appetite.cost_text(spent_cost)} spent, the cost cap is {cap}")
        elif projected_cost is not None and pending and projected_cost > appetite.cost:
            reasons.append(
                f"projected {appetite.cost_text(projected_cost)} ({appetite.cost_text(spent_cost)} spent + "
                f"{appetite.cost_text(sum(done_costs) / len(done_costs))} per phase x {len(pending)} left), "
                f"the cost cap is {cap}"
            )
    return BudgetStatus(len(active), len(pending), spent, avg, projected, reasons, spent_cost, projected_cost)


def print_budget_report(status: BudgetStatus, appetite: Appetite) -> None:
    phases = f"{status.active}/{appetite.phases}" if appetite.phases is not None else f"{status.active}"
    minutes = f"{status.spent_min:.0f}"
    if appetite.minutes is not None:
        minutes += f"/{appetite.minutes:g}"
    if status.projected_min is not None:
        minutes += f" (projected {status.projected_min:.0f})"
    cost = ""
    if appetite.cost is not None:
        cost = f" · cost {appetite.cost_text(status.spent_cost)}/{appetite.cost_text(appetite.cost)}"
        if status.projected_cost is not None:
            cost += f" (projected {appetite.cost_text(status.projected_cost)})"
    log(f"  appetite: phases {phases} · agent-minutes {minutes}{cost} · {status.pending} phase(s) left")


class NoAnswer(Exception):
    """Nobody is there to answer — stdin ended (a background run, a pipe, an IDE task)."""


def _ask(prompt: str) -> str:
    # isatty() is not proof that a person is present: under Git Bash it reports True
    # for a run whose stdin will never deliver a line. End of input means "no one
    # to ask", and the caller falls back to the safe, non-interactive stop.
    try:
        return input(prompt)
    except EOFError:
        print()
        raise NoAnswer


def _interactive(mode: str) -> bool:
    if mode != "ask":
        return False
    return sys.stdin.isatty() or os.environ.get("RALPH_FORCE_INTERACTIVE") == "1"


def _pending_task_lines(input_file: Path, all_phases: list[Phase]) -> list[tuple[int, str, str]]:
    """(line index in the plan, phase title, task text) for every `- [ ]` of a pending phase."""
    pending_titles = {p.title for p in active_phases(all_phases) if not is_done(p)}
    lines, _ = _read_lines(input_file)
    found, current = [], None
    for i, line in enumerate(lines):
        heading = PHASE_HEADING.match(line)
        if heading:
            current = heading.group(1).strip()
            continue
        if current in pending_titles and _PENDING_LINE.match(line):
            text = re.sub(r"^\s*[-*]\s+\[ \]\s*", "", line).replace("**Task:**", "").strip()
            found.append((i, current, text))
    return found


def hammer_scope(input_file: Path, all_phases: list[Phase]) -> bool:
    tasks = _pending_task_lines(input_file, all_phases)
    if not tasks:
        warn("  no pending tasks left to cut")
        return False
    print()
    for n, (_, title, text) in enumerate(tasks, 1):
        print(f"    {n:>3}. [{title.split(':')[0]}] {text[:90]}")
    answer = _ask("  Cut which tasks? (numbers, e.g. 2,5 — empty to go back) ").strip()
    picked = sorted({int(x) for x in re.findall(r"\d+", answer) if 1 <= int(x) <= len(tasks)})
    if not picked:
        return False
    lines, newline = _read_lines(input_file)
    for n in picked:
        index = tasks[n - 1][0]
        lines[index] = _PENDING_LINE.sub(r"\1[-]", lines[index], count=1)
    _write_lines(input_file, lines, newline)
    success(f"  cut {len(picked)} task(s) — marked [-] in {input_file}")
    return True


def rebet(input_file: Path, appetite: Appetite, status: BudgetStatus | None = None) -> bool:
    """Record a new appetite in the plan. Enter keeps a value as it is.

    With a cost cap, only the limits the plan declares are asked (a plan capped
    by cost alone is asked for the cost alone), and the cost prompt shows the
    projection the cap is measured against.
    """
    only_declared = appetite.cost is not None
    new_phases = new_minutes = new_cost = ""
    if appetite.phases is not None or not only_declared:
        new_phases = _ask(f"  New phases appetite [{appetite.phases}]: ").strip()
    if appetite.minutes is not None or not only_declared:
        new_minutes = _ask(f"  New agent-minutes appetite [{appetite.minutes}]: ").strip()
    if appetite.cost is not None:
        hint = ""
        if status is not None:
            hint = f"; spent {appetite.cost_text(status.spent_cost)}"
            if status.projected_cost is not None:
                hint += f", projected {appetite.cost_text(status.projected_cost)}"
        new_cost = _ask(f"  New cost cap [{appetite.cost_text(appetite.cost)}{hint}]: ").strip()
    reason = _ask("  Reason (required — this is the bet you are re-making): ").strip()
    if not reason:
        warn("  a re-bet needs a reason; nothing changed")
        return False
    parts = []
    if new_phases:
        parts.append(f"phases={int(new_phases)}")
    if new_minutes:
        parts.append(f"agent-minutes={float(new_minutes):g}")
    if new_cost:
        try:
            value, unit = parse_cost(new_cost, appetite.cost_unit)
        except ValueError as exc:
            warn(f"  {exc}; nothing changed")
            return False
        parts.append(f"cost-usd={value:g}" if unit == "usd" else f"tokens={int(value)}")
    if not parts:
        warn("  no new value given; nothing changed")
        return False
    reason = reason.replace('"', "'")
    _insert_meta(
        input_file,
        f'<!-- appetite-override: {" ".join(parts)} reason="{reason}" date={datetime.now():%Y-%m-%d} -->',
    )
    success(f"  re-bet recorded in {input_file}")
    return True


def decide_budget(
    input_file: Path, all_phases: list[Phase], appetite: Appetite, status: BudgetStatus, mode: str
) -> str:
    """Returns 'continue', 'recheck' (the plan changed) or 'stop'."""
    print()
    warn("━" * 51)
    warn("  APPETITE: the work is about to blow through the budget")
    for reason in status.reasons:
        warn(f"  - {reason}")
    print_budget_report(status, appetite)
    for entry in appetite.history or []:
        log(f"    {entry}")
    warn("━" * 51)
    if mode == "ignore":
        warn("  --on-budget ignore: continuing anyway")
        return "continue"
    if not _interactive(mode):
        log("  stopping (no terminal to ask, or --on-budget stop). Decide, then re-run:")
        log(f"    hammer the scope — mark tasks '- [-]' in {input_file}")
        log('    re-bet          — add <!-- appetite-override: phases=N agent-minutes=M reason="..." -->')
        if appetite.cost is not None:
            log("                      (a cost cap: cost-usd=D or tokens=T in that line; --appetite-cost")
            log("                      on the command line wins over the plan for one run)")
        log("    or leave it stopped (circuit breaker)")
        return "stop"
    try:
        while True:
            choice = _ask("  [h]ammer scope · [r]e-bet · [s]top (circuit breaker)? ").strip().lower()[:1]
            if choice == "h" and hammer_scope(input_file, all_phases):
                return "recheck"
            if choice == "r" and rebet(input_file, appetite, status):
                return "recheck"
            if choice == "s":
                return "stop"
    except NoAnswer:
        return decide_budget(input_file, all_phases, appetite, status, "stop")


def _load_discovered() -> list[list[str]]:
    if not DISCOVERED_FILE.is_file():
        return []
    items = []
    for line in DISCOVERED_FILE.read_text(encoding="utf-8").splitlines():
        match = _DISCOVERED_ITEM.match(line)
        if match:
            status, text, where, plan, day = match.groups()
            items.append([status, text, where, day, plan or ""])
    return items


def _save_discovered(items: list[list[str]]) -> None:
    header = (
        "# Work discovered outside its phase\n\n"
        "Statuses: [open] needs a decision · [planned] added to the plan (via /init or /plan) · "
        "[no-go] excluded on purpose.\n"
        "ralph stops while any item is [open]. Change the status here, or answer at the prompt.\n\n"
    )
    body = "".join(
        f"- [{s}] {text} — found in {where}{f' · plan {plan}' if plan else ''} on {day}\n"
        for s, text, where, day, plan in items
    )
    PHASES_DIR.mkdir(parents=True, exist_ok=True)
    DISCOVERED_FILE.write_text(header + body, encoding="utf-8")


def collect_discovered(phase: Phase, log_path: Path, input_file: Path) -> int:
    """Record the session's RALPH-DISCOVERED lines, with their plan; returns how many were new."""
    if not log_path.is_file():
        return 0
    items = _load_discovered()
    # A [c]hoose decision appends " → planned: ..." / " → no-go: ..."; compare the original text.
    known = {item[1].split(" → ")[0].lower() for item in items}
    new = 0
    for text in _DISCOVERED_MARK.findall(log_path.read_text(encoding="utf-8", errors="replace")):
        if text.lower() not in known:
            items.append(["open", text, phase.title, f"{datetime.now():%Y-%m-%d}", plan_key(input_file)])
            known.add(text.lower())
            new += 1
    if new:
        _save_discovered(items)
    return new


_RULING_ITEM = re.compile(r"^- (.+) — in .+? · plan (\S+) on \S+\s*$")


def collect_rulings(phase: Phase, rulings: list[str], input_file: Path) -> int:
    """Append the session's RALPH-RULING lines to .phases/rulings.md (0.14.0); returns how many were new.

    A trail, never a gate: the developer reviews them. Each line keeps its phase and plan; a ruling
    repeated by a fix cycle of the same plan is recorded once.
    """
    if not rulings:
        return 0
    key = plan_key(input_file)
    old = RULINGS_FILE.read_text(encoding="utf-8") if RULINGS_FILE.is_file() else ""
    known = {(m.group(1).lower(), m.group(2)) for m in map(_RULING_ITEM.match, old.splitlines()) if m}
    lines = []
    for text in rulings:
        if (text.lower(), key) in known:
            continue
        known.add((text.lower(), key))
        lines.append(f"- {text} — in {phase.title} · plan {key} on {datetime.now():%Y-%m-%d}")
        RUN_RULINGS.append((phase.title, text))
    if lines:
        PHASES_DIR.mkdir(parents=True, exist_ok=True)
        header = "" if old else (
            "# Rulings — where the agent departed from the plan or settled what it left open\n\n"
            "Each line: decision — why — cost if wrong — the phase and plan it came from.\n\n"
        )
        with RULINGS_FILE.open("a", encoding="utf-8") as fh:
            fh.write(header + "".join(line + "\n" for line in lines))
    return len(lines)


def sync_no_gos(input_file: Path) -> None:
    """Every [no-go] this plan recorded becomes a no-go line in it (so its prompts carry it).

    Only this plan's items: another plan's no-gos are not this plan's decisions, and items
    from before 0.7.2 (no plan recorded) are already in the plans that ran when they were made.
    """
    present = {n.lower() for n in read_no_gos(input_file)}
    key = plan_key(input_file)
    for status, text, _, _, plan in _load_discovered():
        if status == "no-go" and plan == key and text.lower() not in present:
            _insert_meta(input_file, f"<!-- no-go: {text} -->")
            present.add(text.lower())


PROPOSE_TEMPLATE = """You are helping a developer decide what to do with work that an implementation
session discovered outside its phase. Do NOT edit any file — read only.

## The discovered item
{item}
(found in {where})

## Context
- {input_file} — the phase plan. Phases already finished (never add work to them):
{done}
- Pending phases (new work may go into one of these):
{pending}
- The specification chain next to the plan (project-description, user-stories,
  database-schema) and CLAUDE.md / AGENTS.md. Read the code where it helps.

## Your task
Propose 2 to 4 distinct, concrete solutions. Each one is either:
- `plan`  — a change to the plan: which pending phase gets which new task (or which
  existing pending task changes), and any ruling the spec needs; or
- `no-go` — excluding the item on purpose, with the reason it is safe to.

Output each solution as ONE standalone line, exactly in this form, best first:
RALPH-OPTION: <plan|no-go> | <one-line summary> | <details: phase, task, ruling, trade-off>
Write nothing else after the options.
"""

APPLY_TEMPLATE = """Update the phase plan so that it covers the decision below. Edit ONLY
{input_file} and, if the decision is a ruling the spec needs, the specification
files next to it (SPEC.md for a feature plan; project-description, user-stories,
database-schema for the init plan). Never edit
application code, tests, or files under .phases/.

## Discovered item
{item}
(found in {where})

## Decision chosen by the developer
{decision}

## Rules
- Never add or change tasks in these finished phases:
{done}
- Put the work in the pending phase the decision names (or, if it names none, the
  earliest pending phase where it fits). Pending phases:
{pending}
- Write it as a `- [ ] **Task:**` item in the same style as its neighbours, with its
  acceptance criteria, named tests and a **Traces:** line.
- Keep every `## Phase N: Title` heading exactly as it is.
- If no pending phase fits, add a new `## Phase N: Title` after the last one.
- Never add, change or remove the `<!-- appetite: ... -->`, `<!-- appetite-override: ... -->`
  or `<!-- no-go: ... -->` lines. The budget belongs to the developer: if the new work
  does not fit it, ralph asks them at its appetite check.
- When done, reply with one line: RALPH-APPLIED: <phase> — <task title>
"""


def restore_meta_lines(input_file: Path, before: bytes) -> bool:
    """Put back the appetite / appetite-override / no-go / protected lines a plan edit changed.

    Those lines are the developer's budget and decisions; a plan-editing session must not
    re-bet on its own. Each original line goes back after the same number of ordinary
    lines it followed. Returns True when anything had to be restored.
    """
    old_lines = before.decode("utf-8", errors="replace").replace("\r\n", "\n").split("\n")
    new_lines, newline = _read_lines(input_file)
    if [l for l in old_lines if _META.match(l)] == [l for l in new_lines if _META.match(l)]:
        return False
    anchored: dict[int, list[str]] = {}   # count of ordinary lines before it -> meta lines
    ordinary = 0
    for line in old_lines:
        if _META.match(line):
            anchored.setdefault(ordinary, []).append(line)
        else:
            ordinary += 1
    body = [l for l in new_lines if not _META.match(l)]
    merged: list[str] = []
    for i, line in enumerate(body):
        merged.extend(anchored.pop(i, []))
        merged.append(line)
    for rest in anchored.values():   # anchors past the new end of the file
        merged.extend(rest)
    _write_lines(input_file, merged, newline)
    return True

_OPTION_LINE = re.compile(r"^\s*\**RALPH-OPTION\**\s*:\s*(plan|no-go)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*$", re.I | re.M)


def _phase_split_by_status() -> tuple[list[str], list[str]]:
    """(finished titles, pending titles), from the manifest and the progress file."""
    done_files = set(PROGRESS_FILE.read_text(encoding="utf-8").splitlines()) if PROGRESS_FILE.is_file() else set()
    done, pending = [], []
    if MANIFEST.is_file():
        for row in MANIFEST.read_text(encoding="utf-8").splitlines():
            filename, _, title = row.partition("|")
            (done if filename in done_files else pending).append(title)
    return done, pending


def _run_claude_text(prompt: str, read_only: bool, timeout: int = 1800) -> str | None:
    """One short session with the selected engine; returns its reply or None on failure."""
    env = os.environ.copy()
    env.pop("CLAUDECODE", None)
    if ENGINE == "codex":
        started = time.time()
        global ENGINE_SECONDS
        try:
            proc = subprocess.run(codex_command("choose" if read_only else "impl"),
                                  input=codex_prompt(prompt, "choose" if read_only else "impl"),
                                  capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  env=env, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as exc:
            warn(f"  Codex session failed: {exc}")
            return None
        finally:
            ENGINE_SECONDS += time.time() - started
        adapter = CodexEvents()
        result = None
        for line in proc.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                for normalized in adapter.translate(event):
                    if normalized.get("type") == "result":
                        result = normalized
                        ENGINE_USAGE.add(Usage.from_event(normalized))
        if proc.returncode or result is None or result.get("is_error"):
            warn(f"  Codex session failed: {proc.stderr[-300:]}")
            return None
        return result.get("result")
    cmd = [shutil.which("claude") or "claude", "-p", "--output-format", "json"]
    if read_only:
        cmd += ["--disallowedTools", "Edit", "Write", "NotebookEdit", "Bash", "PowerShell"]
    else:
        cmd.insert(1, "--dangerously-skip-permissions")
    cmd += session_model_args() + session_mcp_args()
    try:
        proc = subprocess.run(
            cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
            errors="replace", env=env, timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        warn(f"  the Claude session failed: {exc}")
        return None
    if proc.returncode != 0:
        warn(f"  the Claude session exited with {proc.returncode}: {(proc.stdout + proc.stderr)[-300:]}")
        return None
    # JSON output carries the session's cost and tokens (0.7.5); they count in the run's total.
    text, usage = parse_json_reply(proc.stdout)
    ENGINE_USAGE.add(usage)
    return text


def choose_solution(item: list[str], input_file: Path) -> bool:
    """[c]hoose: Claude proposes solutions; the developer picks one, which is applied.

    Returns True when the plan file changed. The item's status is updated in place:
    `planned` only once the plan really changed, `no-go` for a no-go option.
    """
    text, where = item[1], item[2]
    done, pending = _phase_split_by_status()
    fmt = {
        "item": text, "where": where, "input_file": input_file.as_posix(),
        "done": "\n".join(f"  - {t}" for t in done) or "  (none)",
        "pending": "\n".join(f"  - {t}" for t in pending) or "  (none)",
    }
    log("  asking the selected engine for possible solutions (read-only, this can take a minute)...")
    reply = _run_claude_text(PROPOSE_TEMPLATE.format(**fmt), read_only=True)
    options = [(k.lower(), s, d) for k, s, d in _OPTION_LINE.findall(reply or "")]
    if not options:
        warn("  no solutions came back — decide this item another way")
        return False
    print()
    print(f"    {text}")
    for n, (kind, summary, details) in enumerate(options, 1):
        print(f"    {C.YELLOW}{n}. [{kind}] {summary}{C.OFF}")
        print(f"       {details}")
    print("    o. type your own solution")
    while True:
        answer = _ask(f"  Pick 1-{len(options)}, [o]wn, or empty to go back: ").strip().lower()
        if not answer:
            return False
        if answer.startswith("o"):
            own = _ask("  Your solution: ").strip()
            if not own:
                return False
            kind, summary, details = "plan", own, own
            break
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            kind, summary, details = options[int(answer) - 1]
            break
    if kind == "no-go":
        item[0] = "no-go"
        item[1] = f"{text} → no-go: {summary}"
        success("  recorded as a no-go")
        return False
    if _ask(f"  Write this into {input_file} now? (Y/n) ").strip().lower().startswith("n"):
        return False
    before = input_file.read_bytes()
    log("  updating the plan (the agent edits only the plan and spec files)...")
    reply = _run_claude_text(APPLY_TEMPLATE.format(decision=f"{summary}\n{details}", **fmt), read_only=False)
    if restore_meta_lines(input_file, before):
        warn("  the plan edit changed the appetite or no-go lines — restored them; a new budget")
        warn("  is yours to set (re-bet at the appetite check)")
    if input_file.read_bytes() == before:
        warn("  the plan did not change — the item stays open")
        return False
    applied = re.search(r"RALPH-APPLIED\s*:\s*(.+)", reply or "")
    item[0] = "planned"
    item[1] = f"{text} → planned: {applied.group(1).strip() if applied else summary}"
    success(f"  planned — {applied.group(1).strip() if applied else 'plan updated'}; review the diff of {input_file}")
    return True


def decide_discovered(input_file: Path, mode: str) -> str:
    """Returns 'continue', 'recheck' (the plan changed) or 'stop'. Open items always need a decision."""
    items = _load_discovered()
    key = plan_key(input_file)
    # this plan's items, and undecided ones from before plans were recorded; the rest are
    # another plan's to decide, and are saved back untouched
    mine = [item for item in items if item[4] in (key, "")]
    open_items = [item for item in mine if item[0] == "open"]
    if not open_items:
        return "continue"
    print()
    warn("━" * 51)
    warn(f"  DISCOVERED WORK: {len(open_items)} item(s) outside the plan need a decision")
    for _, text, where, _, _ in open_items:
        warn(f"  - {text}  ({where})")
    warn("━" * 51)
    if mode == "ignore":
        warn("  --on-budget ignore: continuing anyway")
        return "continue"
    if not _interactive(mode):
        log(f"  stopping. Decide each item in {DISCOVERED_FILE}: [planned] once it is in the plan")
        log("  (add it via /init or /plan — the phase appetite will tell you if it fits), or [no-go].")
        log("  Or re-run in a terminal and answer [c]hoose to get proposed solutions applied for you.")
        return "stop"
    plan_changed = False
    try:
        for item in open_items:
            while True:
                choice = _ask(
                    f"  '{item[1][:70]}': [n]o-go · [p]lanned · [l]eave open · [c]hoose a solution? "
                ).strip().lower()[:1]
                if choice in ("n", "p", "l"):
                    item[0] = {"n": "no-go", "p": "planned", "l": "open"}[choice]
                    break
                if choice == "c":
                    plan_changed = choose_solution(item, input_file) or plan_changed
                    _save_discovered(items)   # keep a decision even if a later item is interrupted
                    if item[0] != "open":
                        break
    except NoAnswer:
        _save_discovered(items)
        return decide_discovered(input_file, "stop")
    _save_discovered(items)
    sync_no_gos(input_file)
    if any(item[0] == "open" for item in mine):
        log("  items left open — stopping so they can be planned first")
        return "stop"
    return "recheck" if plan_changed else "continue"


# ---------------------------------------------------------------------------
# Gate 3 — an independent verifier session reads the code and rules on every
# task. Gates 0-2 cannot see a task that was skipped while the suite stayed
# green, a session that stopped halfway, or a `[x]` that was never true.
# ---------------------------------------------------------------------------

VERIFY_TEMPLATE = """RALPH-VERIFY — gate 3, independent verification

You are an independent verifier. {access}
Your only job: read the real code and say, for each task listed below, whether it
is implemented.

## Tasks to verify
{task_list}

## What the orchestrator already checked
- Gate 2, the project's test suite run by the orchestrator outside any agent
  session: {gate2}

## Rules
- For each task, check its acceptance criteria against the actual code: files,
  classes, functions, tests, routes, migrations — whatever the task requires.
- Missing code, a TODO or placeholder, or a test the task names that does not
  exist => INCOMPLETE.
- When in doubt, INCOMPLETE — and say exactly what is missing.
- A task already marked [x] in the plan is a claim that it was done earlier:
  verify it like any other.
- A task's `Interfaces:` line is part of it: a signature it Produces that the code
  does not have, or has with other names or types => INCOMPLETE.
- Behaviour you cannot observe by reading (e.g. "the suite passes") is judged
  from the gate 2 result above together with the tests that exist.

## Output — mandatory
You run headless: the session ends with this reply. Your LAST lines must be
exactly one line per task listed above, in order, nothing after them:
TASK <n>: DONE
TASK <n>: INCOMPLETE — <what is missing>
Never end without these lines, and never say you will wait for something.

## Phase being verified
{phase_body}
"""

VERIFY_ACCESS_TEXT = {
    "read-only": "You can only read and search files (Read, Glob, Grep): you\n"
                 "cannot run commands or change anything.",
    "shell": "You may run quick, synchronous commands — grep, a single test\n"
             "(`<the project's python> -m pytest path::test`), `python -c 'import x'`.\n"
             "Never run the full suite, never run anything in the background, and\n"
             "never create, edit or delete a file.",
}

_VERIFY_ITEM = re.compile(r"^\s*[-*]\s+\[[ xX]\]\s+(.+?)\s*$", re.MULTILINE)
_VERDICT = re.compile(
    # [ \t], never \s: \s matches the newline and swallows the next task's line.
    r"^[ \t>*`_\-]*TASK[ \t]+(\d+)[ \t]*:[ \t]*[*`_]*[ \t]*(DONE|INCOMPLETE)\b[*`_]*[ \t]*"
    r"(?:[—–:-]+[ \t]*)?(.*?)[ \t*`_]*$",
    re.IGNORECASE | re.MULTILINE,
)


def verify_titles(phase_text: str) -> list[str]:
    """The tasks gate 3 checks: `- [ ]` and `- [x]` items, in order — never cut `- [-]` ones."""
    return [_clean_title(raw) for raw in _VERIFY_ITEM.findall(phase_text)]


def parse_verdicts(text: str) -> dict[int, tuple[str, str]]:
    """{task number: (DONE|INCOMPLETE, reason)} — the last line for a number wins."""
    return {int(n): (kind.upper(), reason.strip()) for n, kind, reason in _VERDICT.findall(text)}


def build_verify_prompt(phase: Phase, titles: list[str], gate2: str, attempt: int) -> Path:
    prompt_path = PROMPT_DIR / f"{phase.path.stem}.verify-{attempt}.txt"
    prompt_path.write_text(
        VERIFY_TEMPLATE.format(
            access=VERIFY_ACCESS_TEXT[VERIFY_ACCESS],
            task_list="\n".join(f"TASK {n} — {t}" for n, t in enumerate(titles, 1)),
            gate2=gate2,
            phase_body=phase.path.read_text(encoding="utf-8"),
        ),
        encoding="utf-8",
    )
    return prompt_path


def gate3(
    phase: Phase, attempt: int, wrote_code: bool, gate2_ran: bool, gate2: str,
    input_file: Path, engine: str, failed_earlier: bool = False,
) -> tuple[bool, str, bool]:
    """Gate 3. Returns (passed, cause for the fix cycle, gave_up_on_a_usage_limit)."""
    if VERIFY_MODE == "off":
        log("  gate 3 skipped (--no-verify)")
        return True, "", False
    if VERIFY_MODE == "auto" and attempt == 1 and wrote_code and gate2_ran:
        if failed_earlier:
            # A clean-looking attempt is not enough for a phase that already failed:
            # the earlier failure is exactly what gates 0-2 could not see.
            log("  gate 3 runs — this phase failed in an earlier run, so a clean first attempt "
                "is checked too")
        else:
            # The one case gates 0-2 already cover well: a first attempt that wrote
            # code and turned a real suite green. Anything else is checked.
            log("  gate 3 skipped — the first attempt wrote code and the suite is green "
                "(--verify always checks it anyway)")
            return True, "", False
    titles = verify_titles(phase.path.read_text(encoding="utf-8", errors="replace"))
    if not titles:
        warn("  gate 3 skipped — the phase lists no `- [ ]` or `- [x]` task to verify")
        return True, "", False

    prompt_path = build_verify_prompt(phase, titles, gate2, attempt)
    problem = ""
    reply = ""
    verdicts: dict[int, tuple[str, str]] = {}
    # A verifier that crashed or said nothing is retried once: failing the gate
    # for it would spend a whole implementation fix cycle on code that may be fine.
    for run in (1, 2):
        log_path = LOG_DIR / f"{phase.path.stem}.verify-{attempt}{'' if run == 1 else 'b'}.log"
        log(f"  gate 3: independent verifier — {len(titles)} task(s), model {VERIFY_MODEL}, "
            f"{VERIFY_ACCESS}{' (second try)' if run == 2 else ''}")
        engine_before = engine_mark()
        try:
            finished, gave_up = run_engine_through_limits(
                engine, prompt_path, log_path, False, None, role="verify"
            )
        finally:   # verifier time is agent time: it counts against the appetite
            record_engine_time(input_file, phase, engine_before)
        if gave_up:
            return False, "", True
        reply = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
        verdicts = parse_verdicts(reply)
        if finished and verdicts:
            break
        problem = (f"the verifier did not finish ({ENGINE_ERROR})" if not finished
                   else "the verifier gave no `TASK <n>: DONE|INCOMPLETE` lines")
        warn(f"  gate 3: {problem}")
    else:
        fail(f"  gate 3 FAILED — {problem}, twice")
        tail = "\n".join(reply.splitlines()[-30:])
        return False, (
            f"The independent verifier could not confirm this phase: {problem}.\n"
            "Make sure every task is fully implemented and its named tests exist.\n\n"
            f"Last lines of the verifier:\n{tail}"
        ), False

    for n, title in enumerate(titles, 1):
        kind, reason = verdicts.get(n, ("MISSING", "no verdict"))
        if kind == "DONE":
            print(f"    {C.GREEN}✔ TASK {n}: {title}{C.OFF}")
        else:
            print(f"    {C.RED}✘ TASK {n}: {title} — {reason or kind.lower()}{C.OFF}")

    missing = [n for n in range(1, len(titles) + 1) if n not in verdicts]
    incomplete = [n for n, (kind, _) in verdicts.items() if kind == "INCOMPLETE" and n <= len(titles)]
    if missing:
        fail(f"  gate 3 FAILED — the verifier covered {len(titles) - len(missing)} of {len(titles)} tasks")
        return False, (
            f"The independent verifier covered only {len(titles) - len(missing)} of {len(titles)} tasks "
            f"(no verdict for task(s) {', '.join(map(str, missing))}). Make sure each of them is "
            "implemented in a way that can be found in the code."
        ), False
    if incomplete:
        fail(f"  gate 3 FAILED — {len(incomplete)} of {len(titles)} task(s) incomplete")
        lines = "\n".join(
            f"- TASK {n} ({titles[n - 1]}): {verdicts[n][1] or 'incomplete'}" for n in sorted(incomplete)
        )
        return False, (
            "An independent verifier read the code and found these tasks incomplete:\n"
            f"{lines}\n\nFinish them; the tasks it confirmed are done — do not undo them."
        ), False
    success(f"  gate 3 PASSED — {len(titles)}/{len(titles)} tasks confirmed in the code")
    return True, "", False


# ---------------------------------------------------------------------------
# Gate 4 — code review (0.15.0). Gates 2-3 say the phase works and every task is
# there; nothing judged the quality of the change: swallowed errors, tests that
# assert nothing, duplication, over-building. A read-only reviewer session reads a
# diff of the phase's own files and reports findings by severity. Adapted from
# obra/superpowers' task reviewer and receiving-code-review (MIT).
# ---------------------------------------------------------------------------

REVIEW_DIR = PHASES_DIR / "review"
REVIEW_PACKAGE_LIMIT = 300_000   # characters of diff kept in a package; the reviewer reads files for the rest

REVIEW_TEMPLATE = """RALPH-REVIEW — gate 4, code review

You are a senior engineer reviewing one phase of work before it is committed. {access}
The phase already passed the project's test suite and an independent check that
every task is in the code. Your job is different: judge the QUALITY of the change.

## What to read
- The review package, {package}: the files the phase changed and their diff.
  Read the files themselves too wherever the diff is not enough.
- The phase text at the end of this prompt: what was asked.
- The project's conventions: CLAUDE.md and AGENTS.md, if they exist.
{plan_context}{rulings}{earlier}
## What to look for
- Correctness the tests do not cover: edge cases, error paths, wrong conditions,
  off-by-one, resources never closed, state shared by accident.
- Errors swallowed or hidden; fallbacks that mask a failure.
- Tests that assert nothing, only that the code runs, or that mirror the implementation.
- Duplication, dead code, misleading names, code far more complex than the task needs.
- Security: secrets in the code, injection, unsafe deserialisation, paths taken from input.
- Departures from the project's conventions.

## Rules
- Do not trust the agent's comments or report: read the code.
- What the phase text explicitly asks for is not a defect. If you think it is wrong,
  report it as MINOR and write "plan-mandated" in it.
- A ruling above is a decision the agent made on purpose and said so: judge it, but do
  not report it as an unexplained change.
- Severity: CRITICAL = wrong behaviour, data loss or a security hole; IMPORTANT = a
  real defect, or a maintainability problem that will bite soon; MINOR = style,
  naming, small cleanups.
- Every finding names a file and line, what is wrong, and why it matters.
- Never run the full test suite, never start anything in the background, never use
  subagents, and never create, edit or delete a file.

## Output — mandatory
You run headless: the session ends with this reply. End it with one line per finding,
then the verdict line, nothing after it:
REVIEW: CRITICAL|IMPORTANT|MINOR <file>:<line> — <what is wrong> — <why it matters>
REVIEW-VERDICT: APPROVED       (no CRITICAL or IMPORTANT finding)
REVIEW-VERDICT: NEEDS-FIXES    (at least one CRITICAL or IMPORTANT finding)
Never end without the verdict line, and never say you will wait for something.

## Phase under review
{phase_body}
"""

REVIEW_RULINGS = """
## Decisions the agent reported (RALPH-RULING lines)
{items}
"""

REVIEW_EARLIER = """
## Findings of the earlier review — check these first
A fix cycle was asked to fix these, or to explain with a RALPH-RULING why a finding is
wrong. Report again each one that is still there; drop the ones that are fixed or
rightly rebutted.
{items}
"""

REVIEW_FIX_CAUSE = """A code review of this phase (gate 4) found these problems:
{items}

How to handle review findings:
- Verify each finding against the code before changing anything: a reviewer can be wrong.
- If a finding is right, fix it, with a RALPH-FIX line.
- If a finding is wrong, do not change the code for it. Write
  RALPH-RULING: not fixed: <the finding> — <why it is wrong> — <cost if I am wrong>
- Fix only these findings: do not refactor anything else. The phase's tasks are done and
  its suite is green: keep it green.
MINOR findings are not listed here; they go to the developer's report."""

FINAL_REVIEW_TEMPLATE = """RALPH-REVIEW — final review of the whole branch

You are a senior engineer reviewing a whole feature branch before it is merged. {access}
Every phase of the plan {plan} was built, tested, verified and reviewed on its own.
Your job is what no phase review could see: how the pieces fit together.

## What to read
- The review package, {package}: the branch's commits, its diff stat and its diff
  against {base}. Read the files themselves wherever the diff is not enough.
- The plan, {plan}, and the project's conventions (CLAUDE.md, AGENTS.md).

## What to look for
- Inconsistencies between phases: two ways of doing the same thing, names that drifted,
  interfaces one phase produces and another uses differently.
- Duplication across phases; code a later phase made dead.
- Gaps between the plan and the whole: behaviour no phase owns, error paths that cross phases.
- Security and data handling across the feature.

## Rules
- Do not trust comments or commit messages: read the code.
- Severity: CRITICAL = wrong behaviour, data loss or a security hole; IMPORTANT = a
  real defect, or a maintainability problem that will bite soon; MINOR = the rest.
- Never run the full test suite, never start anything in the background, never use
  subagents, and never create, edit or delete a file.
- Declined to judge: when something needs evidence you do not have (load figures, a
  running service, a product decision), do not guess — list it.

## Output — mandatory
End your reply with these lines, nothing after them:
REVIEW: CRITICAL|IMPORTANT|MINOR <file>:<line> — <what is wrong> — <why it matters>
REVIEW-DECLINED: <what you did not judge> — <what evidence it needs>
REVIEW-VERDICT: APPROVED | NEEDS-FIXES
"""

_REVIEW_LINE = re.compile(
    r"^[ \t>*`_\-]*REVIEW[ \t]*:[ \t]*[*`_]*[ \t]*(CRITICAL|IMPORTANT|MINOR)\b[*`_]*[ \t]*(.*?)[ \t*`_]*$",
    re.IGNORECASE | re.MULTILINE,
)
_REVIEW_DECLINED = re.compile(r"^[ \t>*`_\-]*REVIEW-DECLINED[ \t]*:[ \t]*[*`_]*[ \t]*(.+?)[ \t*`_]*$",
                              re.IGNORECASE | re.MULTILINE)
_REVIEW_VERDICT = re.compile(
    r"^[ \t>*`_\-]*REVIEW-VERDICT[ \t]*:[ \t]*[*`_]*[ \t]*(APPROVED|NEEDS-FIXES)\b", re.IGNORECASE | re.MULTILINE
)
BLOCKING = ("CRITICAL", "IMPORTANT")


def parse_review(text: str) -> tuple[list[tuple[str, str]], str | None]:
    """([(severity, finding)], verdict) from a reviewer's reply; each finding once, the last verdict wins."""
    findings: list[tuple[str, str]] = []
    for severity, finding in _REVIEW_LINE.findall(text):
        item = (severity.upper(), finding.strip())
        if item[1] and item not in findings:
            findings.append(item)
    verdicts = _REVIEW_VERDICT.findall(text)
    return findings, (verdicts[-1].upper() if verdicts else None)


def _git_out(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=False).stdout


def _new_file_diff(path: str) -> str:
    """A file git does not know yet, as a diff that adds every line."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return ""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return f"--- /dev/null\n+++ b/{path}\n(binary file, {len(data)} bytes)\n"
    lines = text.splitlines()
    return f"--- /dev/null\n+++ b/{path}\n@@ -0,0 +1,{len(lines)} @@\n" + "".join(f"+{line}\n" for line in lines)


def write_review_package(name: str, title: str, paths: set[str], use_git: bool) -> Path:
    """.phases/review/<name>.diff: the files a phase changed and, with git, their diff (one file to read)."""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(paths)
    out = [f"# Review package — {title}", "", f"## Files the phase changed ({len(files)})", ""]
    out += [f"- {p}" + ("" if Path(p).exists() else " (deleted)") for p in files]
    out.append("")
    if use_git and files:
        tracked = set(_git_out("ls-files", "--", *files).splitlines())
        known = [p for p in files if p in tracked]
        new = [p for p in files if p not in tracked and Path(p).is_file()]
        diff = ""
        if known:
            out += ["## Diff stat", "", "```", _git_out("diff", "--stat", "HEAD", "--", *known).rstrip(), "```", ""]
            diff = _git_out("diff", "-U10", "HEAD", "--", *known)
        diff += "".join(_new_file_diff(p) for p in new)
        if len(diff) > REVIEW_PACKAGE_LIMIT:
            diff = diff[:REVIEW_PACKAGE_LIMIT] + "\n... (diff cut here: read the files listed above for the rest)\n"
        out += ["## Diff (10 lines of context; files new to git are shown whole)", "", "```diff", diff.rstrip(),
                "```", ""]
    else:
        out += ["No git diff: read each file listed above.", ""]
    package = REVIEW_DIR / f"{name}.diff"
    package.write_text("\n".join(out), encoding="utf-8")
    return package


def _run_reviewer(prompt: str, name: str, engine: str, input_file: Path, phase: Phase,
                  label: str) -> tuple[list[tuple[str, str]], str | None, str]:
    """Run one review session (retried once when it gives no verdict). Returns (findings, verdict, reply)."""
    prompt_path = PROMPT_DIR / f"{name}.txt"
    prompt_path.write_text(prompt, encoding="utf-8")
    findings: list[tuple[str, str]] = []
    verdict: str | None = None
    reply = ""
    for run in (1, 2):
        log_path = LOG_DIR / f"{name}{'' if run == 1 else 'b'}.log"
        log(f"  {label}: reviewer — model {REVIEW_MODEL}, {VERIFY_ACCESS}{' (second try)' if run == 2 else ''}")
        engine_before = engine_mark()
        try:
            finished, gave_up = run_engine_through_limits(engine, prompt_path, log_path, False, None, role="review")
        finally:   # review time is agent time: it counts against the appetite and the phase cost
            record_engine_time(input_file, phase, engine_before)
        if gave_up:
            warn(f"  {label} skipped — the usage limit; the phase is not held back by its review")
            return [], None, ""
        reply = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
        findings, verdict = parse_review(reply)
        if finished and verdict:
            break
        warn(f"  {label}: " + (f"the reviewer did not finish ({ENGINE_ERROR})" if not finished
                               else "the reviewer gave no REVIEW-VERDICT line"))
    else:
        warn(f"  {label}: no REVIEW-VERDICT, twice — no review for this phase; it goes on")
    return findings, verdict, reply


def _show_findings(findings: list[tuple[str, str]]) -> None:
    for severity, text in findings:
        color = C.RED if severity == "CRITICAL" else C.YELLOW if severity == "IMPORTANT" else ""
        print(f"    {color}{severity} {text}{C.OFF if color else ''}")


def gate4(
    phase: Phase, attempt: int, paths: set[str], use_git: bool, input_file: Path, engine: str,
    rulings: list[str], earlier: list[tuple[str, str]],
) -> list[tuple[str, str]]:
    """Gate 4. Returns the findings; it never fails a phase by itself (run_phase decides on --review fix)."""
    if REVIEW_MODE == "off":
        return []
    if not paths:
        log("  gate 4 skipped — the phase changed no files, so there is nothing to review")
        return []
    package = write_review_package(phase.path.stem, phase.title, paths, use_git)
    sections = plan_sections(input_file)
    no_gos = read_no_gos(input_file)
    plan_context = "".join(
        REVIEW_PLAN_SECTIONS[key].format(text=text) for key, text in (
            ("constraints", sections.get("constraints", "")),
            ("focus", sections.get("focus", "")),
            ("no_gos", "\n".join(f"- {n}" for n in no_gos)),
        ) if text
    )
    prompt = REVIEW_TEMPLATE.format(
        access=VERIFY_ACCESS_TEXT[VERIFY_ACCESS],
        package=package.as_posix(),
        plan_context=plan_context,
        rulings=REVIEW_RULINGS.format(items="\n".join(f"- {r}" for r in rulings)) if rulings else "",
        earlier=REVIEW_EARLIER.format(items="\n".join(f"- {s} {t}" for s, t in earlier)) if earlier else "",
        phase_body=phase.path.read_text(encoding="utf-8"),
    )
    findings, verdict, _ = _run_reviewer(prompt, f"{phase.path.stem}.review-{attempt}", engine, input_file,
                                         phase, "gate 4")
    if verdict is None and not findings:
        return []
    blocking = [f for f in findings if f[0] in BLOCKING]
    _show_findings(findings)
    if blocking:
        fail(f"  gate 4: NEEDS-FIXES — {len(blocking)} critical/important finding(s)"
             + (f", {len(findings) - len(blocking)} minor" if len(findings) > len(blocking) else ""))
    else:
        success("  gate 4 PASSED — the review found no critical or important problem"
                + (f" ({len(findings)} minor)" if findings else ""))
    return findings


def review_fix_cause(blocking: list[tuple[str, str]]) -> str:
    return REVIEW_FIX_CAUSE.format(items="\n".join(f"- {s} {t}" for s, t in blocking))


_REVIEW_ITEM = re.compile(r"^- (.+) — in .+? · plan (\S+) on \S+\s*$")


def collect_review(title: str, findings: list[tuple[str, str]], input_file: Path) -> None:
    """Keep a phase's open findings: .phases/reviews.md (kept across runs) and this run's final report."""
    if not findings:
        return
    key = plan_key(input_file)
    old = REVIEWS_FILE.read_text(encoding="utf-8") if REVIEWS_FILE.is_file() else ""
    known = {(m.group(1).lower(), m.group(2)) for m in map(_REVIEW_ITEM.match, old.splitlines()) if m}
    lines = []
    for severity, text in findings:
        RUN_REVIEW.append((title, severity, text))
        line = f"{severity} {text}"
        if (line.lower(), key) in known:
            continue
        known.add((line.lower(), key))
        lines.append(f"- {line} — in {title} · plan {key} on {datetime.now():%Y-%m-%d}")
    if lines:
        PHASES_DIR.mkdir(parents=True, exist_ok=True)
        header = "" if old else (
            "# Review findings — gate 4 and the final review\n\n"
            "Each line: severity file:line — what — why — the phase and plan it came from.\n\n"
        )
        with REVIEWS_FILE.open("a", encoding="utf-8") as fh:
            fh.write(header + "".join(line + "\n" for line in lines))


def review_base() -> tuple[str, str] | None:
    """(merge-base commit, branch name) of HEAD with main/master, or None when there is nothing to compare."""
    head = _git_out("rev-parse", "HEAD").strip()
    for candidate in ("main", "master", "origin/main", "origin/master"):
        if subprocess.run(["git", "rev-parse", "--verify", "--quiet", candidate], capture_output=True,
                          check=False).returncode:
            continue
        base = _git_out("merge-base", "HEAD", candidate).strip()
        if base and base != head:
            return base, candidate
    return None


def final_review(input_file: Path, phase: Phase, engine: str) -> None:
    """--final-review: one review of the whole branch against main/master; findings are only reported."""
    found = review_base()
    print()
    if found is None:
        warn("Final review skipped — no commits on this branch beyond main/master to review")
        return
    base, branch = found
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    commits = _git_out("log", "--oneline", "--reverse", f"{base}..HEAD").rstrip()
    diff = _git_out("diff", "-U10", f"{base}..HEAD")
    if len(diff) > REVIEW_PACKAGE_LIMIT:
        diff = diff[:REVIEW_PACKAGE_LIMIT] + "\n... (diff cut here: read the files for the rest)\n"
    package = REVIEW_DIR / "branch.diff"
    package.write_text("\n".join([
        f"# Review package — the branch since {branch} ({base[:10]})", "",
        "## Commits", "", "```", commits, "```", "",
        "## Diff stat", "", "```", _git_out("diff", "--stat", f"{base}..HEAD").rstrip(), "```", "",
        "## Diff (10 lines of context)", "", "```diff", diff.rstrip(), "```", "",
    ]), encoding="utf-8")
    log(f"Final review of the branch since {branch} ({len(commits.splitlines())} commit(s))")
    prompt = FINAL_REVIEW_TEMPLATE.format(access=VERIFY_ACCESS_TEXT[VERIFY_ACCESS], plan=input_file.as_posix(),
                                          package=package.as_posix(), base=branch)
    findings, verdict, reply = _run_reviewer(prompt, "branch.review-final", engine, input_file, phase,
                                             "final review")
    declined = [d.strip() for d in _REVIEW_DECLINED.findall(reply)]
    FINAL_REVIEW_RESULT.extend([("finding", s, t) for s, t in findings] + [("declined", "", d) for d in declined])
    if verdict is None and not findings:
        return
    _show_findings(findings)
    for item in declined:
        print(f"    declined to judge: {item}")
    collect_review("final review", findings, input_file)
    del RUN_REVIEW[len(RUN_REVIEW) - len(findings):]   # the final report lists them in their own section
    if any(s in BLOCKING for s, _ in findings):
        warn(f"Final review: NEEDS-FIXES — {len(findings)} finding(s); nothing is fixed automatically")
    else:
        success("Final review: APPROVED" + (f" ({len(findings)} minor finding(s))" if findings else ""))


def run_phase(
    phase: Phase,
    index: int,
    total: int,
    engine: str,
    input_file: Path,
    dry_run: bool,
    use_git: bool,
    test_cmd: list[str] | None,
    appetite: Appetite | None = None,
) -> bool:
    log_path = LOG_DIR / f"{phase.path.stem}.log"
    started = time.time()
    usage_start = ENGINE_USAGE.copy()

    def spent() -> str:
        """The phase's duration and, when sessions reported it, its cost — every attempt and the verifier."""
        usage = ENGINE_USAGE.since(usage_start)
        text = format_duration(duration)   # set once the attempts are over, before any report
        return f"{text}, {usage.short()}" if usage.reported else text

    print()
    log(f"[{index}/{total}] {phase.title}")

    before = snapshot()
    prompt_path = build_prompt(phase, input_file)
    if not dry_run:
        write_protect_files(phase, input_file)
    tasks = task_titles(phase.path.read_text(encoding="utf-8", errors="replace"))
    ok = False
    gave_up_on_limit = False
    suite_paths: set[str] = set()     # files the test runs wrote, not the agent
    suite_failures: set[str] | None = None   # failing tests of the last accepted gate 2 (baseline)
    agent_changed: set[str] = set()   # files the agent's sessions changed
    failed_earlier = failed_before(input_file, phase)
    # One line per failed attempt — where it failed, its RALPH-FIX and RALPH-RULING lines —
    # handed to every later fix cycle, so a fresh session does not retry what already failed (0.14.0).
    history: list[str] = []
    fixes: list[str] = []
    rulings: list[str] = []
    all_rulings: list[str] = []          # every attempt's, for the reviewer (0.15.0)
    review_asked: list[tuple[str, str]] = []   # the findings a --review fix cycle was given (once per phase)
    review_findings: list[tuple[str, str]] = []

    def failed_at(where: str) -> None:
        note = f"Attempt {attempt}: failed at {where}"
        if fixes:
            note += "; its fixes: " + "; ".join(fixes)
        if rulings:
            note += "; its rulings: " + "; ".join(rulings)
        history.append(note)

    last = MAX_RETRIES + 1
    for attempt in range(1, last + 1):
        model = FIX_MODEL if (attempt == last and attempt > 1 and FIX_MODEL) else None
        if attempt > 1:
            warn(f"Attempt {attempt}/{last}..." + (f" (model {model})" if model else ""))

        # Gate 0 — did the engine actually finish? Usage limits are slept through
        # inside run_engine_through_limits and never reach this point as failures.
        engine_before = engine_mark()
        try:
            engine_ok, gave_up_on_limit = run_engine_through_limits(
                engine, prompt_path, log_path, dry_run, tasks, model=model
            )
        except KeyboardInterrupt:
            if not dry_run:   # the time was spent: the appetite ledger keeps it
                record_engine_time(input_file, phase, engine_before)
            raise
        # Read now: the gate-3 verifier session runs the engine again.
        fixes, rulings = list(LAST_FIXES), list(LAST_RULINGS)
        all_rulings += [r for r in rulings if r not in all_rulings]
        if not dry_run:
            # Every attempt counts, fix cycles included — that is what was spent.
            record_engine_time(input_file, phase, engine_before)
            collect_discovered(phase, log_path, input_file)
            collect_rulings(phase, rulings, input_file)
        if gave_up_on_limit:
            break
        if not engine_ok:
            fail(f"  gate 0 FAILED — {ENGINE_ERROR or 'the engine returned an error'}")
            cause = f"The previous session did not finish: {ENGINE_ERROR or 'the engine returned an error'}."
            if log_path.is_file():
                cause += "\n\n" + "\n".join(
                    log_path.read_text(encoding="utf-8").splitlines()[-30:]
                )
            failed_at(f"gate 0 — the session did not finish ({ENGINE_ERROR or 'engine error'})")
            if attempt <= MAX_RETRIES:
                prompt_path = build_retry_prompt(phase, input_file, cause, history)
            continue

        if dry_run:
            ok = True
            break

        # Gate 1 — did it write anything? A signal, not a verdict: a phase that
        # was already implemented correctly writes nothing, and that's fine.
        # It earns its keep by explaining *why* a later gate failed — and, after the
        # loop, by refusing a no-op phase that still has pending `- [ ]` tasks.
        engine_state = snapshot()
        agent_changed = changed_paths(before, engine_state) - suite_paths
        wrote_code = bool(agent_changed)

        # Gate 2 — the suite, run by us rather than by the agent.
        #
        # Re-detect here rather than trusting what startup found. On a greenfield
        # build there is no tests/ directory until the first phase creates one, so
        # a single detection at startup would leave gate 2 off for the entire run —
        # exactly the build where it matters most.
        if test_cmd is None:
            test_cmd = detect_test_cmd()
            if test_cmd:
                log(f"  gate 2 now available: {' '.join(test_cmd)}")
                problem = runner_problem(test_cmd)
                if problem:
                    # The phase created the tests but not the runner: let the fix
                    # cycle install it — that is part of the phase's work.
                    warn(f"  gate 2: {problem}")

        if test_cmd is None:
            warn("  gate 2 skipped — still no test command; gate 3 is the only check left")
            gate2 = "not run — the project has no test command yet, so you are the only check of this phase"
        else:
            log(f"  gate 2: running {' '.join(test_cmd)}")
            passed, tail = run_tests(test_cmd)
            # Whatever the suite itself wrote (.coverage, a sqlite file, caches) is
            # not work the agent did: remember it so the no-op guard ignores it.
            suite_paths |= changed_paths(engine_state, snapshot())
            failing = set() if passed else failing_tests(LAST_TEST_OUTPUT)
            pre_existing: set[str] = set()
            if not passed and BASELINE and failing is not None and failing <= BASELINE:
                # Red only on tests that already failed before this run: not this phase's doing.
                passed, pre_existing = True, failing
            if not passed:
                new = (failing - (BASELINE or set())) if failing is not None else None
                fail("  gate 2 FAILED — the suite is red" + (f": {len(new)} new failure(s)" if new else ""))
                if new and BASELINE:
                    _show_tests(new)
                if attempt <= MAX_RETRIES:
                    cause = (
                        "The project's test suite fails after your changes.\n\n"
                        f"Command run (by the orchestrator, not inside your session):\n"
                        f"    {' '.join(test_cmd)}\n\n"
                        "Output:\n```\n" + tail + "\n```"
                    )
                    if new and BASELINE:
                        cause += (
                            "\n\nThese tests fail now and did not fail before this phase — fix them:\n"
                            + "\n".join(f"- {t}" for t in sorted(new))
                            + "\n\nThese already failed before this phase started. They are not part of it: "
                            "leave them as they are, and do not edit them to make the suite pass:\n"
                            + "\n".join(f"- {t}" for t in sorted(BASELINE))
                        )
                    if not wrote_code:
                        cause += (
                            "\n\nNote: your session wrote no files at all. If you believed this "
                            "phase was already implemented, that belief is wrong — the suite is red."
                        )
                failed_at("gate 2 — the suite is red" + (f" ({len(new)} new failure(s))" if new else ""))
                if attempt <= MAX_RETRIES:
                    prompt_path = build_retry_prompt(phase, input_file, cause, history)
                continue
            summary, _ = summarize_tests(tail)
            fixed = (BASELINE - pre_existing) if BASELINE else set()
            suite_failures = pre_existing
            if pre_existing:
                warn(f"  gate 2 PASSED — red only on {len(pre_existing)} test(s) that already failed before "
                     "this run (baseline); no new failures")
                gate2 = (f"passed — `{' '.join(test_cmd)}` fails only on {len(pre_existing)} test(s) that already "
                         f"failed before this phase ({summary}); they are not part of it")
            else:
                success("  gate 2 PASSED — suite is green")
                gate2 = f"green — `{' '.join(test_cmd)}` passed" + (f" ({summary})" if summary != "finished" else "")
            if fixed:
                success(f"  gate 2: {len(fixed)} test(s) that failed before this run now pass")

        # Gate 2b — every test the plan names exists (0.9.0). A green suite cannot show
        # that a named test was never written.
        names_ok, cause = check_named_tests(phase, log_path)
        if not names_ok:
            failed_at("gate 2b — tests the phase names are missing")
            if attempt <= MAX_RETRIES:
                prompt_path = build_retry_prompt(phase, input_file, cause, history)
            continue

        # Gate 3 — an independent verifier reads the code, task by task.
        passed3, cause, gave_up_on_limit = gate3(
            phase, attempt, wrote_code, test_cmd is not None, gate2, input_file, engine, failed_earlier
        )
        if gave_up_on_limit:
            break
        if passed3:
            # Gate 4 — a code review of the phase's diff (0.15.0). Never fails a phase by itself:
            # --review fix spends one fix cycle on its critical and important findings.
            review_findings = gate4(phase, attempt, agent_changed, use_git, input_file, engine,
                                    all_rulings, review_asked)
            blocking = [f for f in review_findings if f[0] in BLOCKING]
            if REVIEW_MODE == "fix" and blocking and not review_asked and attempt <= MAX_RETRIES:
                review_asked = blocking
                failed_at(f"gate 4 — the review found {len(blocking)} critical/important finding(s)")
                prompt_path = build_retry_prompt(phase, input_file, review_fix_cause(blocking), history)
                continue
            if blocking:
                warn(f"  gate 4: {len(blocking)} finding(s) left open — "
                     + ("--review warn reports them; the phase is accepted" if REVIEW_MODE == "warn"
                        else "listed in the final report; the review asks for one fix cycle only"))
            ok = True
            break
        failed_at("gate 3 — the verifier found tasks incomplete")
        if attempt <= MAX_RETRIES:
            prompt_path = build_retry_prompt(phase, input_file, cause, history)

    duration = int(time.time() - started)

    if ok and not dry_run:
        # An untouched suite is green, so gates 0 and 2 both pass when the agent
        # did nothing at all — typically because it stopped to ask a question.
        # Without an independent verifier (ralph.sh's gate 3) that would be
        # recorded as done. A phase that is genuinely already implemented has its
        # tasks marked [x] in the plan, so it still completes with no changes.
        pending = pending_tasks(phase)
        if pending and not agent_changed:
            fail(
                f"{phase.title} — NOT MARKED DONE: no files changed, "
                f"but the phase still has {pending} pending [ ] task(s)"
            )
            if log_path.is_file():
                log("  the agent's reply ended with:")
                for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-15:]:
                    print(f"    | {line}")
            log("  if it asked a question, answer it in the spec or CLAUDE.md and re-run the phase;")
            log("  if the tasks really are implemented, mark them [x] in the plan and re-run")
            remember_failure(input_file, phase)
            return False

    if ok:
        success(f"{phase.title} — COMPLETE ({spent()})")
        report_phase_cost(ENGINE_USAGE.since(usage_start), input_file, appetite)
        if dry_run:
            # A dry run implements nothing, so recording progress would make the
            # real run skip every phase — the opposite of what "dry" should mean.
            return True
        after = snapshot()
        report_changes(before, after)
        scope_check(phase, input_file, changed_paths(before, after) - suite_paths, log_path)
        report_protect_blocks(log_path)
        collect_review(phase.title, review_findings, input_file)
        if use_git:
            git_commit(phase.title, changed_paths(before, after))
        mark_done(phase)
        forget_failure(input_file, phase)
        if suite_failures is not None and BASELINE is not None:
            # The accepted state is the next phase's baseline: tests it fixed drop out of it.
            BASELINE.clear()
            BASELINE.update(suite_failures)
            save_baseline(test_cmd, use_git)
        return True

    if gave_up_on_limit:
        fail(f"{phase.title} — STOPPED by the usage limit ({spent()}); re-run it later")
    else:
        fail(f"{phase.title} — FAILED after {MAX_RETRIES + 1} attempts ({spent()})")
        if not dry_run:
            remember_failure(input_file, phase)
    fail(f"Log: {log_path}")
    report_phase_cost(ENGINE_USAGE.since(usage_start), input_file, appetite)
    # A failed phase usually still leaves partial edits behind — say what they
    # were, since without git there is nothing else to tell you.
    if not dry_run:
        after = snapshot()
        report_changes(before, after)
        scope_check(phase, input_file, changed_paths(before, after) - suite_paths, log_path)
        report_protect_blocks(log_path)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Feed a phase plan to Claude Code or Codex, one phase at a time.")
    parser.add_argument("--input", help="phase plan to run (default: first of .spec/init/, .spec/, docs/)")
    parser.add_argument("--test-cmd", help="gate 2 test command (default: auto-detected)")
    parser.add_argument("--engine", default=os.environ.get("RALPH_ENGINE", "claude"), choices=["claude", "codex"], help="implementation engine")
    parser.add_argument("--dry-run", action="store_true", help="split and build prompts without invoking the engine")
    parser.add_argument("--only", help="run just this phase number (e.g. --only 3)")
    parser.add_argument("--step", action="store_true", help="run the next pending phase, then stop")
    parser.add_argument("--no-git", action="store_true", help="never run a git command (no commits)")
    parser.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    parser.add_argument(
        "--no-limit-wait", action="store_true",
        help="on a usage limit, stop at once instead of sleeping until the reset",
    )
    parser.add_argument("--appetite-phases", type=int, help="phase budget for this run (overrides the plan)")
    parser.add_argument(
        "--appetite-minutes", type=float, help="agent-minutes budget for this run (overrides the plan)"
    )
    parser.add_argument(
        "--appetite-cost", metavar="CAP",
        help="cost cap for this run (overrides the plan's cost-usd= / tokens=): e.g. 15 or $15 in dollars "
             "at API prices, 20M or 800k tokens. Checked before each phase, with the projection; absent = no cap",
    )
    parser.add_argument(
        "--appetite-cost-unit", choices=["usd", "tokens"],
        help="unit of --appetite-cost: usd (default; a k/M suffix means tokens) or tokens (in + cache + out)",
    )
    parser.add_argument(
        "--on-budget", choices=["ask", "stop", "ignore"], default="ask",
        help="when the appetite is exceeded or work is discovered: ask (default; stops "
        "without a terminal), stop, or ignore. --yes never answers this question",
    )
    parser.add_argument(
        "--progress", choices=["tasks", "tools", "off"], default="tasks",
        help="live progress while a phase runs: tasks (default: each task and test run), "
        "tools (also every edit and command), or off",
    )
    parser.add_argument(
        "--engine-timeout", type=float, metavar="MINUTES",
        help="kill a session that runs longer than this and fail the attempt "
        "(default: 120, or RALPH_ENGINE_TIMEOUT in seconds)",
    )
    parser.add_argument(
        "--verify", choices=["always", "auto", "off"],
        help="gate 3, the independent verifier session: always, auto (default: skips only a first "
        "attempt that wrote code and passed a real suite), or off. Env: RALPH_VERIFY",
    )
    parser.add_argument("--no-verify", action="store_true", help="same as --verify off")
    parser.add_argument("--verify-model", help="verifier model (Claude: sonnet; Codex: CLI default). Env: RALPH_VERIFY_MODEL")
    parser.add_argument(
        "--model",
        help="model of the implementation sessions, fix cycles and [c]hoose sessions, e.g. opus, "
        "sonnet or a full model id (default: Claude Code's own default). Env: RALPH_MODEL",
    )
    parser.add_argument(
        "--fix-model",
        help="model of the LAST attempt of a phase (its second fix cycle), e.g. opus; the earlier "
        "attempts keep --model (default: same as --model). Env: RALPH_FIX_MODEL",
    )
    parser.add_argument(
        "--allow-main", action="store_true",
        help="commit phases even on main/master (by default ralph stops there before phase 1). "
        "Env: RALPH_ALLOW_MAIN=1",
    )
    parser.add_argument(
        "--review", choices=["warn", "fix", "off"],
        help="gate 4, a code review of each phase's diff: warn (default: report the findings, never fail a "
        "phase), fix (critical/important findings go to one fix cycle, then one re-review) or off. "
        "Env: RALPH_REVIEW",
    )
    parser.add_argument("--review-model", help="reviewer model (Claude: sonnet; Codex: CLI default). Env: RALPH_REVIEW_MODEL")
    parser.add_argument(
        "--final-review", action="store_true",
        help="once the plan's last phase is done, review the whole branch against main/master (needs git); "
        "findings are only reported. Env: RALPH_FINAL_REVIEW=1",
    )
    parser.add_argument(
        "--verify-access", choices=["read-only", "shell"],
        help="what the verifier may use: shell (default: Read, Glob, Grep and a pre-approved "
        "shell for quick checks such as one test; not enforced read-only) or read-only (only "
        "Read, Glob, Grep — it cannot change anything). Env: RALPH_VERIFY_ACCESS",
    )
    parser.add_argument(
        "--scope-check", choices=["warn", "deny", "off"],
        help="after each phase, warn about changed files that are protected or outside the "
        "areas the phase names: warn (default), deny (also block Edit/Write of protected files "
        "while the implementation sessions run, through a PreToolUse hook) or off. "
        "Env: RALPH_SCOPE_CHECK",
    )
    parser.add_argument(
        "--strict-mcp", action="store_true",
        help="implementation and [c]hoose sessions load no MCP servers (--strict-mcp-config), or "
        "only those of --mcp-config. Off by default: they load every server you configured. "
        "Env: RALPH_STRICT_MCP=1",
    )
    parser.add_argument(
        "--mcp-config", action="append", default=[], metavar="FILE",
        help="with --strict-mcp (implies it): MCP servers the sessions may load, from this JSON "
        "file (e.g. the project's .mcp.json). Repeatable",
    )
    parser.add_argument(
        "--baseline", choices=["auto", "off"],
        help="gate 2 baseline: before phase 1, record the tests that already fail; a phase then fails only on "
        "new failures (auto, default) — or off (any red suite fails a phase). Env: RALPH_BASELINE",
    )
    parser.add_argument(
        "--test-names", choices=["fix", "warn", "off"],
        help="gate 2b, after the suite: every test the phase names must exist. fix (default: a "
        "missing test starts a fix cycle that lists it), warn (report it, go on) or off. "
        "Env: RALPH_TEST_NAMES",
    )
    parser.add_argument(
        "--summary", nargs="?", const="", metavar="N",
        help="summarize the sessions of the latest run from .phases/logs/*.jsonl (every phase, or "
        "just phase N), print it, write .phases/summary.md, and exit. Runs no session",
    )
    args = parser.parse_args()
    if args.summary is not None:
        return print_summary(args.summary or None)
    if args.appetite_cost is not None:
        try:
            parse_cost(args.appetite_cost, args.appetite_cost_unit)
        except ValueError as exc:
            parser.error(f"--appetite-cost: {exc}")
    elif args.appetite_cost_unit is not None:
        parser.error("--appetite-cost-unit needs --appetite-cost")

    global NO_LIMIT_WAIT, PROGRESS, ENGINE_TIMEOUT, VERIFY_MODE, VERIFY_MODEL, VERIFY_ACCESS, SCOPE_CHECK
    global ENGINE
    ENGINE = args.engine
    SCOPE_CHECK = args.scope_check or SCOPE_CHECK
    global TEST_NAMES, BASELINE_MODE
    TEST_NAMES = args.test_names or TEST_NAMES
    BASELINE_MODE = args.baseline or BASELINE_MODE
    if BASELINE_MODE not in ("auto", "off"):
        fail(f"Invalid RALPH_BASELINE: '{BASELINE_MODE}' — use auto or off.")
        return 1
    if TEST_NAMES not in ("fix", "warn", "off"):
        fail(f"Invalid RALPH_TEST_NAMES: '{TEST_NAMES}' — use fix, warn or off.")
        return 1
    global STRICT_MCP, MCP_CONFIGS
    STRICT_MCP = STRICT_MCP or args.strict_mcp or bool(args.mcp_config)
    MCP_CONFIGS = list(args.mcp_config)
    missing = [c for c in MCP_CONFIGS if not Path(c).is_file()]
    if missing:
        fail(f"--mcp-config: no such file: {', '.join(missing)}")
        return 1
    if SCOPE_CHECK not in ("warn", "deny", "off"):
        fail(f"Invalid RALPH_SCOPE_CHECK: '{SCOPE_CHECK}' — use warn, deny or off.")
        return 1
    VERIFY_MODE = "off" if args.no_verify else (args.verify or VERIFY_MODE)
    VERIFY_MODEL = args.verify_model or (os.environ.get("RALPH_VERIFY_MODEL", "").strip() if ENGINE == "codex" else VERIFY_MODEL)
    global MODEL, FIX_MODEL, ALLOW_MAIN
    MODEL = (args.model or MODEL).strip()
    FIX_MODEL = (args.fix_model or FIX_MODEL).strip()
    ALLOW_MAIN = ALLOW_MAIN or args.allow_main
    global REVIEW_MODE, REVIEW_MODEL, FINAL_REVIEW
    REVIEW_MODE = args.review or REVIEW_MODE
    REVIEW_MODEL = (args.review_model or (os.environ.get("RALPH_REVIEW_MODEL", "") if ENGINE == "codex" else REVIEW_MODEL)).strip()
    FINAL_REVIEW = FINAL_REVIEW or args.final_review
    if REVIEW_MODE not in ("warn", "fix", "off"):
        fail(f"Invalid RALPH_REVIEW: '{REVIEW_MODE}' — use warn, fix or off.")
        return 1
    VERIFY_ACCESS = args.verify_access or VERIFY_ACCESS
    if VERIFY_MODE not in ("always", "auto", "off"):
        fail(f"Invalid RALPH_VERIFY: '{VERIFY_MODE}' — use always, auto or off.")
        return 1
    if VERIFY_ACCESS not in VERIFY_ACCESS_TEXT:
        fail(f"Invalid RALPH_VERIFY_ACCESS: '{VERIFY_ACCESS}' — use read-only or shell.")
        return 1
    if args.engine_timeout:
        ENGINE_TIMEOUT = args.engine_timeout * 60
    NO_LIMIT_WAIT = NO_LIMIT_WAIT or args.no_limit_wait
    PROGRESS = args.progress

    if args.input:
        input_file = Path(args.input)
    else:
        input_file = next((p for p in DEFAULT_INPUTS if p.is_file()), DEFAULT_INPUTS[0])
        if input_file.is_file():
            log(f"Using phase plan: {input_file}")

    if args.engine not in ("claude", "codex"):
        parser.error("RALPH_ENGINE must be claude or codex")
    if ENGINE == "codex":
        if STRICT_MCP or MCP_CONFIGS:
            parser.error("Codex does not support Ralph's Claude-specific --strict-mcp / --mcp-config flags")
        if SCOPE_CHECK == "deny":
            parser.error("Codex does not support Ralph's Claude-specific --scope-check deny; use warn")
        initial = read_appetite(input_file, args.appetite_phases, args.appetite_minutes,
                                args.appetite_cost, args.appetite_cost_unit)
        if initial.cost is not None and initial.cost_unit == "usd":
            parser.error("Codex reports tokens, not dollar cost; use --appetite-cost 20M or a tokens= cap")
        warn("Codex reviewers use a read-only filesystem sandbox. For independent review, disable any trusted project/system MCP servers before running Ralph.")
    use_git = preflight(args.engine, input_file, args.dry_run, args.no_git)
    fix_model = f" · {FIX_MODEL} (last fix attempt)" if FIX_MODEL else ""
    reviewer = f" · {REVIEW_MODEL or 'CLI default'} (gate 4 reviewer)" if REVIEW_MODE != "off" or FINAL_REVIEW else ""
    log(f"Model: {MODEL or ('Claude Code default' if ENGINE == 'claude' else 'Codex CLI default')} (implementation){fix_model} · {VERIFY_MODEL or 'CLI default'} (gate 3 verifier)"
        f"{reviewer}")
    log({"warn": "Review: gate 4: warn — each phase's diff is reviewed; findings are reported, never fail a phase",
         "fix": "Review: gate 4: fix — critical/important findings go to one fix cycle, then one re-review",
         "off": "Review: gate 4: off — no code review"}[REVIEW_MODE])
    if FINAL_REVIEW and not use_git:
        warn("--final-review needs git: the branch cannot be reviewed without it — skipped")
    log(describe_mcp())
    if SCOPE_CHECK == "deny":
        log("Scope check: deny — Edit/Write of protected files is blocked while implementation "
            "sessions run (shell commands are not checked)")

    # Gate 2's command, resolved once for the whole run.
    if args.test_cmd:
        test_cmd = parse_cmd(args.test_cmd)
    elif args.dry_run:
        test_cmd = None
    else:
        test_cmd = detect_test_cmd()
        if test_cmd:
            log(f"Gate 2 test command: {' '.join(test_cmd)}")
            # Same preflight as ralph.sh: a runner missing from the environment
            # makes every gate 2 fail and burns every fix cycle for nothing.
            problem = runner_problem(test_cmd)
            if problem:
                fail(f"Gate 2 cannot run: {problem}.")
                fail(f"Install the project's dependencies first (e.g. {test_cmd[0]} -m pip install pytest),")
                fail("or pass --test-cmd '<cmd>' to use another command.")
                return 1
        else:
            # Normal on a greenfield build — nothing exists yet. Each phase
            # re-detects, so gate 2 switches itself on once tests/ appears.
            log("No test command yet (no tests/ or pytest config) — gate 2 will")
            log("re-check before each phase and switch on as soon as one exists.")
            log("Pass --test-cmd '<cmd>' to pin it explicitly.")
    all_phases = split_phases(input_file)
    select_progress(input_file)
    phases = all_phases

    sync_no_gos(input_file)
    appetite = read_appetite(input_file, args.appetite_phases, args.appetite_minutes,
                                     args.appetite_cost, args.appetite_cost_unit)
    if appetite.declared:
        print_budget_report(budget_status(input_file, all_phases, appetite), appetite)
    elif appetite.none:
        log("Appetite: none — no budget, as the plan chose; ralph runs without a limit.")
    else:
        log("No appetite declared — add <!-- appetite: phases=N agent-minutes=M --> to the plan")
        log("(optionally cost-usd=D or tokens=T, or pass --appetite-cost, to cap the cost)")
        log("to have ralph stop and ask before the work outgrows its budget, or")
        log("<!-- appetite: none --> to record that this plan runs without one.")

    if args.only:
        wanted = re.compile(rf"^Phase\s+{re.escape(args.only)}\b")
        phases = [p for p in phases if wanted.match(p.title)]
        if not phases:
            fail(f"No phase matching '{args.only}'")
            return 1

    if args.step:
        pending = [p for p in phases if not is_done(p) and not phase_is_cut(p)]
        if not pending:
            success("All phases already complete — nothing to step through.")
            return 0
        phases = pending[:1]
        log(f"Step mode: running one phase, then stopping ({len(pending) - 1} would remain)")

    print()
    log(f"{len(phases)} phases to implement")
    print()
    for i, phase in enumerate(phases, 1):
        if is_done(phase):
            print(f"  {C.GREEN}[{i}] {phase.title} (already complete){C.OFF}")
        else:
            print(f"  {C.YELLOW}[{i}] {phase.title}{C.OFF}")

    if not args.yes:
        print()
        if input("Start implementation? (Y/n) ").strip().lower().startswith("n"):
            return 0

    start = time.time()
    log(f"Start: {datetime.now():%d/%m/%Y %H:%M:%S}")
    if not args.dry_run and any(not is_done(p) and not phase_is_cut(p) for p in phases):
        take_baseline(test_cmd, use_git)

    completed: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []
    budget_stopped = False

    def appetite_gate() -> bool:
        """True to go on. Re-checks after every change the developer makes to the plan."""
        nonlocal all_phases, appetite
        if args.dry_run:
            return True
        discovered = decide_discovered(input_file, args.on_budget)
        if discovered == "stop":
            return False
        if discovered == "recheck":
            # A chosen solution added a task to the plan: re-split so the phase files
            # (same names) carry it into the next prompt.
            all_phases = split_phases(input_file, keep_logs=True)
            appetite = read_appetite(input_file, args.appetite_phases, args.appetite_minutes,
                                     args.appetite_cost, args.appetite_cost_unit)
        while appetite.declared:
            if appetite.cost is not None and appetite.cost_unit == "usd" and (ENGINE == "codex" or not plan_usage(input_file).cost_known):
                warn("USD cost is unavailable for this plan; change the cap to tokens before resuming.")
                return False
            status = budget_status(input_file, all_phases, appetite)
            if not status.reasons:
                return True
            in_plan = read_appetite(input_file, None, None)
            decision = decide_budget(input_file, all_phases, appetite, status, args.on_budget)
            if decision == "continue":
                return True
            if decision == "stop":
                return False
            # 'recheck': the plan file changed (tasks cut or a re-bet) — re-split and re-read.
            # A value just re-bet in the plan replaces the --appetite-* option for that
            # limit for the rest of the run; otherwise the option would win again and the
            # same question would come back.
            rebet_now = read_appetite(input_file, None, None)
            for changed, option, names in (
                ((rebet_now.cost, rebet_now.cost_unit) != (in_plan.cost, in_plan.cost_unit),
                 "--appetite-cost", ("appetite_cost", "appetite_cost_unit")),
                (rebet_now.minutes != in_plan.minutes, "--appetite-minutes", ("appetite_minutes",)),
                (rebet_now.phases != in_plan.phases, "--appetite-phases", ("appetite_phases",)),
            ):
                if changed and getattr(args, names[0]) is not None:
                    for name in names:
                        setattr(args, name, None)
                    log(f"  the re-bet replaces {option} for the rest of this run")
            all_phases = split_phases(input_file, keep_logs=True)
            appetite = read_appetite(input_file, args.appetite_phases, args.appetite_minutes,
                                     args.appetite_cost, args.appetite_cost_unit)
        return True

    last_run: Phase | None = None
    for i, phase in enumerate(phases, 1):
        if is_done(phase):
            log(f"Skipping {phase.title} (already complete)")
            skipped.append(phase.title)
            continue

        if not appetite_gate():
            budget_stopped = True
            break
        if phase_is_cut(phase):
            log(f"Skipping {phase.title} (every task cut from scope)")
            skipped.append(phase.title)
            continue

        last_run = phase
        if run_phase(
            phase, i, len(phases), args.engine, input_file, args.dry_run, use_git, test_cmd, appetite
        ):
            completed.append(phase.title)
        else:
            failed.append(phase.title)
            print()
            warn(f"Phase failed: {phase.title}")
            if not args.yes:
                if input("Continue to the next phase? (Y/n) ").strip().lower().startswith("n"):
                    break

    # Discovered work reported by the last phase is decided now, not on the next run.
    if not budget_stopped and not args.dry_run:
        discovered = decide_discovered(input_file, args.on_budget)
        if discovered == "stop":
            budget_stopped = True
        elif discovered == "recheck":
            all_phases = split_phases(input_file, keep_logs=True)
            appetite = read_appetite(input_file, args.appetite_phases, args.appetite_minutes,
                                     args.appetite_cost, args.appetite_cost_unit)

    # The final review (0.15.0): once, when this run finished the plan's last pending phase.
    if (FINAL_REVIEW and use_git and not args.dry_run and completed and not failed and not budget_stopped
            and last_run is not None and not any(not is_done(p) and not phase_is_cut(p) for p in all_phases)):
        final_review(input_file, last_run, args.engine)

    total_duration = int(time.time() - start)

    print()
    print("━" * 51)
    log(f"FINAL REPORT (engine: {args.engine})")
    print("━" * 51)

    if completed:
        print()
        success(f"Completed ({len(completed)}):")
        for t in completed:
            print(f"    {C.GREEN}{t}{C.OFF}")
    if skipped:
        print()
        log(f"Skipped ({len(skipped)}):")
        for t in skipped:
            print(f"    {t}")
    if failed:
        print()
        fail(f"Failed ({len(failed)}):")
        for t in failed:
            print(f"    {C.RED}{t}{C.OFF}")
        print()
        fail(f"Check the logs in {LOG_DIR}/")
    if BASELINE:
        print()
        warn(f"{len(BASELINE)} test(s) still fail that already failed before this run — fix them in a change of "
             "their own:")
        _show_tests(BASELINE)
    if TEST_NAME_WARNINGS:
        print()
        warn(f"Named tests missing ({len(TEST_NAME_WARNINGS)} phase(s)) — --test-names warn let them pass:")
        for title, count in TEST_NAME_WARNINGS:
            print(f"    {C.YELLOW}{title}: {count} named test(s) not found{C.OFF}")
    if RUN_RULINGS:
        print()
        warn(f"Rulings the agent made ({len(RUN_RULINGS)}) — where it departed from the plan; review them "
             f"(all of them: {RULINGS_FILE}):")
        for title, text in RUN_RULINGS:
            print(f"    {C.YELLOW}{title}: {text}{C.OFF}")
    if RUN_REVIEW:
        print()
        warn(f"Review findings ({len(RUN_REVIEW)}) — gate 4, --review {REVIEW_MODE}; still open, review them "
             f"(all of them: {REVIEWS_FILE}):")
        for title, severity, text in RUN_REVIEW:
            print(f"    {C.YELLOW}{title}: {severity} {text}{C.OFF}")
    if FINAL_REVIEW_RESULT:
        print()
        warn("Final review of the branch — reported only; nothing was fixed:")
        for kind, severity, text in FINAL_REVIEW_RESULT:
            print(f"    {C.YELLOW}{severity} {text}{C.OFF}" if kind == "finding"
                  else f"    declined to judge: {text}")
    if SCOPE_WARNINGS:
        print()
        warn(f"Scope warnings ({len(SCOPE_WARNINGS)}) — review these changes:")
        for title, count in SCOPE_WARNINGS:
            print(f"    {C.YELLOW}{title}: {count} file(s) protected or outside its areas{C.OFF}")

    print()
    log(f"Total duration: {format_duration(total_duration)}")
    if not args.dry_run and (completed or failed):
        log(f"What each session did: {ralph_command(['--summary'])}  (also writes .phases/summary.md)")
    if ENGINE_USAGE.reported:
        unit = " at API prices" if ENGINE_USAGE.cost_known else ""
        log(f"Cost: {ENGINE_USAGE.short()}{unit} · {ENGINE_USAGE.tokens_text()} · "
            f"{plan_usage(input_file).short()} on this plan so far")
    if appetite.declared:
        final_status = budget_status(input_file, all_phases, appetite)
        print_budget_report(final_status, appetite)
        if final_status.reasons and not budget_stopped and final_status.pending:
            for reason in final_status.reasons:
                warn(f"  over the appetite: {reason}")
            warn("  the next run stops at the appetite check: cut scope, no-go, or re-bet there")
    if budget_stopped:
        print()
        warn("Stopped at the appetite check — nothing more runs until you decide (exit code 3).")

    # Tell the user where they are and what comes next — without git there's no
    # `git log` to orient against. `all_phases` is the full plan, not the
    # filtered subset this invocation ran.
    remaining = [p for p in all_phases if not is_done(p) and not phase_is_cut(p)]
    if remaining:
        print()
        log(f"{len(remaining)} phase(s) still pending — next: {remaining[0].title}")
        if not failed and not budget_stopped:
            extra = (["--step"] if args.step else []) + ["--input", input_file.as_posix()]
            print(f"    {ralph_command(extra + (['--no-git'] if args.no_git else []))}")
    elif not failed:
        print()
        success("All phases complete.")

    print()
    if budget_stopped:
        return BUDGET_STOP_EXIT
    return 1 if failed else 0


if __name__ == "__main__":
    # The deny hook's own entry point (0.13.0): Claude Code runs it before each Edit/Write.
    if len(sys.argv) == 3 and sys.argv[1] == "--protect-hook":
        sys.exit(protect_hook(sys.argv[2]))
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print()
        warn("Interrupted — the engine was stopped; the current phase stays pending.")
        warn("Re-run to resume: finished phases are skipped.")
        sys.exit(130)
