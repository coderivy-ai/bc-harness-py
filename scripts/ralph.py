#!/usr/bin/env python3
"""
ralph.py — phase orchestrator.

Reads a phase plan (docs/project-phases.md), splits it into individual phases,
and feeds each one to Claude Code for implementation, retrying on failure and
committing after each success.

A Python sibling of scripts/ralph.sh. Behavior is the same; it is Python
rather than bash so it runs natively on Windows without Git Bash, and so a
Python project has one less moving part.

This is the small, git-optional teaching loop that sits beside the full
four-gate scripts/ralph.sh, which is the more capable tool: four gates, an
independent verifier session, and a live dashboard. It does require git with
a clean tree, which is the main reason this one exists.

Usage limits are handled like ralph.sh does: when the account hits its limit, the
script waits for the reset and re-runs the same attempt without consuming a
retry (RALPH_MAX_LIMIT_WAITS, RALPH_LIMIT_WAIT_DEFAULT, RALPH_LIMIT_BUFFER).
Pass --no-limit-wait (or RALPH_NO_LIMIT_WAIT=1) to stop at once instead; the phase
stays pending and no retry is consumed.

Gates implemented here:
    0. the engine actually finished
    1. did the session write code? — recorded as a signal, never a verdict,
       because a phase that was already correctly implemented writes nothing
    2. the project's test suite, run BY THIS SCRIPT rather than inside the
       agent's session — the gate that catches an agent reporting green after
       running a different command than the project actually uses
    3. (bc-harness only) an independent read-only verifier session. Here, that
       job is yours: run with --step and read each phase before continuing.

Usage:
    python ralph.py                                  # auto-resolves the phase plan
    python ralph.py --input .spec/features/x/PHASES.md
    python ralph.py --dry-run                        # split + build prompts, invoke nothing
    python ralph.py --step                           # run the next pending phase, then stop
    python ralph.py --only 3                         # just phase 3
    python ralph.py --no-git                         # don't run any git command
    python ralph.py --test-cmd "pytest -q"           # override gate 2
    python ralph.py --yes                            # no confirmation prompt

After every phase it prints the files that were added, modified and removed, so
you can see what the phase produced without needing git.

Prerequisites:
    - npm install -g @anthropic-ai/claude-code   (and an authenticated `claude`)
    - git is optional: used for a commit per phase when available, skipped with
      --no-git or when the folder isn't a repository
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

PHASES_DIR = Path(".phases")
LOG_DIR = PHASES_DIR / "logs"
PROMPT_DIR = PHASES_DIR / "prompts"
MANIFEST = PHASES_DIR / "manifest.txt"
PROGRESS_FILE = PHASES_DIR / ".progress"
MAX_RETRIES = 2

# bc-harness's contract is `## Phase N: Title`. Earlier Beer-and-Code repos used
# an em-dash, so both are accepted — but a heading that deviates further (wrong
# level, missing number, "Phase" translated) silently vanishes from the run,
# which is why split_phases() fails loudly when it finds nothing.
PHASE_HEADING = re.compile(r"^##\s+(Phase\s+\d+[^#]*?)\s*$")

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
            test_cmd, capture_output=True, text=True, env=env,
            encoding="utf-8", errors="replace", timeout=1800,
            # npm resolves through npm.cmd on Windows, which needs the shell.
            shell=(os.name == "nt" and test_cmd[0].endswith(".cmd")),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"could not run {' '.join(test_cmd)}: {exc}"

    output = (proc.stdout or "") + (proc.stderr or "")
    tail = "\n".join(output.splitlines()[-40:])
    return proc.returncode == 0, tail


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


def slugify(title: str) -> str:
    """'Phase 1 — Foundation & Database' -> 'phase-01-foundation-database'."""
    slug = title.lower()
    slug = re.sub(r"phase\s*", "phase-", slug, count=1)
    slug = re.sub(r"[^a-z0-9-]", "-", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    # Zero-pad the phase number so files sort correctly: phase-1- -> phase-01-.
    slug = re.sub(r"^phase-(\d)(-|$)", r"phase-0\1\2", slug)
    return slug


def preflight(engine: str, input_file: Path, dry_run: bool, no_git: bool) -> bool:
    """Validate the environment. Returns whether git commits will be made."""
    if not input_file.is_file():
        fail(f"Phase plan not found: {input_file}")
        sys.exit(1)

    if not dry_run and engine == "claude" and shutil.which("claude") is None:
        fail("Claude Code CLI not found. Install: npm install -g @anthropic-ai/claude-code")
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

    if not use_git and not dry_run:
        warn("Nothing will be committed, so there is no automatic undo for a bad phase.")
        warn("Back up the folder, or run one phase at a time with --step.")

    modes = [engine]
    if dry_run:
        modes.append("dry-run")
    modes.append("git" if use_git else "no-git")
    success(f"Pre-checks OK ({', '.join(modes)})")
    return use_git


def split_phases(input_file: Path) -> list[Phase]:
    """Split the plan on '## Phase N' headings into one file per phase."""
    log(f"Splitting {input_file} into phases...")

    # Preserve .progress across re-splits so a resumed run skips finished phases.
    previous_progress = PROGRESS_FILE.read_text(encoding="utf-8") if PROGRESS_FILE.is_file() else ""
    if PHASES_DIR.exists():
        shutil.rmtree(PHASES_DIR)
    for d in (PHASES_DIR, LOG_DIR, PROMPT_DIR):
        d.mkdir(parents=True, exist_ok=True)
    if previous_progress:
        PROGRESS_FILE.write_text(previous_progress, encoding="utf-8")

    phases: list[Phase] = []
    current: Path | None = None

    with input_file.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            match = PHASE_HEADING.match(line)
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
1. Write the complete code (leave no TODOs or placeholders)
2. Create the listed tests
3. Run the tests with the test-runner subagent
4. If a test fails, fix the code and run again
5. Only move to the next item once its tests pass

## Mandatory rules
- READ CLAUDE.md before starting — it contains the project's conventions
- Use the project's own environment for every command (for Python, the .venv
  interpreter — never the global one). Installing into a global environment can
  break unrelated tooling on this machine.
- Class, file and method names must follow EXACTLY what the phase describes —
  later phases refer to them by name
- Do not skip any item marked with [ ]
- Test fixtures must create all their own dependencies, not assume prior state
- At the end, use the test-runner subagent to validate that the whole suite passes

The orchestrator re-runs the suite itself after you finish, outside this
session. A phase does not pass because you believe it does — so if you cannot
get the suite green, say so plainly rather than reporting success.

## Phase to implement
{phase_body}
"""

RETRY_TEMPLATE = """The previous implementation attempt failed. Fix the errors.

Output from the failed run:
```
{output}
```

Fix the code so that the full test suite passes. Re-run the tests after each fix.
"""


def build_prompt(phase: Phase, input_file: Path) -> Path:
    prompt_path = PROMPT_DIR / f"{phase.path.stem}.txt"
    prompt_path.write_text(
        PROMPT_TEMPLATE.format(
            input_file=input_file.as_posix(),
            phase_body=phase.path.read_text(encoding="utf-8"),
        ),
        encoding="utf-8",
    )
    return prompt_path


def build_retry_prompt(phase: Phase, output: str) -> Path:
    prompt_path = PROMPT_DIR / f"{phase.path.stem}-retry.txt"
    prompt_path.write_text(RETRY_TEMPLATE.format(output=output), encoding="utf-8")
    return prompt_path


def run_engine(engine: str, prompt_path: Path, log_path: Path, dry_run: bool) -> bool:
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
    cmd = [
        exe,
        "--dangerously-skip-permissions",
        "-p",
        "--output-format", "text",
        "--verbose",
    ]

    with log_path.open("w", encoding="utf-8") as logfh:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        assert proc.stdin is not None and proc.stdout is not None
        # Prompts are a few KB — comfortably inside the pipe buffer, so writing
        # it all before reading any output cannot deadlock.
        proc.stdin.write(prompt)
        proc.stdin.close()

        for line in proc.stdout:
            sys.stdout.write(line)
            logfh.write(line)
        proc.wait()

    return proc.returncode == 0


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
    engine: str, prompt_path: Path, log_path: Path, dry_run: bool
) -> tuple[bool, bool]:
    """Run the engine, sleeping through usage limits. Returns (engine_ok, gave_up_on_limit)."""
    waits = 0
    while True:
        ok = run_engine(engine, prompt_path, log_path, dry_run)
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


def git_commit(title: str) -> None:
    subprocess.run(["git", "add", "-A"], check=False)
    subprocess.run(["git", "commit", "-m", f"feat: {title}", "--allow-empty"], check=False)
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


def mark_done(phase: Phase) -> None:
    with PROGRESS_FILE.open("a", encoding="utf-8") as fh:
        fh.write(phase.filename + "\n")


def run_phase(
    phase: Phase,
    index: int,
    total: int,
    engine: str,
    input_file: Path,
    dry_run: bool,
    use_git: bool,
    test_cmd: list[str] | None,
) -> bool:
    log_path = LOG_DIR / f"{phase.path.stem}.log"
    started = time.time()

    print()
    log(f"[{index}/{total}] {phase.title}")

    before = snapshot()
    prompt_path = build_prompt(phase, input_file)
    ok = False
    gave_up_on_limit = False

    for attempt in range(1, MAX_RETRIES + 2):
        if attempt > 1:
            warn(f"Attempt {attempt}/{MAX_RETRIES + 1}...")

        # Gate 0 — did the engine actually finish? Usage limits are slept through
        # inside run_engine_through_limits and never reach this point as failures.
        engine_ok, gave_up_on_limit = run_engine_through_limits(
            engine, prompt_path, log_path, dry_run
        )
        if gave_up_on_limit:
            break
        if not engine_ok:
            fail("  gate 0 FAILED — the engine returned an error")
            cause = "The engine exited with an error."
            if log_path.is_file():
                cause += "\n\n" + "\n".join(
                    log_path.read_text(encoding="utf-8").splitlines()[-30:]
                )
            if attempt <= MAX_RETRIES:
                prompt_path = build_retry_prompt(phase, cause)
            continue

        if dry_run:
            ok = True
            break

        # Gate 1 — did it write anything? A signal, not a verdict: a phase that
        # was already implemented correctly writes nothing, and that's fine.
        # It earns its keep by explaining *why* a later gate failed — and, after the
        # loop, by refusing a no-op phase that still has pending `- [ ]` tasks.
        wrote_code = snapshot() != before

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

        if test_cmd is None:
            warn("  gate 2 skipped — still no test command; only your review stands here")
            ok = True
            break

        log(f"  gate 2: running {' '.join(test_cmd)}")
        passed, tail = run_tests(test_cmd)
        if passed:
            success("  gate 2 PASSED — suite is green")
            ok = True
            break

        fail("  gate 2 FAILED — the suite is red")
        if attempt <= MAX_RETRIES:
            cause = (
                "The project's test suite fails after your changes.\n\n"
                f"Command run (by the orchestrator, not inside your session):\n"
                f"    {' '.join(test_cmd)}\n\n"
                "Output:\n```\n" + tail + "\n```"
            )
            if not wrote_code:
                cause += (
                    "\n\nNote: your session wrote no files at all. If you believed this "
                    "phase was already implemented, that belief is wrong — the suite is red."
                )
            prompt_path = build_retry_prompt(phase, cause)

    duration = int(time.time() - started)

    if ok and not dry_run:
        # An untouched suite is green, so gates 0 and 2 both pass when the agent
        # did nothing at all — typically because it stopped to ask a question.
        # Without an independent verifier (ralph.sh's gate 3) that would be
        # recorded as done. A phase that is genuinely already implemented has its
        # tasks marked [x] in the plan, so it still completes with no changes.
        pending = pending_tasks(phase)
        if pending and snapshot() == before:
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
            return False

    if ok:
        success(f"{phase.title} — COMPLETE ({format_duration(duration)})")
        if dry_run:
            # A dry run implements nothing, so recording progress would make the
            # real run skip every phase — the opposite of what "dry" should mean.
            return True
        report_changes(before, snapshot())
        if use_git:
            git_commit(phase.title)
        mark_done(phase)
        return True

    if gave_up_on_limit:
        fail(f"{phase.title} — STOPPED by the usage limit ({format_duration(duration)}); re-run it later")
    else:
        fail(f"{phase.title} — FAILED after {MAX_RETRIES + 1} attempts ({format_duration(duration)})")
    fail(f"Log: {log_path}")
    # A failed phase usually still leaves partial edits behind — say what they
    # were, since without git there is nothing else to tell you.
    if not dry_run:
        report_changes(before, snapshot())
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Feed a phase plan to Claude Code, one phase at a time.")
    parser.add_argument("--input", help="phase plan to run (default: first of .spec/init/, .spec/, docs/)")
    parser.add_argument("--test-cmd", help="gate 2 test command (default: auto-detected)")
    parser.add_argument("--engine", default="claude", choices=["claude"], help="implementation engine")
    parser.add_argument("--dry-run", action="store_true", help="split and build prompts without invoking the engine")
    parser.add_argument("--only", help="run just this phase number (e.g. --only 3)")
    parser.add_argument("--step", action="store_true", help="run the next pending phase, then stop")
    parser.add_argument("--no-git", action="store_true", help="never run a git command (no commits)")
    parser.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    parser.add_argument(
        "--no-limit-wait", action="store_true",
        help="on a usage limit, stop at once instead of sleeping until the reset",
    )
    args = parser.parse_args()

    global NO_LIMIT_WAIT
    NO_LIMIT_WAIT = NO_LIMIT_WAIT or args.no_limit_wait

    if args.input:
        input_file = Path(args.input)
    else:
        input_file = next((p for p in DEFAULT_INPUTS if p.is_file()), DEFAULT_INPUTS[0])
        if input_file.is_file():
            log(f"Using phase plan: {input_file}")

    use_git = preflight(args.engine, input_file, args.dry_run, args.no_git)

    # Gate 2's command, resolved once for the whole run.
    if args.test_cmd:
        test_cmd = args.test_cmd.split()
    elif args.dry_run:
        test_cmd = None
    else:
        test_cmd = detect_test_cmd()
        if test_cmd:
            log(f"Gate 2 test command: {' '.join(test_cmd)}")
        else:
            # Normal on a greenfield build — nothing exists yet. Each phase
            # re-detects, so gate 2 switches itself on once tests/ appears.
            log("No test command yet (no tests/ or pytest config) — gate 2 will")
            log("re-check before each phase and switch on as soon as one exists.")
            log("Pass --test-cmd '<cmd>' to pin it explicitly.")
    all_phases = split_phases(input_file)
    phases = all_phases

    if args.only:
        wanted = re.compile(rf"^Phase\s+{re.escape(args.only)}\b")
        phases = [p for p in phases if wanted.match(p.title)]
        if not phases:
            fail(f"No phase matching '{args.only}'")
            return 1

    if args.step:
        pending = [p for p in phases if not is_done(p)]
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

    completed: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []

    for i, phase in enumerate(phases, 1):
        if is_done(phase):
            log(f"Skipping {phase.title} (already complete)")
            skipped.append(phase.title)
            continue

        if run_phase(
            phase, i, len(phases), args.engine, input_file, args.dry_run, use_git, test_cmd
        ):
            completed.append(phase.title)
        else:
            failed.append(phase.title)
            print()
            warn(f"Phase failed: {phase.title}")
            if not args.yes:
                if input("Continue to the next phase? (Y/n) ").strip().lower().startswith("n"):
                    break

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

    print()
    log(f"Total duration: {format_duration(total_duration)}")

    # Tell the user where they are and what comes next — without git there's no
    # `git log` to orient against. `all_phases` is the full plan, not the
    # filtered subset this invocation ran.
    remaining = [p for p in all_phases if not is_done(p)]
    if remaining:
        print()
        log(f"{len(remaining)} phase(s) still pending — next: {remaining[0].title}")
        if not failed:
            cont = "python ralph.py --step" if args.step else "python ralph.py"
            print(f"    {cont}{' --no-git' if args.no_git else ''}")
    elif not failed:
        print()
        success("All phases complete.")

    print()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
