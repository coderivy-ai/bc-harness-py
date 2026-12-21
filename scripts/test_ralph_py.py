#!/usr/bin/env python3
"""
test_ralph_py.py — red/green suite for scripts/ralph.py with a fake `claude`.

No network, no tokens: a fake `claude` (a Python script, plus a `claude.cmd`
shim on Windows so shutil.which finds it through PATHEXT) goes first on PATH.
Each test scripts what the engine does on every call — files to write, text to
say, the final `result` event, the exit code — and then inspects what ralph.py
did: its output, its prompts, .phases/.progress, the project's files.

Usage:
    python scripts/test_ralph_py.py              # whole suite (exit 0 = green)
    python scripts/test_ralph_py.py -k progress  # tests whose name matches
    RALPH_PY=/path/to/patched/ralph.py python scripts/test_ralph_py.py   # prove a test red

Standard library only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

RALPH = Path(os.environ.get("RALPH_PY") or Path(__file__).resolve().parent / "ralph.py")

# The fake engine. Reads the prompt on stdin. An implementation session (any
# prompt without the RALPH-VERIFY or RALPH-REVIEW marker) is saved as
# prompt-<n>.txt and plays call <n> of $MOCK_CALLS; a gate-3 verifier session is
# saved as verify-<n>.txt and plays call <n> of $MOCK_VERIFY — or, when no
# verifier script is given, answers DONE for every task the prompt lists; a
# gate-4 reviewer session (0.15.0) is saved as review-<n>.txt and plays call <n>
# of $MOCK_REVIEW — or approves. The last entry repeats. Each session's argv goes
# to <role>-args-<n>.json. A call:
#   {"write": {"path": "content"}, "say": ["text", ...],
#    "result": {...} | null (no result event at all), "exit": 0, "sleep": s,
#    "events": [raw stream-json events emitted before the text]}
MOCK = r'''
import json, os, re, sys
from pathlib import Path
state = Path(os.environ["MOCK_STATE"])
prompt = sys.stdin.buffer.read().replace(b"\r\n", b"\n")
review = b"RALPH-REVIEW" in prompt
verify = not review and b"RALPH-VERIFY" in prompt
role = "review" if review else "verify" if verify else "impl"
counter = state / ("count" if role == "impl" else f"{role}-count")
n = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(n))
(state / (f"prompt-{n}.txt" if role == "impl" else f"{role}-{n}.txt")).write_bytes(prompt)
(state / f"{role}-args-{n}.json").write_text(json.dumps(sys.argv[1:]))
script = {"impl": os.environ["MOCK_CALLS"], "verify": os.environ.get("MOCK_VERIFY"),
          "review": os.environ.get("MOCK_REVIEW")}[role]
if script:
    calls = json.loads(Path(script).read_text(encoding="utf-8"))
elif review:   # default reviewer: nothing to report
    calls = [{"result": {"subtype": "success", "is_error": False, "result": "REVIEW-VERDICT: APPROVED"}}]
else:   # default verifier: every listed task is DONE
    listed = re.findall(r"^TASK (\d+) — ", prompt.decode("utf-8"), re.M)
    calls = [{"result": {"subtype": "success", "is_error": False,
                         "result": "\n".join(f"TASK {t}: DONE" for t in listed)}}]
call = calls[min(n, len(calls)) - 1]
if call.get("sleep"):
    import time
    (state / "sleeping").write_text(str(os.getpid()))
    time.sleep(call["sleep"])
    (state / "woke").write_text("the engine was not killed")
def pre_tool_use(tool, path):
    """Like Claude Code: run each PreToolUse hook of a --settings file; False = blocked (exit 2)."""
    if "--settings" not in sys.argv:
        return True
    import subprocess
    settings = json.loads(Path(sys.argv[sys.argv.index("--settings") + 1]).read_text(encoding="utf-8"))
    for entry in settings.get("hooks", {}).get("PreToolUse", []):
        if not re.fullmatch(entry.get("matcher") or ".*", tool):
            continue
        for hook in entry["hooks"]:
            data = {"tool_name": tool, "tool_input": {"file_path": os.path.abspath(path), "content": "x"},
                    "cwd": os.getcwd(), "permission_mode": "bypassPermissions"}
            proc = subprocess.run([hook["command"], *hook.get("args", [])], input=json.dumps(data),
                                  capture_output=True, text=True)
            if proc.returncode == 2:
                with (state / "blocked.txt").open("a", encoding="utf-8") as fh:
                    fh.write(f"{path}\t{proc.stderr.strip()}\n")
                return False
    return True
for path, content in (call.get("write") or {}).items():
    if not pre_tool_use("Write", path):
        continue
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(content, encoding="utf-8")
def emit(event):
    sys.stdout.write(json.dumps(event) + "\n")
emit({"type": "system", "subtype": "init"})
for event in call.get("events") or []:   # raw stream events (tool calls and their results)
    emit(event)
for text in call.get("say") or []:
    emit({"type": "assistant", "parent_tool_use_id": None,
          "message": {"content": [{"type": "text", "text": text}]}})
result = call.get("result", {"type": "result", "subtype": "success", "is_error": False, "result": "done"})
if result is not None:
    emit(dict({"type": "result"}, **result))
sys.stdout.flush()
sys.exit(call.get("exit", 0))
'''

# Gate 2 for every test: green when every file named in check.txt exists.
CHECK = r'''
import sys
from pathlib import Path
missing = [p for p in Path("check.txt").read_text().split() if not Path(p).exists()]
print("FAILED: missing " + ", ".join(missing) if missing else "1 passed in 0.01s")
sys.exit(1 if missing else 0)
'''

OK = {"type": "result", "subtype": "success", "is_error": False, "result": "done"}


def plan(*phases: str, tail: str = "") -> str:
    return "# Plan\n\n<!-- appetite: none -->\n\n" + "\n".join(phases) + tail


class RalphCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ralph-py-"))
        self.proj = self.tmp / "proj"
        self.bin = self.tmp / "bin"
        self.state = self.tmp / "state"
        for d in (self.proj, self.bin, self.state):
            d.mkdir()
        (self.bin / "mock_claude.py").write_text(MOCK, encoding="utf-8")
        if os.name == "nt":
            (self.bin / "claude.cmd").write_text(
                f'@"{sys.executable}" "%~dp0mock_claude.py" %*\r\n', encoding="utf-8"
            )
        else:
            shim = self.bin / "claude"
            shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/mock_claude.py" "$@"\n')
            shim.chmod(0o755)
        (self.proj / "check.py").write_text(CHECK, encoding="utf-8")
        (self.proj / "check.txt").write_text("", encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    # --- helpers -----------------------------------------------------------
    def write(self, rel: str, text: str) -> Path:
        path = self.proj / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")
        return path

    def run_ralph(
        self, plan_rel: str, calls: list[dict], *extra: str,
        test_cmd: str | None = "default", git: bool = False, env_extra: dict | None = None,
        verify: list[dict] | None = None, answers: str | None = None, review: list[dict] | None = None,
    ) -> subprocess.CompletedProcess:
        calls_file = self.state / "calls.json"
        calls_file.write_text(json.dumps(calls), encoding="utf-8")
        env_extra = dict(env_extra or {})
        if verify is not None:
            verify_file = self.state / "verify.json"
            verify_file.write_text(json.dumps(verify), encoding="utf-8")
            env_extra["MOCK_VERIFY"] = str(verify_file)
        if review is not None:
            review_file = self.state / "review.json"
            review_file.write_text(json.dumps(review), encoding="utf-8")
            env_extra["MOCK_REVIEW"] = str(review_file)
        env = dict(os.environ)
        env.update(
            PATH=str(self.bin) + os.pathsep + env.get("PATH", ""),
            MOCK_STATE=str(self.state),
            MOCK_CALLS=str(calls_file),
            PYTHONIOENCODING="utf-8",
            # The test repos start on main or master: the 0.14.0 branch guard would stop
            # every git test. BranchGuard clears this to test the guard itself.
            RALPH_ALLOW_MAIN="1",
            # Gate 4 (0.15.0) is a session of its own on every phase: off here, so the older
            # tests count only the sessions they are about. Review turns it back on.
            RALPH_REVIEW="off",
        )
        env.update(env_extra or {})
        env.pop("CLAUDECODE", None)
        cmd = [sys.executable, str(RALPH), "--input", plan_rel, "--yes", "--on-budget", "ignore", *extra]
        if not git:
            cmd.append("--no-git")
        if test_cmd == "default":
            test_cmd = f'"{sys.executable}" check.py'
        if test_cmd is not None:
            cmd += ["--test-cmd", test_cmd]
        if answers is not None:   # typed answers to ralph's questions, as if at a terminal
            env["RALPH_FORCE_INTERACTIVE"] = "1"
            return subprocess.run(
                cmd, cwd=self.proj, env=env, capture_output=True, text=True,
                encoding="utf-8", errors="replace", input=answers, timeout=120,
            )
        return subprocess.run(
            cmd, cwd=self.proj, env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120,
        )

    def calls_made(self) -> int:
        counter = self.state / "count"
        return int(counter.read_text()) if counter.exists() else 0

    def prompt(self, n: int) -> str:
        return (self.state / f"prompt-{n}.txt").read_text(encoding="utf-8")

    def progress(self) -> list[str]:
        p = self.proj / ".phases" / ".progress"
        return p.read_text(encoding="utf-8").split() if p.exists() else []

    def need(self, *files: str) -> None:
        (self.proj / "check.txt").write_text("\n".join(files), encoding="utf-8")

    def show(self, proc: subprocess.CompletedProcess) -> str:
        return f"\n--- ralph.py exit {proc.returncode} ---\n{proc.stdout}\n{proc.stderr}"


class Baseline(RalphCase):
    def test_green_phase_completes_and_is_recorded(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n"))
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}, "say": ["RALPH-TASK 1 START", "RALPH-TASK 1 DONE"]}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("gate 2 PASSED", proc.stdout, self.show(proc))
        self.assertEqual(self.progress(), ["phase-01-setup.md"])

    def test_red_suite_retries_then_passes(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n"))
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"b.txt": "x"}}, {"write": {"a.txt": "a"}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 2)


class RetryPrompt(RalphCase):
    """Stage 1, fix 1: a fix cycle is a fresh session — it must be told the phase."""

    def setUp(self) -> None:
        super().setUp()
        self.write("PLAN.md", plan(
            "## Phase 1: Widgets\n\n- [ ] Create `widget.py` with class `Widget`\n- [ ] Create `gadget.py`\n"
        ))
        self.need("widget.py", "gadget.py")
        self.proc = self.run_ralph("PLAN.md", [
            {"write": {"widget.py": "class Widget: ..."}},                 # gadget.py missing: red
            {"write": {"gadget.py": "x"}},
        ])

    def test_retry_carries_the_phase_body(self) -> None:
        self.assertEqual(self.calls_made(), 2, self.show(self.proc))
        retry = self.prompt(2)
        self.assertIn("Create `widget.py` with class `Widget`", retry)
        self.assertIn("Create `gadget.py`", retry)

    def test_retry_carries_the_failure_and_the_protocols(self) -> None:
        retry = self.prompt(2)
        self.assertIn("missing gadget.py", retry)            # the real cause
        self.assertIn("RALPH-FIX:", retry)
        self.assertIn("RALPH-TASK <n> START", retry)         # progress protocol
        self.assertIn("CLAUDE.md", retry)                    # where the rules live
        self.assertIn("RALPH-DISCOVERED:", retry)

    def test_retry_says_the_work_is_already_on_disk(self) -> None:
        self.assertRegex(self.prompt(2), r"(?i)already\s+(in|on)\s+(the\s+)?(files|disk)")

    def test_retry_has_no_nested_code_fence(self) -> None:
        retry = self.prompt(2)
        header = retry.split("---", 1)[0]
        self.assertEqual(header.count("```") % 2, 0, header)
        self.assertNotIn("```\n```", header.replace("\r", ""))


class PhaseSplit(RalphCase):
    """Stage 1, fix 2: only the phase's own section goes into its prompt."""

    def split(self, text: str) -> dict[str, str]:
        self.write("PLAN.md", text)
        proc = self.run_ralph("PLAN.md", [OK], "--dry-run")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        phases = self.proj / ".phases"
        return {p.name: p.read_text(encoding="utf-8") for p in sorted(phases.glob("phase-*.md"))}

    def test_trailing_section_does_not_leak_into_last_phase(self) -> None:
        files = self.split(plan(
            "## Phase 1: One\n\n- [ ] a\n", "## Phase 2: Two\n\n- [ ] b\n",
            tail="\n## Open Questions\n\n- [ ] decide the retention policy\n",
        ))
        self.assertNotIn("Open Questions", files["phase-02-two.md"])
        self.assertNotIn("retention policy", files["phase-02-two.md"])

    def test_section_between_phases_is_not_captured(self) -> None:
        files = self.split(plan(
            "## Phase 1: One\n\n- [ ] a\n\n## Notes\n\nnot a task\n", "## Phase 2: Two\n\n- [ ] b\n",
        ))
        self.assertNotIn("not a task", files["phase-01-one.md"])

    def test_subheadings_and_fenced_headings_stay_in_the_phase(self) -> None:
        files = self.split(plan(
            "## Phase 1: One\n\n### Phase 1.1: Part\n\n- [ ] a\n\n```markdown\n## Example output\n```\n\nafter the fence\n",
        ))
        body = files["phase-01-one.md"]
        self.assertIn("### Phase 1.1: Part", body)
        self.assertIn("## Example output", body)
        self.assertIn("after the fence", body)


class ProgressPerPlan(RalphCase):
    """Stage 1, fix 3: a phase done in one plan is not 'done' in another."""

    def setUp(self) -> None:
        super().setUp()
        self.write(".spec/init/project-phases.md", plan("## Phase 1: Setup\n\n- [ ] Create `init.txt`\n"))
        self.write(".spec/features/x/PHASES.md", plan("## Phase 1: Setup\n\n- [ ] Create `feature.txt`\n"))

    def test_same_title_in_another_plan_still_runs(self) -> None:
        self.need("init.txt")
        first = self.run_ralph(".spec/init/project-phases.md", [{"write": {"init.txt": "i"}}])
        self.assertEqual(first.returncode, 0, self.show(first))
        self.need("feature.txt")
        second = self.run_ralph(".spec/features/x/PHASES.md", [{"write": {"feature.txt": "f"}}])
        self.assertEqual(second.returncode, 0, self.show(second))
        self.assertNotIn("already complete", second.stdout, self.show(second))
        self.assertEqual(self.calls_made(), 2, self.show(second))
        self.assertTrue((self.proj / "feature.txt").exists())

    def test_switching_back_keeps_the_first_plans_progress(self) -> None:
        self.need("init.txt")
        self.run_ralph(".spec/init/project-phases.md", [{"write": {"init.txt": "i"}}])
        self.need("feature.txt")
        self.run_ralph(".spec/features/x/PHASES.md", [{"write": {"feature.txt": "f"}}])
        self.need("init.txt")
        back = self.run_ralph(".spec/init/project-phases.md", [{"write": {"other.txt": "o"}}])
        self.assertIn("already complete", back.stdout, self.show(back))
        self.assertEqual(self.calls_made(), 2, self.show(back))

    def test_progress_survives_a_mid_run_edit_of_the_same_plan(self) -> None:
        self.need("init.txt")
        self.run_ralph(".spec/init/project-phases.md", [{"write": {"init.txt": "i"}}])
        p = self.proj / ".spec/init/project-phases.md"
        p.write_text(p.read_text(encoding="utf-8") + "\n<!-- no-go: something -->\n", encoding="utf-8")
        again = self.run_ralph(".spec/init/project-phases.md", [OK])
        self.assertIn("already complete", again.stdout, self.show(again))
        self.assertEqual(self.calls_made(), 1, self.show(again))

    def test_progress_file_keeps_ralph_sh_format(self) -> None:
        self.need("init.txt")
        self.run_ralph(".spec/init/project-phases.md", [{"write": {"init.txt": "i"}}])
        self.assertEqual(self.progress(), ["phase-01-setup.md"])   # bare names, as ralph.sh reads them

    def test_legacy_progress_is_attributed_to_the_current_plan_with_a_warning(self) -> None:
        (self.proj / ".phases").mkdir()
        (self.proj / ".phases" / ".progress").write_text("phase-01-setup.md\n", encoding="utf-8")
        proc = self.run_ralph(".spec/init/project-phases.md", [OK])
        self.assertIn("already complete", proc.stdout, self.show(proc))
        self.assertIn(".progress", proc.stdout)
        self.assertRegex(proc.stdout, r"(?i)no record of which plan")


class GateZero(RalphCase):
    """Stage 1, fix 4: exit code 0 is not proof the session finished."""

    def setUp(self) -> None:
        super().setUp()
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n"))
        self.need()   # gate 2 always green: only gate 0 can fail the phase

    def test_error_result_with_exit_zero_fails_gate_0(self) -> None:
        err = {"subtype": "error_during_execution", "is_error": True, "result": "boom"}
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}, "result": err}])
        self.assertIn("gate 0 FAILED", proc.stdout, self.show(proc))
        self.assertEqual(proc.returncode, 1, self.show(proc))
        self.assertEqual(self.progress(), [])

    def test_missing_result_event_fails_gate_0(self) -> None:
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}, "result": None}])
        self.assertIn("gate 0 FAILED", proc.stdout, self.show(proc))
        self.assertRegex(proc.stdout, r"(?i)no result event|without a result")
        self.assertEqual(self.progress(), [])

    def test_error_then_success_recovers(self) -> None:
        err = {"subtype": "error_max_turns", "is_error": True, "result": ""}
        proc = self.run_ralph("PLAN.md", [{"result": err}, {"write": {"a.txt": "a"}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.progress(), ["phase-01-setup.md"])
        self.assertIn("error_max_turns", self.prompt(2))


ONE_PHASE = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n")


class TestCommand(RalphCase):
    """Stage 2, fix 5: --test-cmd is parsed like a shell would, and resolved like one."""

    def test_quoted_path_with_spaces(self) -> None:
        self.write("PLAN.md", ONE_PHASE)
        self.need("a.txt")
        self.write("my tests/check.py", CHECK)
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}],
                              test_cmd=f'"{sys.executable}" "my tests/check.py"')
        self.assertIn("gate 2 PASSED", proc.stdout, self.show(proc))

    def test_command_found_through_pathext(self) -> None:
        # `npm test` on Windows is npm.cmd: the bare name must resolve, without a shell.
        if os.name == "nt":
            (self.bin / "runtests.cmd").write_text(f'@"{sys.executable}" check.py\r\n', encoding="utf-8")
        else:
            shim = self.bin / "runtests"
            shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" check.py\n')
            shim.chmod(0o755)
        self.write("PLAN.md", ONE_PHASE)
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], test_cmd="runtests")
        self.assertIn("gate 2 PASSED", proc.stdout, self.show(proc))

    def test_detected_runner_missing_from_the_venv_stops_before_any_phase(self) -> None:
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(self.proj / ".venv")], check=True)
        (self.proj / "tests").mkdir()
        self.write("PLAN.md", ONE_PHASE)
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], test_cmd=None)
        self.assertEqual(proc.returncode, 1, self.show(proc))
        self.assertRegex(proc.stdout, r"(?i)pytest is not installed", self.show(proc))
        self.assertEqual(self.calls_made(), 0, self.show(proc))


class EngineTimeout(RalphCase):
    """Stage 2, fix 6: a hung engine is killed — the whole process tree — and fails gate 0."""

    def test_hung_engine_is_killed(self) -> None:
        self.write("PLAN.md", ONE_PHASE)
        self.need()
        started = time.time()
        proc = self.run_ralph("PLAN.md", [{"sleep": 60}], env_extra={"RALPH_ENGINE_TIMEOUT": "3"})
        self.assertLess(time.time() - started, 50, self.show(proc))
        self.assertIn("gate 0 FAILED", proc.stdout, self.show(proc))
        self.assertRegex(proc.stdout, r"(?i)timed out", self.show(proc))
        time.sleep(1)
        self.assertFalse((self.state / "woke").exists(), "the engine process outlived the timeout")
        self.assertEqual(self.progress(), [])

    @unittest.skipIf(os.name == "nt", "no portable way to send Ctrl+C to a child on Windows")
    def test_ctrl_c_kills_the_engine_and_leaves_the_phase_pending(self) -> None:
        import signal
        self.write("PLAN.md", ONE_PHASE)
        calls_file = self.state / "calls.json"
        calls_file.write_text(json.dumps([{"sleep": 60}]), encoding="utf-8")
        env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ.get("PATH", ""),
                   MOCK_STATE=str(self.state), MOCK_CALLS=str(calls_file))
        proc = subprocess.Popen(
            [sys.executable, str(RALPH), "--input", "PLAN.md", "--yes", "--no-git", "--on-budget", "ignore"],
            cwd=self.proj, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        for _ in range(100):
            if (self.state / "sleeping").exists():
                break
            time.sleep(0.1)
        proc.send_signal(signal.SIGINT)
        out, _ = proc.communicate(timeout=30)
        self.assertEqual(proc.returncode, 130, out)
        self.assertRegex(out, r"(?i)interrupted")
        time.sleep(1)
        self.assertFalse((self.state / "woke").exists(), "the engine process outlived Ctrl+C")
        ledger = json.loads((self.proj / ".phases" / "appetite.json").read_text(encoding="utf-8"))
        self.assertIn("PLAN.md", json.dumps(ledger))


class ReSplit(RalphCase):
    """Stage 2, fix 7: re-splitting mid-run keeps the logs and prompts of finished phases."""

    def test_mid_run_resplit_keeps_logs(self) -> None:
        import importlib.util
        self.write("PLAN.md", plan("## Phase 1: One\n\n- [ ] a\n", "## Phase 2: Two\n\n- [ ] b\n"))
        spec = importlib.util.spec_from_file_location("ralph_under_test", RALPH)
        ralph = importlib.util.module_from_spec(spec)
        sys.modules["ralph_under_test"] = ralph
        cwd = os.getcwd()
        os.chdir(self.proj)
        try:
            spec.loader.exec_module(ralph)
            ralph.log = ralph.success = ralph.warn = lambda *a, **k: None
            ralph.split_phases(Path("PLAN.md"))
            (ralph.LOG_DIR / "phase-01-one.log").write_text("what phase 1 did", encoding="utf-8")
            (ralph.PROMPT_DIR / "phase-01-one.txt").write_text("prompt 1", encoding="utf-8")
            ralph.split_phases(Path("PLAN.md"), keep_logs=True)
            self.assertTrue((ralph.LOG_DIR / "phase-01-one.log").exists())
            self.assertTrue((ralph.PROMPT_DIR / "phase-01-one.txt").exists())
            self.assertTrue((ralph.PHASES_DIR / "phase-02-two.md").exists())
        finally:
            os.chdir(cwd)


class NoOpGuard(RalphCase):
    """Stage 2, fix 8: files the TEST RUN writes are not work the agent did."""

    def test_files_written_by_the_suite_do_not_count_as_work(self) -> None:
        self.write("PLAN.md", ONE_PHASE)
        self.write("touch.py", "from pathlib import Path\nPath('test.db').write_text('x')\nprint('1 passed')\n")
        proc = self.run_ralph("PLAN.md", [{"say": ["I have a question first."]}],
                              test_cmd=f'"{sys.executable}" touch.py')
        self.assertIn("NOT MARKED DONE", proc.stdout, self.show(proc))
        self.assertEqual(self.progress(), [])


class Commits(RalphCase):
    """Stage 2, fix 9: a phase that changed nothing gets no (empty) commit."""

    def git(self, *args: str) -> str:
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        return subprocess.run(["git", *args], cwd=self.proj, env=env, capture_output=True,
                              text=True, check=True).stdout.strip()

    def setUp(self) -> None:
        super().setUp()
        if shutil.which("git") is None:
            self.skipTest("git not installed")
        self.git("init", "-q")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")

    def test_already_implemented_phase_makes_no_commit(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [x] Create `a.txt`\n"))
        self.write(".gitignore", ".phases/\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        proc = self.run_ralph("PLAN.md", [{}], git=True)
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "1", self.show(proc))
        self.assertEqual(self.progress(), ["phase-01-setup.md"])

    def test_phases_folder_is_never_committed(self) -> None:
        # No .gitignore at all: ralph itself must keep its working folder out of git,
        # without touching the project's own .gitignore.
        self.write("PLAN.md", ONE_PHASE)
        self.need("a.txt")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], git=True)
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "2", self.show(proc))
        tracked = self.git("ls-files").splitlines()
        self.assertIn("a.txt", tracked)
        self.assertFalse([f for f in tracked if f.startswith(".phases/")], tracked)
        self.assertFalse((self.proj / ".gitignore").exists())
        exclude = self.proj / self.git("rev-parse", "--git-path", "info/exclude")
        self.assertIn("/.phases/", exclude.read_text(encoding="utf-8").splitlines())

    def test_exclude_is_written_once(self) -> None:
        self.write("PLAN.md", ONE_PHASE)
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        self.run_ralph("PLAN.md", [OK], "--dry-run", git=True)
        self.run_ralph("PLAN.md", [OK], "--dry-run", git=True)
        exclude = self.proj / self.git("rev-parse", "--git-path", "info/exclude")
        self.assertEqual(exclude.read_text(encoding="utf-8").splitlines().count("/.phases/"), 1)

    def test_already_tracked_phases_folder_is_reported(self) -> None:
        self.write("PLAN.md", ONE_PHASE)
        self.write(".phases/old.log", "from an earlier run")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        proc = self.run_ralph("PLAN.md", [OK], "--dry-run", git=True)
        self.assertIn("git rm -r --cached .phases", proc.stdout, self.show(proc))

    def test_phase_with_work_is_committed(self) -> None:
        self.write("PLAN.md", ONE_PHASE)
        self.write(".gitignore", ".phases/\n")
        self.need("a.txt")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], git=True)
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "2", self.show(proc))


def verdict(*lines: str) -> dict:
    """A verifier call whose final reply is these lines."""
    return {"result": {"subtype": "success", "is_error": False, "result": "\n".join(lines)}}


TWO_TASKS = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n- [ ] Create `b.txt`\n")


class Verifier(RalphCase):
    """Gate 3: an independent session checks each task against the code."""

    def verify_runs(self) -> int:
        c = self.state / "verify-count"
        return int(c.read_text()) if c.exists() else 0

    def verify_prompt(self, n: int = 1) -> str:
        return (self.state / f"verify-{n}.txt").read_text(encoding="utf-8")

    def verify_args(self, n: int = 1) -> list[str]:
        return json.loads((self.state / f"verify-args-{n}.json").read_text())

    def clean(self, *extra: str, verify: list[dict] | None = None) -> subprocess.CompletedProcess:
        """A first attempt that writes the code and passes gate 2."""
        self.write("PLAN.md", TWO_TASKS)
        self.need("a.txt", "b.txt")
        return self.run_ralph("PLAN.md", [{"write": {"a.txt": "a", "b.txt": "b"}}], *extra, verify=verify)

    # --- when it runs (auto is the default) --------------------------------
    def test_auto_trusts_a_clean_first_attempt(self) -> None:
        proc = self.clean()
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.verify_runs(), 0, self.show(proc))
        self.assertRegex(proc.stdout, r"(?i)gate 3 skipped", self.show(proc))

    def test_auto_verifies_when_the_session_wrote_nothing(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [x] Create `a.txt`\n"))
        proc = self.run_ralph("PLAN.md", [{}])
        self.assertEqual(self.verify_runs(), 1, self.show(proc))
        self.assertEqual(proc.returncode, 0, self.show(proc))

    def test_auto_verifies_a_fix_cycle(self) -> None:
        self.write("PLAN.md", ONE_PHASE)
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"b.txt": "x"}}, {"write": {"a.txt": "a"}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.verify_runs(), 1, self.show(proc))

    def test_auto_verifies_when_there_is_no_test_command(self) -> None:
        self.write("PLAN.md", ONE_PHASE)
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], test_cmd=None)
        self.assertEqual(self.verify_runs(), 1, self.show(proc))

    def test_always_verifies_a_clean_first_attempt(self) -> None:
        proc = self.clean("--verify", "always")
        self.assertEqual(self.verify_runs(), 1, self.show(proc))
        self.assertRegex(proc.stdout, r"(?i)gate 3 PASSED", self.show(proc))

    def test_off_and_no_verify_never_verify(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [x] Create `a.txt`\n"))
        self.run_ralph("PLAN.md", [{}], "--no-verify")
        self.run_ralph("PLAN.md", [{}], env_extra={"RALPH_VERIFY": "off"})
        self.assertEqual(self.verify_runs(), 0)

    # --- verdicts ----------------------------------------------------------
    def test_incomplete_task_starts_a_fix_cycle_that_carries_the_reason(self) -> None:
        proc = self.clean("--verify", "always", verify=[
            verdict("TASK 1: DONE", "TASK 2: INCOMPLETE — b.txt has no header line"),
            verdict("TASK 1: DONE", "TASK 2: DONE"),
        ])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("gate 3 FAILED", proc.stdout, self.show(proc))
        self.assertEqual(self.calls_made(), 2, self.show(proc))
        self.assertIn("b.txt has no header line", self.prompt(2))
        self.assertEqual(self.progress(), ["phase-01-setup.md"])

    def test_partial_coverage_fails(self) -> None:
        proc = self.clean("--verify", "always", verify=[verdict("TASK 1: DONE")])
        self.assertIn("gate 3 FAILED", proc.stdout, self.show(proc))
        self.assertRegex(proc.stdout, r"1 of 2", self.show(proc))
        self.assertEqual(self.progress(), [])
        self.assertEqual(proc.returncode, 1)

    def test_verdicts_tolerate_markdown_and_order(self) -> None:
        proc = self.clean("--verify", "always", verify=[
            verdict("Checked the code.", "**TASK 2: DONE**", "- `TASK 1: DONE`"),
        ])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 1, self.show(proc))

    def test_silent_verifier_is_retried_before_blaming_the_code(self) -> None:
        proc = self.clean("--verify", "always", verify=[
            verdict("I will now wait for the tests."), verdict("TASK 1: DONE", "TASK 2: DONE"),
        ])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.verify_runs(), 2, self.show(proc))
        self.assertEqual(self.calls_made(), 1, self.show(proc))   # no implementation fix cycle

    def test_verifier_silent_twice_fails_the_gate(self) -> None:
        proc = self.clean("--verify", "always", verify=[verdict("nothing to say")])
        self.assertIn("gate 3 FAILED", proc.stdout, self.show(proc))
        self.assertGreater(self.calls_made(), 1, self.show(proc))
        self.assertEqual(self.progress(), [])

    def test_crashed_verifier_is_retried(self) -> None:
        proc = self.clean("--verify", "always", verify=[
            {"result": None}, verdict("TASK 1: DONE", "TASK 2: DONE"),
        ])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 1, self.show(proc))

    def test_no_tasks_skips_the_gate(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Notes\n\nJust prose, no tasks.\n"))
        proc = self.run_ralph("PLAN.md", [{"write": {"n.txt": "n"}}], "--verify", "always")
        self.assertEqual(self.verify_runs(), 0, self.show(proc))
        self.assertEqual(proc.returncode, 0, self.show(proc))

    # --- the prompt --------------------------------------------------------
    def test_prompt_numbers_pending_and_done_tasks_but_not_cut_ones(self) -> None:
        self.write("PLAN.md", plan(
            "## Phase 1: Setup\n\n- [x] Create `a.txt`\n- [-] Create `cut.txt`\n- [ ] Create `b.txt`\n"
        ))
        self.need("a.txt", "b.txt")
        self.run_ralph("PLAN.md", [{"write": {"a.txt": "a", "b.txt": "b"}}], "--verify", "always")
        p = self.verify_prompt()
        self.assertIn("TASK 1 — Create a.txt", p)
        self.assertIn("TASK 2 — Create b.txt", p)
        self.assertNotIn("TASK 3", p)
        self.assertNotIn("— Create cut.txt", p)

    def test_prompt_carries_the_gate_2_result(self) -> None:
        self.clean("--verify", "always")
        self.assertRegex(self.verify_prompt(), r"(?is)gate 2.*green")
        self.assertIn("1 passed", self.verify_prompt())

    # --- access ------------------------------------------------------------
    def test_read_only_is_an_option(self) -> None:
        self.clean("--verify", "always", "--verify-access", "read-only")
        args = self.verify_args()
        self.assertNotIn("--dangerously-skip-permissions", args)
        self.assertEqual(args[args.index("--tools") + 1], "Read,Glob,Grep")
        self.assertIn("--strict-mcp-config", args)
        self.assertEqual(args[args.index("--model") + 1], "sonnet")

    def test_shell_access_by_default(self) -> None:
        self.clean("--verify", "always")
        args = self.verify_args()
        self.assertIn("--strict-mcp-config", args)
        self.assertEqual(args[args.index("--model") + 1], "sonnet")
        self.assertNotIn("--dangerously-skip-permissions", args)
        tools = args[args.index("--tools") + 1].split(",")
        want = {"Read", "Glob", "Grep", "Bash"} | ({"PowerShell"} if os.name == "nt" else set())
        self.assertTrue(want <= set(tools), args)
        self.assertIn("--allowedTools", args)

    def test_access_and_model_from_the_environment(self) -> None:
        self.write("PLAN.md", TWO_TASKS)
        self.need("a.txt", "b.txt")
        self.run_ralph("PLAN.md", [{"write": {"a.txt": "a", "b.txt": "b"}}], env_extra={
            "RALPH_VERIFY": "always", "RALPH_VERIFY_ACCESS": "read-only", "RALPH_VERIFY_MODEL": "opus",
        })
        args = self.verify_args()
        self.assertEqual(args[args.index("--tools") + 1], "Read,Glob,Grep")
        self.assertEqual(args[args.index("--model") + 1], "opus")

    def test_implementation_sessions_keep_full_access(self) -> None:
        self.clean("--verify", "always")
        args = json.loads((self.state / "impl-args-1.json").read_text())
        self.assertIn("--dangerously-skip-permissions", args)
        self.assertNotIn("--tools", args)


class VerifierRemembersFailures(RalphCase):
    """0.7.2: a phase that failed in an earlier run is verified on its next run, even in auto."""

    def test_phase_that_failed_before_is_verified_next_run(self) -> None:
        self.write("PLAN.md", TWO_TASKS)
        self.need()   # as in the real case: the suite stays green, only the verifier sees the gap
        incomplete = verdict("TASK 1: INCOMPLETE — missing", "TASK 2: INCOMPLETE — missing")
        verify = [incomplete, incomplete, incomplete, verdict("TASK 1: DONE", "TASK 2: DONE")]
        # run 1: the session writes nothing (a manual step is missing) — the verifier fails it 3 times
        first = self.run_ralph("PLAN.md", [{}, {}, {}, {"write": {"a.txt": "a", "b.txt": "b"}}], verify=verify)
        self.assertEqual(first.returncode, 1, self.show(first))
        self.assertEqual(self.verify_runs(), 3, self.show(first))
        # run 2: a clean first attempt — auto would skip G3, but this phase failed before
        second = self.run_ralph("PLAN.md", [{}, {}, {}, {"write": {"a.txt": "a", "b.txt": "b"}}], verify=verify)
        self.assertEqual(second.returncode, 0, self.show(second))
        self.assertEqual(self.verify_runs(), 4, self.show(second))
        self.assertRegex(second.stdout, r"(?i)failed in an earlier run", self.show(second))
        self.assertEqual(self.progress(), ["phase-01-setup.md"])

    def test_record_is_cleared_once_the_phase_passes(self) -> None:
        self.test_phase_that_failed_before_is_verified_next_run()
        failed = self.proj / ".phases" / ".failed"
        self.assertFalse(failed.exists() and failed.read_text(encoding="utf-8").strip(), "record not cleared")

    def verify_runs(self) -> int:
        c = self.state / "verify-count"
        return int(c.read_text()) if c.exists() else 0


def reply(*lines: str) -> dict:
    """A session's final `result` event whose reply is these lines."""
    return {"subtype": "success", "is_error": False, "result": "\n".join(lines)}


class DiscoveredPerPlan(RalphCase):
    """0.7.2: work discovered in one plan never leaks into another plan's no-gos or decisions."""

    def discovered(self) -> str:
        return (self.proj / ".phases" / "discovered.md").read_text(encoding="utf-8")

    def seed(self, *lines: str) -> None:
        (self.proj / ".phases").mkdir(exist_ok=True)
        (self.proj / ".phases" / "discovered.md").write_text(
            "# Work discovered outside its phase\n\n" + "".join(line + "\n" for line in lines), encoding="utf-8")

    def test_new_items_record_their_plan(self) -> None:
        self.write("A.md", ONE_PHASE)
        self.need()
        self.run_ralph("A.md", [{"write": {"a.txt": "a"},
                                 "result": reply("done", "RALPH-DISCOVERED: the API lacks /health")}])
        self.assertIn("the API lacks /health", self.discovered())
        self.assertRegex(self.discovered(), r"the API lacks /health — found in Phase 1: Setup · plan A\.md on ")

    def test_only_the_plans_own_no_gos_are_copied_into_it(self) -> None:
        self.seed("- [no-go] legacy item without a plan — found in Phase 9: Old on 2026-11-01",
                  "- [no-go] belongs to plan A — found in Phase 1: Setup · plan A.md on 2026-11-02",
                  "- [no-go] belongs to plan B — found in Phase 1: Setup · plan B.md on 2026-11-03")
        self.write("B.md", ONE_PHASE)
        proc = self.run_ralph("B.md", [OK], "--dry-run")
        text = (self.proj / "B.md").read_text(encoding="utf-8")
        self.assertIn("<!-- no-go: belongs to plan B -->", text, self.show(proc))
        self.assertNotIn("belongs to plan A", text)
        self.assertNotIn("legacy item without a plan", text)

    def test_open_items_of_another_plan_are_not_asked_about(self) -> None:
        self.seed("- [open] legacy open item — found in Phase 9: Old on 2026-11-01",
                  "- [open] open in plan A — found in Phase 1: Setup · plan A.md on 2026-11-02")
        self.write("B.md", ONE_PHASE)
        self.need()
        proc = self.run_ralph("B.md", [{"write": {"a.txt": "a"}}])
        self.assertIn("legacy open item", proc.stdout, self.show(proc))
        self.assertNotIn("open in plan A", proc.stdout, self.show(proc))
        self.assertIn("open in plan A", self.discovered())   # kept, untouched, for plan A

    def test_legacy_lines_still_load_and_save(self) -> None:
        self.seed("- [no-go] legacy item without a plan — found in Phase 9: Old on 2026-11-01")
        self.write("B.md", ONE_PHASE)
        self.need()
        self.run_ralph("B.md", [{"write": {"a.txt": "a"}, "result": reply("done", "RALPH-DISCOVERED: something new")}])
        self.assertIn("- [no-go] legacy item without a plan — found in Phase 9: Old on 2026-11-01", self.discovered())
        self.assertIn("something new — found in Phase 1: Setup · plan B.md on", self.discovered())


def load_ralph():
    """Import ralph.py as a module (for unit tests of its helpers)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("ralph_unit", RALPH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["ralph_unit"] = module
    spec.loader.exec_module(module)
    return module


class TestSummary(unittest.TestCase):
    """0.7.3: the progress line shows the runner's real summary, not the last count in any prose."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.summarize = staticmethod(load_ralph().summarize_tests)

    def test_prose_after_the_summary_line_does_not_win(self) -> None:
        text = ("1247 passed, 3 skipped, 11 deselected in 186.64s\n"
                "The 3 skipped are guards that are meant to skip.")
        self.assertEqual(self.summarize(text), ("1247 passed, 3 skipped, 11 deselected in 186.64s", False))

    def test_prose_before_the_summary_line_does_not_win(self) -> None:
        text = "Note: 2 failed earlier, now fixed.\n===== 40 passed, 1 skipped in 9.87s ====="
        self.assertEqual(self.summarize(text), ("40 passed, 1 skipped in 9.87s", False))

    def test_failures_are_reported_as_failures(self) -> None:
        self.assertEqual(self.summarize("FAIL — 4 failed, 54 passed, 1 skipped in 23.18s"),
                         ("4 failed, 54 passed, 1 skipped in 23.18s", True))
        self.assertTrue(self.summarize("1 error in 0.50s")[1])

    def test_zero_failed_is_not_a_failure(self) -> None:
        self.assertEqual(self.summarize("1233 passed, 3 skipped, 0 failed in 186.64s"),
                         ("1233 passed, 3 skipped, 0 failed in 186.64s", False))

    def test_summary_without_a_duration(self) -> None:
        self.assertEqual(self.summarize("PASS — 12 passed"), ("12 passed", False))

    def test_no_counts_at_all(self) -> None:
        self.assertEqual(self.summarize("the runner crashed"), ("finished", False))


class PlanEditKeepsBudget(unittest.TestCase):
    """0.7.4: a [c]hoose plan edit never changes the appetite / no-go lines on its own."""

    PLAN = (
        "# Phases\r\n"
        "<!-- appetite: phases=4 agent-minutes=120 -->\r\n"
        "<!-- no-go: something → no-go: keep it -->\r\n"
        "\r\n"
        "## Phase 1: One\r\n"
        "- [x] T01 — done\r\n"
    )

    def setUp(self) -> None:
        self.ralph = load_ralph()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.plan = self.tmp / "PHASES.md"
        self.plan.write_bytes(self.PLAN.encode())

    def edit(self, text: str) -> bool:
        before = self.plan.read_bytes()
        self.plan.write_bytes(text.encode())
        return self.ralph.restore_meta_lines(self.plan, before)

    def test_a_silent_re_bet_is_undone_and_the_new_phase_kept(self) -> None:
        edited = (self.PLAN.replace("phases=4", "phases=5")
                  + "\r\n## Phase 2: Two\r\n- [ ] T02 — new\r\n")
        self.assertTrue(self.edit(edited))
        text = self.plan.read_bytes().decode()
        self.assertIn("<!-- appetite: phases=4 agent-minutes=120 -->", text)
        self.assertNotIn("phases=5", text)
        self.assertIn("## Phase 2: Two\r\n- [ ] T02 — new", text)
        self.assertEqual(text.index("appetite"), self.PLAN.index("appetite"))

    def test_removed_and_added_meta_lines_are_put_right(self) -> None:
        edited = (self.PLAN.replace("<!-- no-go: something → no-go: keep it -->\r\n", "")
                  .replace("# Phases\r\n", "# Phases\r\n<!-- appetite-override: phases=9 reason=\"x\" -->\r\n"))
        self.assertTrue(self.edit(edited))
        self.assertEqual(self.plan.read_bytes().decode(), self.PLAN)

    def test_an_edit_that_leaves_them_alone_is_untouched(self) -> None:
        edited = self.PLAN + "- [ ] T02 — new\r\n"
        self.assertFalse(self.edit(edited))
        self.assertEqual(self.plan.read_bytes().decode(), edited)

    def test_choose_solution_restores_and_still_plans(self) -> None:
        r = self.ralph
        replies = iter([
            "RALPH-OPTION: plan | Add Phase 2 | details",
            None,   # the apply session: its edit is simulated below
        ])

        def fake_claude(prompt, read_only, timeout=1800):
            reply = next(replies)
            if not read_only:
                self.assertIn("Never add, change or remove the `<!-- appetite", prompt)
                self.plan.write_bytes((self.PLAN.replace("phases=4", "phases=5")
                                       + "\r\n## Phase 2: Two\r\n- [ ] T02 — new\r\n").encode())
                reply = "RALPH-APPLIED: Phase 2 — T02"
            return reply

        answers = iter(["1", "y"])
        r._run_claude_text = fake_claude
        r._ask = lambda _prompt: next(answers)
        r.warn = lambda *_a, **_k: None
        r.log = r.success = r.warn
        item = ["open", "needs a new phase", "Phase 1: One", "2026-11-30", ""]
        cwd = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, cwd)
        self.assertTrue(r.choose_solution(item, self.plan))
        self.assertEqual(item[0], "planned")
        text = self.plan.read_bytes().decode()
        self.assertIn("phases=4", text)
        self.assertIn("## Phase 2: Two", text)


def paid(cost: float, inp: int = 1000, cache_write: int = 2000, cache_read: int = 300_000,
         out: int = 4000, text: str = "done") -> dict:
    """A success result event that reports what the session cost, as Claude Code's does."""
    return {"subtype": "success", "is_error": False, "result": text, "total_cost_usd": cost,
            "usage": {"input_tokens": inp, "cache_creation_input_tokens": cache_write,
                      "cache_read_input_tokens": cache_read, "output_tokens": out}}


class CostCap(RalphCase):
    """0.12.0: --appetite-cost caps the plan's cost (dollars or tokens); every phase reports both."""

    PHASES = ("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n", "## Phase 2: More\n\n- [ ] Create `b.txt`\n")
    CALLS = [{"write": {"a.txt": "a"}, "result": paid(0.5)}, {"write": {"b.txt": "b"}, "result": paid(0.5)}]

    def go(self, *extra: str, appetite: str = "none", answers: str | None = None) -> subprocess.CompletedProcess:
        self.write("PLAN.md", f"# Plan\n\n<!-- appetite: {appetite} -->\n\n" + "\n".join(self.PHASES))
        self.need("a.txt")
        return self.run_ralph("PLAN.md", self.CALLS, *extra, answers=answers)

    # --- re-bet and continue, at a terminal -------------------------------------
    def test_a_re_bet_of_the_plan_cap_continues_the_run(self) -> None:
        proc = self.go("--on-budget", "ask", appetite="cost-usd=0.75", answers="r\n2\nimage towers cost more\n")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 2)
        self.assertIn("New cost cap [$0.75; spent $0.50, projected $1.00]:", proc.stdout, self.show(proc))
        self.assertNotIn("New phases appetite", proc.stdout)      # a cost-only plan is asked for the cost only
        self.assertNotIn("New agent-minutes appetite", proc.stdout)
        self.assertIn("cap $2.00, $1.00 left", proc.stdout)
        self.assertIn('cost-usd=2 reason="image towers cost more"', (self.proj / "PLAN.md").read_text(encoding="utf-8"))

    def test_a_re_bet_replaces_the_command_line_cap_for_the_rest_of_the_run(self) -> None:
        proc = self.go("--appetite-cost", "0.75", "--on-budget", "ask", answers="r\n2\nmore budget\n")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 2)
        self.assertIn("the re-bet replaces --appetite-cost for the rest of this run", proc.stdout, self.show(proc))
        self.assertEqual(proc.stdout.count("APPETITE: the work is about to blow through the budget"), 1)
        self.assertIn("cap $2.00, $1.00 left", proc.stdout)

    def test_a_re_bet_keeps_asking_for_the_limits_the_plan_declares(self) -> None:
        proc = self.go("--on-budget", "ask", appetite="phases=2 cost-usd=0.75",
                       answers="r\n\n2\nmore budget\n")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("New phases appetite [2]:", proc.stdout, self.show(proc))
        self.assertNotIn("New agent-minutes appetite", proc.stdout)
        self.assertEqual(self.calls_made(), 2)

    def test_without_a_cap_every_phase_reports_its_cost_and_the_plan_total(self) -> None:
        proc = self.go()
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(proc.stdout.count("cost: this phase $0.50 · tokens 303k in (300k from cache) · 4k out"), 2,
                         self.show(proc))
        self.assertIn("cost: plan so far $0.50 · tokens 303k in (300k from cache) · 4k out\n", proc.stdout)
        self.assertIn("cost: plan so far $1.00 · tokens 606k in (600k from cache) · 8k out\n", proc.stdout)
        self.assertNotIn("· cap ", proc.stdout)
        self.assertNotIn("cost cap", proc.stdout)

    def test_a_dollar_cap_stops_before_a_phase_projected_to_exceed_it(self) -> None:
        proc = self.go("--appetite-cost", "0.75", "--on-budget", "stop")
        self.assertEqual(proc.returncode, 3, self.show(proc))
        self.assertIn("cost: plan so far $0.50 · tokens 303k in (300k from cache) · 4k out · cap $0.75, $0.25 left",
                      proc.stdout, self.show(proc))
        self.assertIn("projected $1.00 ($0.50 spent + $0.50 per phase x 1 left), the cost cap is $0.75", proc.stdout)
        self.assertEqual(self.calls_made(), 1)   # phase 2 never ran
        self.assertFalse((self.proj / "b.txt").exists())

    def test_a_token_cap_uses_every_token(self) -> None:
        # 1k in + 2k cache write + 300k cache read + 4k out = 307k a phase
        proc = self.go("--appetite-cost", "500k", "--on-budget", "stop")
        self.assertEqual(proc.returncode, 3, self.show(proc))
        self.assertIn("· cap 500k tokens, 193k tokens left", proc.stdout, self.show(proc))
        self.assertIn("projected 614k tokens (307k tokens spent + 307k tokens per phase x 1 left), "
                      "the cost cap is 500k tokens", proc.stdout)
        self.assertIn("cost: this phase $0.50", proc.stdout)   # dollars are still reported

    def test_the_unit_can_be_given_explicitly(self) -> None:
        proc = self.go("--appetite-cost", "650000", "--appetite-cost-unit", "tokens")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("· cap 650k tokens, 36k tokens left", proc.stdout, self.show(proc))

    def test_a_generous_cap_lets_every_phase_run(self) -> None:
        proc = self.go("--appetite-cost", "$5", "--on-budget", "stop")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 2)
        self.assertIn("· cap $5.00, $4.00 left", proc.stdout, self.show(proc))
        self.assertIn("cost $1.00/$5.00", proc.stdout)   # the appetite line at the end

    def test_the_plan_can_declare_the_cap(self) -> None:
        proc = self.go("--on-budget", "stop", appetite="cost-usd=0.75")
        self.assertEqual(proc.returncode, 3, self.show(proc))
        self.assertIn("the cost cap is $0.75", proc.stdout, self.show(proc))

    def test_the_command_line_wins_over_the_plan(self) -> None:
        proc = self.go("--appetite-cost", "5", "--on-budget", "stop", appetite="cost-usd=0.75")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 2)

    def test_bad_values_are_refused(self) -> None:
        for extra, message in ((["--appetite-cost", "2M", "--appetite-cost-unit", "usd"], "k/M suffix"),
                               (["--appetite-cost", "lots"], "not a cost"),
                               (["--appetite-cost-unit", "tokens"], "needs --appetite-cost")):
            proc = self.go(*extra)
            self.assertEqual(proc.returncode, 2, self.show(proc))
            self.assertIn(message, proc.stderr, self.show(proc))
            self.assertEqual(self.calls_made(), 0)


class CostCapRebet(unittest.TestCase):
    """0.12.0: a re-bet can change the cost cap, in the cap's unit, and the plan then carries it."""

    def setUp(self) -> None:
        self.ralph = load_ralph()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.plan = self.tmp / "PHASES.md"
        self.plan.write_text("# Phases\n<!-- appetite: phases=4 tokens=5M -->\n\n## Phase 1: One\n- [ ] T01\n",
                             encoding="utf-8")
        self.ralph.log = self.ralph.success = self.ralph.warn = lambda *_a, **_k: None

    def rebet(self, *answers: str) -> bool:
        replies = iter(answers)
        self.ralph._ask = lambda _prompt: next(replies)
        return self.ralph.rebet(self.plan, self.ralph.read_appetite(self.plan, None, None))

    def test_a_new_token_cap_is_recorded_and_read_back(self) -> None:
        self.assertTrue(self.rebet("", "8M", "Phase 3 needs the image towers"))   # phases, cost, reason
        self.assertIn("tokens=8000000", self.plan.read_text(encoding="utf-8"))
        appetite = self.ralph.read_appetite(self.plan, None, None)
        self.assertEqual((appetite.cost, appetite.cost_unit, appetite.phases), (8_000_000, "tokens", 4))

    def test_an_unreadable_cap_changes_nothing(self) -> None:
        before = self.plan.read_text(encoding="utf-8")
        self.assertFalse(self.rebet("", "plenty", "reason"))
        self.assertEqual(self.plan.read_text(encoding="utf-8"), before)


class CostAndTokens(RalphCase):
    """0.7.5: every session's cost and tokens are reported per phase, kept in the ledger, and totalled."""

    PLAN = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n")

    def ledger_entry(self) -> dict:
        data = json.loads((self.proj / ".phases" / "appetite.json").read_text(encoding="utf-8"))
        (entries,) = data["plans"].values()
        return entries["phase-01-setup.md"]

    def test_a_phase_reports_its_cost_and_tokens(self) -> None:
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}, "result": paid(0.5)}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("engine finished", proc.stdout, self.show(proc))
        self.assertRegex(proc.stdout, r"engine finished \(\+[^)]*\$0\.50\)", self.show(proc))
        self.assertRegex(proc.stdout, r"COMPLETE \([^)]*\$0\.50", self.show(proc))
        self.assertIn("Cost: $0.50 at API prices", proc.stdout, self.show(proc))
        self.assertIn("tokens 303k in (300k from cache) · 4k out", proc.stdout, self.show(proc))

    def resumed_call(self) -> dict:
        """0.11.2: a session resumed after a background task ends with two `result` events.

        Both carry the session's running cost; the second's tokens cover only the resumed part.
        """
        first = dict(paid(2.5, cache_read=4_000_000, out=30000, text="Waiting for the background suite."),
                     type="result", duration_ms=400_000, num_turns=60)
        return {"write": {"a.txt": "a"},
                "events": [first, {"type": "system", "subtype": "init"}],
                "result": dict(paid(2.5, cache_read=169_000, out=1500, text="RALPH-TASK 1 DONE"),
                               duration_ms=13_000, num_turns=1)}

    def test_a_resumed_session_adds_its_tokens_and_keeps_its_cost(self) -> None:
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [self.resumed_call()])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("Cost: $2.50 at API prices", proc.stdout, self.show(proc))
        entry = self.ledger_entry()
        self.assertAlmostEqual(entry["cost_usd"], 2.5)
        self.assertEqual(entry["tokens"], {"input": 2000, "cache_write": 4000, "cache_read": 4_169_000,
                                           "output": 31500})
        self.assertEqual(proc.stdout.count("session started"), 1, self.show(proc))
        self.assertIn("session resumed — a background task the agent started has finished", proc.stdout)

    def test_the_summary_adds_up_a_resumed_session(self) -> None:
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [self.resumed_call()])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        out = subprocess.run([sys.executable, str(RALPH), "--summary"], cwd=self.proj, capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=60,
                             env=dict(os.environ, PYTHONIOENCODING="utf-8")).stdout
        self.assertIn("### Implementation session 1 · success · 6m 53s · 61 turns · $2.50", out)

    def test_fix_cycles_and_the_verifier_add_up(self) -> None:
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        proc = self.run_ralph(
            "PLAN.md",
            [{"write": {"b.txt": "x"}, "result": paid(0.5)}, {"write": {"a.txt": "a"}, "result": paid(0.5)}],
            "--verify", "always",
            verify=[{"result": paid(0.25, text="TASK 1: DONE")}],
        )
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertRegex(proc.stdout, r"COMPLETE \([^)]*\$1\.25", self.show(proc))
        self.assertIn("Cost: $1.25 at API prices", proc.stdout, self.show(proc))
        entry = self.ledger_entry()
        self.assertAlmostEqual(entry["cost_usd"], 1.25)
        self.assertEqual(entry["tokens"], {"input": 3000, "cache_write": 6000, "cache_read": 900_000,
                                           "output": 12000})

    def test_the_ledger_keeps_the_plan_total_across_runs(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n",
                                   "## Phase 2: More\n\n- [ ] Create `b.txt`\n"))
        self.need("a.txt")
        first = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}, "result": paid(0.5)}], "--step")
        self.assertEqual(first.returncode, 0, self.show(first))
        self.need("a.txt", "b.txt")
        (self.state / "count").unlink()
        second = self.run_ralph("PLAN.md", [{"write": {"b.txt": "b"}, "result": paid(0.75)}], "--step")
        self.assertEqual(second.returncode, 0, self.show(second))
        self.assertIn("Cost: $0.75 at API prices", second.stdout, self.show(second))
        self.assertIn("$1.25 on this plan so far", second.stdout, self.show(second))

    def test_a_session_that_reports_no_usage_prints_no_cost(self) -> None:
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertNotIn("Cost:", proc.stdout, self.show(proc))
        self.assertNotRegex(proc.stdout, r"\$\d", self.show(proc))   # "$HOME/..." in a command is fine


class ScopeCheck(RalphCase):
    """0.7.6: a warning gate for protected files and files outside the areas the phase names."""

    AREAS = plan(
        "## Phase 1: App\n\n- [ ] T01 — Build the app\n"
        "      Arquivos: `src/app/main.py`\n"
        "      Testes: `tests/test_main.py::test_runs` — it runs\n"
    )

    def test_a_protected_file_warns_but_the_phase_completes(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n"))
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a", ".env": "SECRET=1",
                                                     ".env.example": "SECRET="}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("COMPLETE", proc.stdout, self.show(proc))
        self.assertIn("scope check: WARNING — 1 file(s)", proc.stdout, self.show(proc))
        self.assertIn("! .env  (protected)", proc.stdout, self.show(proc))
        self.assertNotIn("! .env.example", proc.stdout, self.show(proc))
        self.assertIn("Scope warnings (1)", proc.stdout, self.show(proc))
        log = (self.proj / ".phases" / "logs" / "phase-01-setup.log").read_text(encoding="utf-8")
        self.assertIn("[scope check] 1 file(s)", log)

    def test_files_outside_the_named_areas_warn(self) -> None:
        self.write("PLAN.md", self.AREAS)
        self.need("src/app/main.py")
        proc = self.run_ralph("PLAN.md", [{"write": {
            "src/app/main.py": "x", "src/app/util.py": "y", "tests/conftest.py": "z", "docs/notes.md": "n",
            "tests/test_main.py": "def test_runs():\n    pass\n",
        }}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("! docs/notes.md  (outside the areas the phase names)", proc.stdout, self.show(proc))
        self.assertIn("scope check: WARNING — 1 file(s)", proc.stdout, self.show(proc))
        self.assertIn("areas the phase names: src/app/main.py, tests/test_main.py", proc.stdout)

    def test_changes_inside_the_areas_pass_quietly(self) -> None:
        self.write("PLAN.md", self.AREAS)
        self.need("src/app/main.py")
        proc = self.run_ralph("PLAN.md", [{"write": {"src/app/main.py": "x", "tests/test_main.py": "def test_runs():\n    pass\n"}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("scope check: every change is inside the phase's areas", proc.stdout, self.show(proc))
        self.assertNotIn("Scope warnings", proc.stdout, self.show(proc))

    def test_the_prompt_names_the_areas_and_the_protected_files(self) -> None:
        self.write("PLAN.md", self.AREAS)
        self.need("src/app/main.py")
        self.run_ralph("PLAN.md", [{"write": {"src/app/main.py": "x"}}])
        prompt = self.prompt(1)
        self.assertIn("## Scope", prompt)
        self.assertIn("This phase works in: `src/app/main.py`, `tests/test_main.py`", prompt)
        self.assertIn("`.env`", prompt)

    def test_the_plan_adds_protected_paths_without_touching_the_appetite(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n")
                   .replace("<!-- appetite: none -->", "<!-- appetite: none -->\n<!-- protected: migrations/ -->"))
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a", "migrations/001.sql": "--"}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("Appetite: none", proc.stdout, self.show(proc))
        self.assertIn("! migrations/001.sql  (protected)", proc.stdout, self.show(proc))

    def test_a_phase_that_names_a_protected_path_may_change_it(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Agents\n\n- [ ] T01 — Add the agent\n"
                                   "  - **Files**: `.claude/agents/`\n"))
        self.need(".claude/agents/test-runner.md")
        proc = self.run_ralph("PLAN.md", [{"write": {".claude/agents/test-runner.md": "x"}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertNotIn("WARNING", proc.stdout, self.show(proc))

    def test_a_failed_phase_is_checked_too(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n"))
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"CLAUDE.md": "changed"}}], "--no-verify")
        self.assertEqual(proc.returncode, 1, self.show(proc))
        self.assertIn("! CLAUDE.md  (protected)", proc.stdout, self.show(proc))

    def test_off_turns_it_off(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n"))
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a", ".env": "S=1"}}], "--scope-check", "off")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertNotIn("scope check", proc.stdout, self.show(proc))
        self.assertNotIn("## Scope", self.prompt(1))


class ScopeDeny(RalphCase):
    """0.13.0: --scope-check deny also blocks Edit/Write of protected files during the sessions."""

    PLAN = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n")

    def impl_args(self, n: int = 1) -> list[str]:
        return json.loads((self.state / f"impl-args-{n}.json").read_text())

    def blocked(self) -> list[str]:
        f = self.state / "blocked.txt"
        return [ln.split("\t", 1)[0] for ln in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []

    def run_deny(self, writes: dict, *extra: str, plan_text: str | None = None, plan_rel: str = "PLAN.md",
                 env_extra: dict | None = None) -> subprocess.CompletedProcess:
        self.write(plan_rel, plan_text or self.PLAN)
        self.need("a.txt")
        return self.run_ralph(plan_rel, [{"write": writes}], *extra, env_extra=env_extra)

    def test_off_by_default(self) -> None:
        proc = self.run_deny({"a.txt": "a", ".env": "S=1"})
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertNotIn("--settings", self.impl_args())
        self.assertTrue((self.proj / ".env").exists())
        self.assertIn("! .env  (protected)", proc.stdout, self.show(proc))
        self.assertNotIn("Scope check: deny", proc.stdout)
        self.assertNotIn("blocked in this session", self.prompt(1))
        self.assertFalse((self.proj / ".phases" / "protect-settings.json").exists())

    def test_deny_blocks_protected_writes_and_lets_the_rest_through(self) -> None:
        proc = self.run_deny({"a.txt": "a", ".env": "S=1", ".env.example": "S=", "CLAUDE.md": "x",
                              "src/app.py": "y"}, "--scope-check", "deny")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("COMPLETE", proc.stdout, self.show(proc))
        self.assertIn("--settings", self.impl_args())
        self.assertEqual(sorted(self.blocked()), [".env", "CLAUDE.md"])
        self.assertFalse((self.proj / ".env").exists())
        self.assertFalse((self.proj / "CLAUDE.md").exists())
        for rel in ("a.txt", ".env.example", "src/app.py"):
            self.assertTrue((self.proj / rel).exists(), rel)
        self.assertIn("Scope check: deny", proc.stdout, self.show(proc))
        self.assertIn("blocked 2 edit(s) of protected files", proc.stdout, self.show(proc))
        self.assertIn("✋ .env", proc.stdout, self.show(proc))
        self.assertIn("blocked in this session", self.prompt(1))
        log = (self.proj / ".phases" / "logs" / "phase-01-setup.log").read_text(encoding="utf-8")
        self.assertIn("[scope check] blocked 2 edit(s)", log)
        reason = (self.state / "blocked.txt").read_text(encoding="utf-8")
        self.assertIn("this phase does not name it", reason)

    def test_a_phase_that_names_a_protected_path_may_write_it(self) -> None:
        text = plan("## Phase 1: Agents\n\n- [ ] T01 — Add the agent and `a.txt`\n"
                    "  - **Files**: `.claude/agents/`, `a.txt`\n")
        proc = self.run_deny({"a.txt": "a", ".claude/agents/runner.md": "x", ".claude/settings.json": "{}"},
                             "--scope-check", "deny", plan_text=text)
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertTrue((self.proj / ".claude/agents/runner.md").exists())
        self.assertEqual(self.blocked(), [".claude/settings.json"])

    def test_the_plan_may_be_written_but_the_spec_next_to_it_may_not(self) -> None:
        rel = ".spec/features/x/PHASES.md"
        proc = self.run_deny({"a.txt": "a", rel: self.PLAN.replace("- [ ]", "- [x]"),
                              ".spec/features/x/SPEC.md": "changed"},
                             "--scope-check", "deny", plan_rel=rel)
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.blocked(), [".spec/features/x/SPEC.md"])

    def test_env_turns_it_on_and_the_verifier_gets_no_hook(self) -> None:
        proc = self.run_deny({"a.txt": "a", "AGENTS.md": "x"}, "--verify", "always",
                             env_extra={"RALPH_SCOPE_CHECK": "deny"})
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.blocked(), ["AGENTS.md"])
        verify = json.loads((self.state / "verify-args-1.json").read_text())
        self.assertNotIn("--settings", verify)

    def test_an_invalid_value_stops_before_any_session(self) -> None:
        proc = self.run_deny({"a.txt": "a"}, env_extra={"RALPH_SCOPE_CHECK": "block"})
        self.assertEqual(proc.returncode, 1, self.show(proc))
        self.assertIn("use warn, deny or off", proc.stdout + proc.stderr)
        self.assertEqual(self.calls_made(), 0)


class ProtectHook(unittest.TestCase):
    """0.13.0: `ralph.py --protect-hook RULES`, the PreToolUse hook itself."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ralph-hook-"))
        self.root = self.tmp / "proj"
        (self.root / ".phases").mkdir(parents=True)   # ralph writes the rules there before any session
        self.rules = self.tmp / "rules.json"
        self.rules.write_text(json.dumps({"root": str(self.root), "plan": "PLAN.md",
                                          "protected": [".env", ".env.*", "CLAUDE.md", "db/"],
                                          "areas": ["db/migrations/"]}), encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def hook(self, payload: object, rules: Path | None = None) -> subprocess.CompletedProcess:
        text = payload if isinstance(payload, str) else json.dumps(payload)
        return subprocess.run([sys.executable, str(RALPH), "--protect-hook", str(rules or self.rules)],
                              input=text, capture_output=True, text=True, encoding="utf-8", timeout=60)

    def call(self, path: str, tool: str = "Write", key: str = "file_path") -> subprocess.CompletedProcess:
        return self.hook({"tool_name": tool, "tool_input": {key: path}, "cwd": str(self.root)})

    def test_blocks_a_protected_file_by_absolute_or_relative_path(self) -> None:
        for path in (str(self.root / ".env"), ".env", str(self.root / "sub" / ".env.local")):
            proc = self.call(path)
            self.assertEqual(proc.returncode, 2, path)
            self.assertIn("protected file", proc.stderr)
        blocks = (self.root / ".phases" / "protect-blocks.log").read_text(encoding="utf-8").splitlines()
        self.assertEqual(blocks, ["Write\t.env", "Write\t.env", "Write\tsub/.env.local"])

    def test_allows_templates_the_plan_named_areas_and_ordinary_files(self) -> None:
        for path in (".env.example", "PLAN.md", "db/migrations/001.sql", "src/app.py"):
            self.assertEqual(self.call(path).returncode, 0, path)
        self.assertEqual(self.call("db/seed.sql", tool="Edit").returncode, 2)
        self.assertEqual(self.call("CLAUDE.md", tool="NotebookEdit", key="notebook_path").returncode, 2)

    def test_allows_paths_outside_the_project_and_calls_without_a_path(self) -> None:
        self.assertEqual(self.call(str(self.tmp / ".env")).returncode, 0)
        self.assertEqual(self.hook({"tool_name": "Write", "tool_input": {}}).returncode, 0)

    def test_a_hook_that_cannot_read_its_input_lets_the_call_through(self) -> None:
        proc = self.hook("not json")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("the call is allowed", proc.stderr)
        self.assertEqual(self.hook({"tool_name": "Write"}, rules=self.tmp / "missing.json").returncode, 0)


class StrictMcp(RalphCase):
    """0.7.7: --strict-mcp limits the implementation sessions' MCP servers; off by default."""

    PLAN = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n")

    def impl_args(self) -> list[str]:
        return json.loads((self.state / "impl-args-1.json").read_text())

    def run_one(self, *extra: str, env_extra: dict | None = None) -> subprocess.CompletedProcess:
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        env = {"RALPH_STRICT_MCP": "", **(env_extra or {})}   # independent of the caller's shell
        return self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], *extra, env_extra=env)

    def test_off_by_default(self) -> None:
        proc = self.run_one("--verify", "always")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertNotIn("--strict-mcp-config", self.impl_args())
        self.assertFalse(any(a.startswith("--mcp-config") for a in self.impl_args()))
        self.assertIn("MCP: sessions load every MCP server", proc.stdout, self.show(proc))
        verify = json.loads((self.state / "verify-args-1.json").read_text())
        self.assertIn("--strict-mcp-config", verify)

    def test_strict_loads_no_servers(self) -> None:
        proc = self.run_one("--strict-mcp")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("--strict-mcp-config", self.impl_args())
        self.assertFalse(any(a.startswith("--mcp-config") for a in self.impl_args()))
        self.assertIn("MCP: strict — implementation sessions load no MCP servers", proc.stdout)

    def test_mcp_config_implies_strict_and_is_passed(self) -> None:
        self.write(".mcp.json", '{"mcpServers": {}}')
        proc = self.run_one("--mcp-config", ".mcp.json")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        args = self.impl_args()
        self.assertIn("--strict-mcp-config", args)
        self.assertIn("--mcp-config=.mcp.json", args)
        self.assertIn("only the servers in .mcp.json", proc.stdout, self.show(proc))

    def test_env_turns_it_on(self) -> None:
        proc = self.run_one(env_extra={"RALPH_STRICT_MCP": "1"})
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("--strict-mcp-config", self.impl_args())

    def test_a_missing_config_stops_before_any_session(self) -> None:
        proc = self.run_one("--mcp-config", "nope.json")
        self.assertEqual(proc.returncode, 1, self.show(proc))
        self.assertIn("no such file: nope.json", proc.stdout + proc.stderr)
        self.assertEqual(self.calls_made(), 0)


def tool(tid: str, name: str, **inp: str) -> dict:
    return {"type": "assistant", "parent_tool_use_id": None,
            "message": {"content": [{"type": "tool_use", "id": tid, "name": name, "input": inp}]}}


def tool_result(tid: str, text: str, error: bool = False) -> dict:
    return {"type": "user", "parent_tool_use_id": None, "message": {"content": [
        {"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": error}]}}


class SessionSummaryCommand(RalphCase):
    """0.8.0: --summary reads the .jsonl event streams; fix cycles append instead of overwriting."""

    PLAN = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n- [ ] Create `b.txt`\n")

    def run_fixed_phase(self) -> subprocess.CompletedProcess:
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        first = {
            "write": {"b.txt": "x"},
            "events": [tool("t1", "Write", file_path="b.txt"),
                       tool("t2", "Bash", command="python -m pytest -q"),
                       tool_result("t2", "1 failed, 2 passed in 0.5s", error=True),
                       tool("t3", "Bash", command="ls missing"),
                       tool_result("t3", "No such file", error=True)],
            "say": ["RALPH-TASK 1 START"],
            "result": dict(paid(0.5, text="RALPH-DISCOVERED: an endpoint is missing"),
                           duration_ms=65000, num_turns=12),
        }
        second = {
            "write": {"a.txt": "a"},
            "events": [tool("t4", "Edit", file_path=str(self.proj / "a.txt"))],
            "say": ["RALPH-FIX: create a.txt", "RALPH-TASK 1 DONE"],
            "result": dict(paid(0.25, text="All done."), duration_ms=30000, num_turns=5),
        }
        proc = self.run_ralph("PLAN.md", [first, second], "--verify", "always",
                              verify=[{"result": dict(paid(0.1, text="TASK 1: DONE\nTASK 2: INCOMPLETE — b.txt is empty"),
                                                      duration_ms=9000, num_turns=3)},
                                      {"result": paid(0.1, text="TASK 1: DONE\nTASK 2: DONE")}])
        return proc

    def summary(self, *extra: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(RALPH), "--summary", *extra], cwd=self.proj, capture_output=True, check=False,
            text=True, encoding="utf-8", errors="replace", timeout=60,
            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )

    def test_every_session_of_the_phase_is_summarized(self) -> None:
        run = self.run_fixed_phase()
        self.assertRegex(run.stdout, r'What each session did: .*ralph\.py"? --summary', self.show(run))
        jsonl = (self.proj / ".phases" / "logs" / "phase-01-setup.jsonl").read_text(encoding="utf-8")
        self.assertEqual(jsonl.count('"ralph_session"'), 3)   # fix cycles appended, not overwrote

        proc = self.summary()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = proc.stdout
        self.assertIn("## Phase 1: Setup", out)
        self.assertIn("### Implementation session 1 · success · 1m 5s · 12 turns · $0.50", out)
        self.assertIn("### Implementation session 2 · success · 30s · 5 turns · $0.25", out)
        self.assertIn("- Files edited (1): `b.txt`", out)
        self.assertIn("- Files edited (1): `a.txt`", out)   # absolute path shown relative to the project
        self.assertIn("- Test runs: 1 (1 red); last: 1 failed, 2 passed in 0.5s (red) from `python -m pytest -q`", out)
        self.assertIn("- Shell commands that failed (1): `ls missing`", out)
        self.assertIn("- RALPH-DISCOVERED: an endpoint is missing", out)
        self.assertIn("- RALPH-FIX: create a.txt", out)
        self.assertIn("- Tasks: 1 started, 0 done", out)
        self.assertIn("### Verifier after attempt 2 · success · 9s · 3 turns · $0.10", out)
        self.assertIn("### Verifier after attempt 3 · success · $0.10", out)
        self.assertIn("- TASK 2: INCOMPLETE — b.txt is empty", out)
        # The INCOMPLETE verdict started a third attempt (the fake engine repeats its last call).
        self.assertIn("### Implementation session 3 ·", out)
        self.assertIn("3 implementation and 2 verifier session(s)", out)
        self.assertIn("$1.20", out)
        self.assertIn("- TASK 2: INCOMPLETE — b.txt is empty", (self.proj / ".phases" / "summary.md")
                      .read_text(encoding="utf-8"))

    def test_one_phase_and_a_missing_phase(self) -> None:
        self.run_fixed_phase()
        self.assertEqual(self.summary("1").returncode, 0)
        missing = self.summary("7")
        self.assertEqual(missing.returncode, 1)
        self.assertIn("No session logs for phase 7", missing.stdout + missing.stderr)

    def test_no_logs_at_all(self) -> None:
        proc = self.summary()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("No session logs for any phase", proc.stdout + proc.stderr)
        self.assertEqual(self.calls_made(), 0)


class ImplementationModel(RalphCase):
    """0.7.8: --model / RALPH_MODEL for implementation sessions and fix cycles; verifier unchanged."""

    PLAN = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n")

    def args(self, role: str, n: int = 1) -> list[str]:
        return json.loads((self.state / f"{role}-args-{n}.json").read_text())

    def model_of(self, role: str, n: int = 1) -> str | None:
        a = self.args(role, n)
        return a[a.index("--model") + 1] if "--model" in a else None

    def run_one(self, calls: list[dict], *extra: str, env_extra: dict | None = None) -> subprocess.CompletedProcess:
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        env = {"RALPH_MODEL": "", "RALPH_VERIFY_MODEL": "", **(env_extra or {})}
        return self.run_ralph("PLAN.md", calls, *extra, env_extra=env)

    def test_no_model_flag_by_default(self) -> None:
        proc = self.run_one([{"write": {"a.txt": "a"}}], "--verify", "always")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIsNone(self.model_of("impl"))
        self.assertEqual(self.model_of("verify"), "sonnet")
        self.assertIn("Model: Claude Code default (implementation) · sonnet (gate 3 verifier)", proc.stdout)

    def test_model_reaches_every_attempt_but_not_the_verifier(self) -> None:
        proc = self.run_one([{"write": {"b.txt": "x"}}, {"write": {"a.txt": "a"}}],
                            "--model", "opus", "--verify", "always")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.model_of("impl", 1), "opus")
        self.assertEqual(self.model_of("impl", 2), "opus")
        self.assertEqual(self.model_of("verify"), "sonnet")
        self.assertIn("Model: opus (implementation) · sonnet (gate 3 verifier)", proc.stdout)

    def test_env_sets_it(self) -> None:
        proc = self.run_one([{"write": {"a.txt": "a"}}], env_extra={"RALPH_MODEL": "claude-opus-5-5"})
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.model_of("impl"), "claude-opus-5-5")

    def test_choose_sessions_get_it_too(self) -> None:
        r = load_ralph()
        r.MODEL = ""
        self.assertEqual(r.session_model_args(), [])
        r.MODEL = "opus"
        self.assertEqual(r.session_model_args(), ["--model", "opus"])


class SessionMcpArgs(unittest.TestCase):
    def setUp(self) -> None:
        self.ralph = load_ralph()

    def test_choose_sessions_share_the_flags(self) -> None:
        r = self.ralph
        r.STRICT_MCP, r.MCP_CONFIGS = False, []
        self.assertEqual(r.session_mcp_args(), [])
        r.STRICT_MCP, r.MCP_CONFIGS = True, ["a.json", "b.json"]
        self.assertEqual(r.session_mcp_args(),
                         ["--strict-mcp-config", "--mcp-config=a.json", "--mcp-config=b.json"])


class NamedTests(RalphCase):
    """0.9.0: gate 2b — every test the phase names for a pending task must exist."""

    PLAN = plan(
        "## Phase 1: Rules\n\n"
        "- [ ] **Task:** Reject a duplicate version\n"
        "  - **Acceptance criteria:**\n"
        "    - a duplicate fails\n"
        "  - **Feature tests:**\n"
        "    - `test_version_unique`: a duplicate `version_number` fails.\n"
        "    - test_version_listed: bare names count too\n"
        "  - **Traces:** US-1\n"
        "- [x] **Task:** Done earlier\n"
        "  - **Feature tests:** `test_old_thing`\n"
    )
    GOOD = "def test_version_unique():\n    pass\n\n\nasync def test_version_listed():\n    pass\n"

    def run_with(self, calls: list[dict], *extra: str) -> subprocess.CompletedProcess:
        self.write("PLAN.md", self.PLAN)
        self.need("src.txt")
        return self.run_ralph("PLAN.md", calls, *extra, env_extra={"RALPH_TEST_NAMES": ""})

    def test_all_named_tests_exist(self) -> None:
        proc = self.run_with([{"write": {"src.txt": "x", "tests/test_rules.py": self.GOOD}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("gate 2b PASSED — all 2 test(s) the plan names exist", proc.stdout, self.show(proc))
        self.assertEqual(self.calls_made(), 1)

    def test_a_missing_test_starts_a_fix_cycle_that_names_it(self) -> None:
        first = {"write": {"src.txt": "x", "tests/test_rules.py": "def test_version_unique():\n    pass\n"}}
        second = {"write": {"tests/test_rules.py": self.GOOD}}
        proc = self.run_with([first, second])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("gate 2b FAILED — 1 of 2 test(s) the plan names do not exist", proc.stdout, self.show(proc))
        self.assertIn("test `test_version_listed` (task 1: Reject a duplicate version)", proc.stdout)
        self.assertEqual(self.calls_made(), 2)
        retry = self.prompt(2)
        self.assertIn("This is a fix cycle", retry)
        self.assertIn("test `test_version_listed`", retry)
        self.assertIn("rename it to the plan's name", retry)
        log = (self.proj / ".phases" / "logs" / "phase-01-rules.log").read_text(encoding="utf-8")
        self.assertIn("COMPLETE", proc.stdout)
        self.assertNotIn("test_old_thing", proc.stdout)   # [x] tasks are not checked
        self.assertIsInstance(log, str)

    def test_still_missing_after_the_retries_fails_the_phase(self) -> None:
        proc = self.run_with([{"write": {"src.txt": "x"}}], "--no-verify")
        self.assertEqual(proc.returncode, 1, self.show(proc))
        self.assertIn("FAILED after 3 attempts", proc.stdout, self.show(proc))
        self.assertEqual(self.calls_made(), 3)

    def test_warn_reports_and_goes_on(self) -> None:
        proc = self.run_with([{"write": {"src.txt": "x"}}], "--test-names", "warn")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("gate 2b: WARNING — 2 of 2 test(s)", proc.stdout, self.show(proc))
        self.assertIn("Named tests missing (1 phase(s))", proc.stdout, self.show(proc))
        self.assertEqual(self.calls_made(), 1)

    def test_off_skips_it(self) -> None:
        proc = self.run_with([{"write": {"src.txt": "x"}}], "--test-names", "off")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertNotIn("gate 2b", proc.stdout, self.show(proc))

    def test_the_prompt_asks_for_the_plans_names(self) -> None:
        self.run_with([{"write": {"src.txt": "x", "tests/test_rules.py": self.GOOD}}])
        self.assertIn("Name every test exactly as the phase lists it", self.prompt(1))


# A pytest stand-in for the baseline tests: every id listed in fails.txt fails, with pytest's own
# short-summary lines (`FAILED <id> - <reason>`) and summary line; 5 other tests pass.
FAKE_PYTEST = r'''
import sys
from pathlib import Path
f = Path("fails.txt")
fails = [l.strip() for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
for t in fails:
    print(f"FAILED {t} - AssertionError: boom")
print((f"{len(fails)} failed, " if fails else "") + "5 passed in 0.12s")
sys.exit(1 if fails else 0)
'''


class GateTwoBaseline(RalphCase):
    """0.11.0: tests that already fail before a phase are a baseline; only new failures fail it."""

    PLAN = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n", "## Phase 2: More\n\n- [ ] Create `b.txt`\n")
    OLD = "tests/test_age.py::test_pending_table"

    def setUp(self) -> None:
        super().setUp()
        (self.proj / "fake_pytest.py").write_text(FAKE_PYTEST, encoding="utf-8")
        self.write("PLAN.md", self.PLAN)

    def fails(self, *ids: str) -> None:
        (self.proj / "fails.txt").write_text("\n".join(ids), encoding="utf-8")

    def run_step(self, calls: list[dict], *extra: str, git: bool = False) -> subprocess.CompletedProcess:
        return self.run_ralph("PLAN.md", calls, "--step", "--no-verify", *extra, git=git,
                              test_cmd=f'"{sys.executable}" fake_pytest.py',
                              env_extra={"RALPH_BASELINE": "", "RALPH_TEST_NAMES": "off"})

    def baseline_file(self) -> dict:
        return json.loads((self.proj / ".phases" / "baseline.json").read_text(encoding="utf-8"))

    def test_a_pre_existing_failure_warns_and_the_phase_passes(self) -> None:
        self.fails(self.OLD)
        proc = self.run_step([{"write": {"a.txt": "a"}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("Gate 2 baseline: 1 test(s) already fail before phase 1", proc.stdout, self.show(proc))
        self.assertIn(self.OLD, proc.stdout)
        self.assertIn("gate 2 PASSED — red only on 1 test(s) that already failed before this run", proc.stdout)
        self.assertIn("COMPLETE", proc.stdout)
        self.assertEqual(self.calls_made(), 1)   # no fix cycle for an old failure
        self.assertIn("1 test(s) still fail that already failed before this run", proc.stdout)
        self.assertEqual(self.baseline_file()["failures"], [self.OLD])

    def test_a_new_failure_fails_the_phase_and_the_fix_cycle_is_told_which(self) -> None:
        self.fails(self.OLD)
        new = "tests/test_orders.py::test_total"
        proc = self.run_step([
            {"write": {"a.txt": "a", "fails.txt": f"{self.OLD}\n{new}"}},
            {"write": {"fails.txt": self.OLD}},
        ])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("gate 2 FAILED — the suite is red: 1 new failure(s)", proc.stdout, self.show(proc))
        self.assertEqual(self.calls_made(), 2)
        retry = self.prompt(2)
        self.assertIn(f"These tests fail now and did not fail before this phase — fix them:\n- {new}", retry)
        self.assertIn("leave them as they are, and do not edit them to make the suite pass", retry)
        self.assertIn(f"- {self.OLD}", retry.split("leave them as they are")[1])

    def test_a_fixed_test_drops_out_of_the_baseline(self) -> None:
        self.fails(self.OLD)
        proc = self.run_step([{"write": {"a.txt": "a", "fails.txt": ""}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("gate 2: 1 test(s) that failed before this run now pass", proc.stdout, self.show(proc))
        self.assertEqual(self.baseline_file()["failures"], [])
        self.assertNotIn("still fail that already failed", proc.stdout)

    def test_off_keeps_the_old_behaviour(self) -> None:
        self.fails(self.OLD)
        proc = self.run_step([{"write": {"a.txt": "a"}}], "--baseline", "off")
        self.assertEqual(proc.returncode, 1, self.show(proc))
        self.assertNotIn("Gate 2 baseline", proc.stdout, self.show(proc))
        self.assertIn("gate 2 FAILED — the suite is red", proc.stdout)
        self.assertEqual(self.calls_made(), 3)

    def test_an_unknown_runner_gets_no_baseline(self) -> None:
        # check.py prints "FAILED: missing ..." — not pytest's summary lines, so nothing can be named
        self.need("a.txt")
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], "--step", "--no-verify",
                              env_extra={"RALPH_BASELINE": "", "RALPH_TEST_NAMES": "off"})
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("ralph cannot tell which tests fail", proc.stdout, self.show(proc))

    def test_a_step_run_reuses_the_baseline_while_git_is_unchanged(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("git not installed")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t")
        self.fails(self.OLD)
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "init"]):
            subprocess.run(["git", *args], cwd=self.proj, env=env, check=True, capture_output=True)
        first = self.run_step([{"write": {"a.txt": "a"}}], git=True)
        self.assertEqual(first.returncode, 0, self.show(first))
        self.assertIn("Gate 2 baseline: running", first.stdout, self.show(first))
        (self.state / "count").unlink()
        second = self.run_step([{"write": {"b.txt": "b"}}], git=True)
        self.assertEqual(second.returncode, 0, self.show(second))
        self.assertIn("Gate 2 baseline: reused from", second.stdout, self.show(second))
        self.assertIn("red only on 1 test(s) that already failed", second.stdout)

    # --- 0.11.1 ---------------------------------------------------------------
    def git_init(self) -> dict:
        if shutil.which("git") is None:
            self.skipTest("git not installed")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t")
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "init"]):
            subprocess.run(["git", *args], cwd=self.proj, env=env, check=True, capture_output=True)
        return env

    def git(self, *args: str, env: dict | None = None) -> str:
        return subprocess.run(["git", *args], cwd=self.proj, env=env, check=True, capture_output=True,
                              text=True, encoding="utf-8").stdout

    def test_a_saved_log_keeps_the_baseline(self) -> None:
        self.fails(self.OLD)
        self.git_init()
        first = self.run_step([{"write": {"a.txt": "a"}}], git=True)
        self.assertEqual(first.returncode, 0, self.show(first))
        self.write(".spec/logs/phase01-log.txt", "the pasted terminal log\n")
        (self.state / "count").unlink()
        second = self.run_step([{"write": {"b.txt": "b"}}], git=True)
        self.assertEqual(second.returncode, 0, self.show(second))
        self.assertIn("Gate 2 baseline: reused from", second.stdout, self.show(second))

    def test_committing_a_log_keeps_the_baseline(self) -> None:
        self.fails(self.OLD)
        env = self.git_init()
        first = self.run_step([{"write": {"a.txt": "a"}}], git=True)
        self.assertEqual(first.returncode, 0, self.show(first))
        self.write(".spec/logs/phase01-log.txt", "the pasted terminal log\n")
        self.git("add", ".spec", env=env)
        self.git("commit", "-q", "-m", "log", env=env)
        (self.state / "count").unlink()
        second = self.run_step([{"write": {"b.txt": "b"}}], git=True)
        self.assertIn("Gate 2 baseline: reused from", second.stdout, self.show(second))

    def test_a_code_change_outside_ralph_retakes_the_baseline(self) -> None:
        self.fails(self.OLD)
        self.git_init()
        first = self.run_step([{"write": {"a.txt": "a"}}], git=True)
        self.assertEqual(first.returncode, 0, self.show(first))
        self.write("src/app.py", "x = 1\n")
        (self.state / "count").unlink()
        second = self.run_step([{"write": {"b.txt": "b"}}], git=True)
        self.assertIn("Gate 2 baseline: running", second.stdout, self.show(second))

    def test_files_changed_before_the_phase_stay_out_of_its_commit(self) -> None:
        self.fails()
        env = self.git_init()
        self.write(".spec/logs/phase01-log.txt", "the pasted terminal log\n")
        self.write("PLAN.md", self.PLAN + "\n<!-- edited by hand -->\n")
        proc = self.run_step([{"write": {"a.txt": "a", "src/new.py": "y = 2\n"}}], git=True)
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("Left out of the commit — changed before this phase started (2):", proc.stdout,
                      self.show(proc))
        committed = self.git("show", "--name-only", "--format=", "HEAD", env=env).split()
        self.assertEqual(sorted(committed), ["a.txt", "src/new.py"])
        still = self.git("status", "--porcelain", "--untracked-files=all", env=env)
        self.assertIn("PLAN.md", still)
        self.assertIn(".spec/logs/phase01-log.txt", still)

    def test_the_next_command_runs_this_ralph_with_forward_slashes(self) -> None:
        self.fails()
        proc = self.run_step([{"write": {"a.txt": "a"}}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertNotIn("python ralph.py", proc.stdout, self.show(proc))
        line = next(l for l in proc.stdout.splitlines() if "--step --input PLAN.md" in l)
        self.assertRegex(line, r'ralph\.py"? --step --input PLAN\.md --no-git$')
        self.assertNotIn("\\", line)
        self.assertIn("--summary", proc.stdout)


class FailingTestsParsing(unittest.TestCase):
    def setUp(self) -> None:
        self.ralph = load_ralph()

    def test_pytest_summary_lines(self) -> None:
        out = ("FAILED tests/a.py::test_x - AssertionError: no\n"
               "FAILED tests/a.py::test_p[case one] - ValueError\n"
               "ERROR tests/b.py - ImportError: nope\n"
               "== 2 failed, 9 passed, 1 error in 3.10s ==\n")
        self.assertEqual(self.ralph.failing_tests(out),
                         {"tests/a.py::test_x", "tests/a.py::test_p[case one]", "tests/b.py"})

    def test_counts_that_do_not_add_up_give_none(self) -> None:
        out = "FAILED tests/a.py::test_x - boom\n3 failed, 1 passed in 0.5s\n"
        self.assertIsNone(self.ralph.failing_tests(out))

    def test_other_runners_give_none(self) -> None:
        self.assertIsNone(self.ralph.failing_tests("FAILED: missing a.txt\n"))
        self.assertIsNone(self.ralph.failing_tests("Tests: 2 failed, 5 passed\n"))


class NamedTestsParsing(unittest.TestCase):
    def setUp(self) -> None:
        self.ralph = load_ralph()

    def test_plan_format_with_paths(self) -> None:
        text = ("- [ ] T01 — Build it\n      Arquivos: `src/a.py`\n"
                "      Testes: `tests/test_a.py::test_builds` — it builds\n"
                "- [ ] T02 — Other\n      Testes: `tests/test_b.py` — file only\n"
                "- [-] T03 — Cut\n      Testes: `tests/test_c.py::test_cut`\n")
        self.assertEqual(self.ralph.named_tests(text), [
            (1, "T01 — Build it", ["test_builds"], ["tests/test_a.py"]),
            (2, "T02 — Other", [], ["tests/test_b.py"]),
        ])

    def test_names_inside_paths_and_prose_outside_tests_lines_are_ignored(self) -> None:
        text = ("- [ ] **Task:** Write `tests/test_x.py` helpers using the `test_db` fixture\n"
                "  - **Acceptance criteria:** see test_y\n"
                "  - **Feature tests:** marked `@pytest.mark.models`\n")
        self.assertEqual(self.ralph.named_tests(text), [])


class ScopeAreas(unittest.TestCase):
    def setUp(self) -> None:
        self.ralph = load_ralph()

    def test_reads_plan_and_init_formats(self) -> None:
        text = (
            "**Goal:** x · **Depends on:** none · **Areas:** `src/pkg/search/`, `tests/search/` · **Covers:** `US-1`\n"
            "- [ ] T01 — t\n      Arquivos: `./src/a.py`, `src/b.py`\n      Testes: `tests/test_a.py::test_x`\n"
            "  - **Feature tests:** `test_name` → rule\n"
            "  - **Files**: `pyproject.toml`\n"
            "Read `docs/other.md` first.\n"
            "```\nFiles: `inside/fence.py`\n```\n"
        )
        self.assertEqual(self.ralph.phase_areas(text),
                         ["src/pkg/search/", "tests/search/", "src/a.py", "src/b.py",
                          "tests/test_a.py", "pyproject.toml"])

    def test_a_named_file_opens_its_folder_but_a_root_file_only_itself(self) -> None:
        in_area = self.ralph.in_area
        self.assertTrue(in_area("src/a/util.py", "src/a/main.py"))
        self.assertTrue(in_area("src/a/sub/x.py", "src/a/"))
        self.assertFalse(in_area("src/b/x.py", "src/a/main.py"))
        self.assertTrue(in_area("pyproject.toml", "pyproject.toml"))
        self.assertFalse(in_area("README.md", "pyproject.toml"))
        self.assertTrue(in_area("src/a/x.py", "src/*/x.py"))

    def test_protected_patterns(self) -> None:
        prot = list(self.ralph.DEFAULT_PROTECTED)
        is_p = self.ralph.is_protected
        self.assertTrue(is_p(".env", prot))
        self.assertTrue(is_p("deploy/.env.production", prot))
        self.assertFalse(is_p(".env.example", prot))
        self.assertTrue(is_p(".spec/init/SPEC.md", prot))
        self.assertTrue(is_p(".claude/settings.json", prot))
        self.assertFalse(is_p("docs/CLAUDE.md.bak", prot))


class UsageFormat(unittest.TestCase):
    def setUp(self) -> None:
        self.ralph = load_ralph()

    def test_reads_the_result_event(self) -> None:
        u = self.ralph.Usage.from_event(dict({"type": "result"}, **paid(0.123456)))
        self.assertAlmostEqual(u.cost_usd, 0.123456)
        self.assertEqual((u.input, u.cache_write, u.cache_read, u.output), (1000, 2000, 300_000, 4000))

    def test_an_event_without_usage_gives_nothing(self) -> None:
        self.assertIsNone(self.ralph.Usage.from_event({"type": "result", "result": "done"}))

    def test_token_counts_are_short(self) -> None:
        fmt = self.ralph.format_tokens
        self.assertEqual([fmt(n) for n in (0, 999, 4000, 12_345, 303_000, 2_450_000)],
                         ["0", "999", "4k", "12k", "303k", "2.5M"])

    def test_choose_sessions_read_the_json_reply(self) -> None:
        reply = json.dumps(dict({"type": "result"}, **paid(0.1, text="OPTION 1: plan it")))
        text, usage = self.ralph.parse_json_reply(reply)
        self.assertEqual(text, "OPTION 1: plan it")
        self.assertAlmostEqual(usage.cost_usd, 0.1)

    def test_a_plain_text_reply_still_works(self) -> None:
        text, usage = self.ralph.parse_json_reply("OPTION 1: plan it\n")
        self.assertEqual(text, "OPTION 1: plan it\n")
        self.assertIsNone(usage)


class Rulings(RalphCase):
    """0.14.0: RALPH-RULING lines — the agent's departures from the plan — are collected and reported."""

    R1 = "RALPH-RULING: named the class Gadget — the plan's Widget clashes with widget.py — a rename later"
    R2 = "RALPH-RULING: kept the timeout at 30s — the spec gives none — slow queries fail"

    def rulings(self) -> str:
        return (self.proj / ".phases" / "rulings.md").read_text(encoding="utf-8")

    def run_one(self) -> subprocess.CompletedProcess:
        self.write("PLAN.md", ONE_PHASE)
        self.need("a.txt")
        return self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}, "say": [self.R1],
                                           "result": reply("done", self.R1, self.R2)}])

    def test_the_prompt_asks_for_rulings(self) -> None:
        self.run_one()
        self.assertIn("RALPH-RULING:", self.prompt(1))
        self.assertIn("cost if wrong", self.prompt(1))

    def test_rulings_are_recorded_once_with_phase_and_plan(self) -> None:
        proc = self.run_one()
        self.assertEqual(proc.returncode, 0, self.show(proc))
        text = self.rulings()
        self.assertEqual(text.count("named the class Gadget"), 1, text)   # said mid-session and in the reply
        self.assertIn("kept the timeout at 30s", text)
        self.assertRegex(text, r"named the class Gadget .* — in Phase 1: Setup · plan PLAN\.md on ")

    def test_rulings_are_shown_live_and_in_the_final_report(self) -> None:
        proc = self.run_one()
        self.assertIn("ruling: named the class Gadget", proc.stdout, self.show(proc))
        report = proc.stdout.split("FINAL REPORT", 1)[1]
        self.assertIn("Rulings the agent made (2)", report, self.show(proc))
        self.assertIn("kept the timeout at 30s", report)

    def test_rulings_survive_a_new_run(self) -> None:
        self.run_one()
        self.write("PLAN2.md", plan("## Phase 1: More\n\n- [ ] Create `b.txt`\n"))
        self.need("b.txt")
        self.run_ralph("PLAN2.md", [{"write": {"b.txt": "b"}}])
        self.assertIn("named the class Gadget", self.rulings())

    def test_summary_lists_rulings(self) -> None:
        self.run_one()
        proc = subprocess.run(
            [sys.executable, str(RALPH), "--summary"], cwd=self.proj, capture_output=True, check=False,
            text=True, encoding="utf-8", errors="replace", timeout=60,
            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )
        self.assertEqual(proc.stdout.count("- RALPH-RULING: named the class Gadget"), 1, proc.stdout)
        self.assertIn("- RALPH-RULING: kept the timeout at 30s", proc.stdout)


class FixMemory(RalphCase):
    """0.14.0: a fix cycle is told what every earlier attempt tried, and how to debug."""

    PLAN = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n")

    def setUp(self) -> None:
        super().setUp()
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        self.proc = self.run_ralph("PLAN.md", [
            {"write": {"b.txt": "x"}},                                             # red
            {"write": {"c.txt": "x"}, "say": ["RALPH-FIX: create the missing file under src/"]},   # still red
            {"write": {"a.txt": "a"}},
        ])

    def test_all_three_attempts_ran(self) -> None:
        self.assertEqual(self.calls_made(), 3, self.show(self.proc))
        self.assertEqual(self.proc.returncode, 0, self.show(self.proc))

    def test_second_attempt_knows_the_first(self) -> None:
        retry = self.prompt(2).split("Everything below is the original phase prompt", 1)[0]
        self.assertIn("What earlier attempts of this phase tried", retry)
        self.assertRegex(retry, r"Attempt 1: failed at gate 2")

    def test_third_attempt_knows_both_and_their_fixes(self) -> None:
        retry = self.prompt(3).split("Everything below is the original phase prompt", 1)[0]
        self.assertRegex(retry, r"Attempt 1: failed at gate 2")
        self.assertRegex(retry, r"Attempt 2: failed at gate 2")
        self.assertIn("create the missing file under src/", retry)
        self.assertIn("do not repeat", retry.lower())

    def test_retry_has_root_cause_rules(self) -> None:
        retry = self.prompt(2).split("Everything below is the original phase prompt", 1)[0]
        self.assertIn("root cause", retry.lower())
        self.assertIn("one change at a time", retry.lower())

    def test_first_prompt_asks_for_tests_first(self) -> None:
        self.assertIn("before the code that makes it pass", self.prompt(1))


class FixModel(RalphCase):
    """0.14.0: --fix-model / RALPH_FIX_MODEL runs the last attempt of a phase on another model."""

    PLAN = plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n")

    def model_of(self, n: int) -> str | None:
        a = json.loads((self.state / f"impl-args-{n}.json").read_text())
        return a[a.index("--model") + 1] if "--model" in a else None

    def run_one(self, *extra: str, env_extra: dict | None = None) -> subprocess.CompletedProcess:
        self.write("PLAN.md", self.PLAN)
        self.need("a.txt")
        env = {"RALPH_MODEL": "", "RALPH_FIX_MODEL": "", **(env_extra or {})}
        red_red_green = [{"write": {"b.txt": "x"}}, {"write": {"c.txt": "x"}}, {"write": {"a.txt": "a"}}]
        return self.run_ralph("PLAN.md", red_red_green, *extra, env_extra=env)

    def test_only_the_last_attempt_gets_the_fix_model(self) -> None:
        proc = self.run_one("--model", "sonnet", "--fix-model", "opus")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual([self.model_of(n) for n in (1, 2, 3)], ["sonnet", "sonnet", "opus"])
        self.assertIn("opus (last fix attempt)", proc.stdout)

    def test_env_sets_it(self) -> None:
        proc = self.run_one(env_extra={"RALPH_FIX_MODEL": "opus"})
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual([self.model_of(n) for n in (1, 2, 3)], [None, None, "opus"])

    def test_without_it_every_attempt_uses_the_model(self) -> None:
        proc = self.run_one("--model", "sonnet")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual([self.model_of(n) for n in (1, 2, 3)], ["sonnet", "sonnet", "sonnet"])
        self.assertNotIn("last fix attempt", proc.stdout)


class BranchGuard(RalphCase):
    """0.14.0: ralph does not commit phases on main/master unless told to (--allow-main)."""

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.proj, capture_output=True, text=True,
                              check=True).stdout.strip()

    def setUp(self) -> None:
        super().setUp()
        if shutil.which("git") is None:
            self.skipTest("git not installed")
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")
        self.write("PLAN.md", ONE_PHASE)
        self.write(".gitignore", ".phases/\n")
        self.need("a.txt")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")

    def go(self, *extra: str, env_extra: dict | None = None) -> subprocess.CompletedProcess:
        env = {"RALPH_ALLOW_MAIN": "", **(env_extra or {})}
        return self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], *extra, git=True, env_extra=env)

    def test_stops_on_main_before_any_session(self) -> None:
        proc = self.go()
        self.assertEqual(proc.returncode, 1, self.show(proc))
        self.assertEqual(self.calls_made(), 0)
        self.assertIn("git switch -c", proc.stdout, self.show(proc))
        self.assertIn("--allow-main", proc.stdout)

    def test_master_is_guarded_too(self) -> None:
        self.git("branch", "-m", "master")
        proc = self.go()
        self.assertEqual(proc.returncode, 1, self.show(proc))

    def test_allow_main_flag_runs_and_commits(self) -> None:
        proc = self.go("--allow-main")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "2")

    def test_allow_main_env(self) -> None:
        proc = self.go(env_extra={"RALPH_ALLOW_MAIN": "1"})
        self.assertEqual(proc.returncode, 0, self.show(proc))

    def test_a_feature_branch_runs(self) -> None:
        self.git("switch", "-q", "-c", "feature/x")
        proc = self.go()
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "2")

    def test_dry_run_only_warns(self) -> None:
        proc = self.go("--dry-run")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("a real run stops here", proc.stdout, self.show(proc))

    def test_no_git_is_not_guarded(self) -> None:
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], env_extra={"RALPH_ALLOW_MAIN": ""})
        self.assertEqual(proc.returncode, 0, self.show(proc))


def review(*lines: str, cost: float | None = None) -> dict:
    """A gate-4 reviewer call whose final reply is these lines."""
    if cost is not None:
        return {"result": paid(cost, text="\n".join(lines))}
    return {"result": {"subtype": "success", "is_error": False, "result": "\n".join(lines)}}


IMPORTANT = "REVIEW: IMPORTANT a.txt:1 — the error is swallowed — a failed write looks like success"
MINOR = "REVIEW: MINOR a.txt:2 — name `x` says nothing — readers guess"
NEEDS = "REVIEW-VERDICT: NEEDS-FIXES"
APPROVED = "REVIEW-VERDICT: APPROVED"


class ReviewGate(RalphCase):
    """0.15.0: gate 4, a code review of each phase — warn (default) reports, fix sends a fix cycle."""

    def reviews(self) -> int:
        c = self.state / "review-count"
        return int(c.read_text()) if c.exists() else 0

    def review_prompt(self, n: int = 1) -> str:
        return (self.state / f"review-{n}.txt").read_text(encoding="utf-8")

    def review_args(self, n: int = 1) -> list[str]:
        return json.loads((self.state / f"review-args-{n}.json").read_text())

    def again(self) -> None:
        """Make the phase pending again, so the next run has something to review."""
        (self.proj / ".phases" / ".progress").unlink(missing_ok=True)
        (self.proj / "a.txt").unlink(missing_ok=True)

    def go(self, calls: list[dict] | None = None, *extra: str, review: list[dict] | None = None,
           env_extra: dict | None = None, git: bool = False) -> subprocess.CompletedProcess:
        self.write("PLAN.md", ONE_PHASE)
        self.need("a.txt")
        env = {"RALPH_REVIEW": "", "RALPH_REVIEW_MODEL": "", **(env_extra or {})}
        return self.run_ralph("PLAN.md", calls or [{"write": {"a.txt": "a"}}], *extra, review=review,
                              env_extra=env, git=git)

    # --- when it runs ------------------------------------------------------
    def test_on_by_default_after_the_other_gates(self) -> None:
        proc = self.go()
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.reviews(), 1, self.show(proc))
        out = proc.stdout
        self.assertLess(out.index("gate 2 PASSED"), out.index("gate 4 PASSED"), self.show(proc))
        self.assertIn("gate 4 PASSED", out, self.show(proc))
        self.assertEqual(self.progress(), ["phase-01-setup.md"])

    def test_off_never_reviews(self) -> None:
        first = self.go(None, "--review", "off")
        self.assertEqual(first.returncode, 0, self.show(first))
        self.again()
        second = self.go(env_extra={"RALPH_REVIEW": "off"})
        self.assertEqual(second.returncode, 0, self.show(second))
        self.assertEqual(self.calls_made(), 2)
        self.assertEqual(self.reviews(), 0)

    def test_a_phase_that_changed_nothing_is_not_reviewed(self) -> None:
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [x] Create `a.txt`\n"))
        proc = self.run_ralph("PLAN.md", [{}], env_extra={"RALPH_REVIEW": ""})
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.reviews(), 0, self.show(proc))
        self.assertIn("gate 4 skipped", proc.stdout, self.show(proc))

    def test_an_invalid_value_stops_before_any_session(self) -> None:
        proc = self.go(env_extra={"RALPH_REVIEW": "maybe"})
        self.assertEqual(proc.returncode, 1, self.show(proc))
        self.assertEqual(self.calls_made(), 0)

    # --- the prompt and the session ----------------------------------------
    def test_prompt_has_the_package_the_phase_and_the_rulings(self) -> None:
        ruling = "RALPH-RULING: wrote a.txt in UTF-8 — the plan says nothing — a reader expecting ASCII"
        proc = self.go([{"write": {"a.txt": "a"}, "result": reply("done", ruling)}])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        prompt = self.review_prompt()
        self.assertIn("RALPH-REVIEW", prompt)
        self.assertIn(".phases/review/phase-01-setup.diff", prompt)
        self.assertIn("Create `a.txt`", prompt)                       # the phase text
        self.assertIn("wrote a.txt in UTF-8", prompt)                 # the agent's rulings
        self.assertIn("REVIEW-VERDICT: APPROVED", prompt)             # the output contract
        self.assertIn("plan-mandated", prompt)
        package = (self.proj / ".phases" / "review" / "phase-01-setup.diff").read_text(encoding="utf-8")
        self.assertIn("a.txt", package)

    def test_the_package_has_the_diff_with_git(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("git not installed")
        for args in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
            subprocess.run(["git", *args], cwd=self.proj, check=True)
        self.write("old.txt", "one\ntwo\n")
        self.write(".gitignore", ".phases/\n")
        subprocess.run(["git", "add", "-A"], cwd=self.proj, check=True)
        subprocess.run(["git", "commit", "-qm", "base"], cwd=self.proj, check=True)
        proc = self.go([{"write": {"a.txt": "brand new line", "old.txt": "one\nTWO\n"}}], git=True)
        self.assertEqual(proc.returncode, 0, self.show(proc))
        package = (self.proj / ".phases" / "review" / "phase-01-setup.diff").read_text(encoding="utf-8")
        self.assertIn("+brand new line", package)                     # a new, untracked file, shown whole
        self.assertIn("-two", package)                                # a changed file, as a diff
        self.assertIn("+TWO", package)

    def test_reviewer_gets_the_verifier_tools_and_its_own_model(self) -> None:
        self.go()
        args = self.review_args()
        self.assertEqual(args[args.index("--model") + 1], "sonnet")
        tools = args[args.index("--tools") + 1].split(",")
        self.assertNotIn("Write", tools)
        self.assertNotIn("Edit", tools)
        self.assertNotIn("--dangerously-skip-permissions", args)
        self.again()
        self.go(None, "--review-model", "opus")
        args = self.review_args(2)
        self.assertEqual(args[args.index("--model") + 1], "opus")

    # --- warn --------------------------------------------------------------
    def test_warn_reports_findings_and_never_fails(self) -> None:
        proc = self.go(review=[review(IMPORTANT, MINOR, NEEDS)])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 1, self.show(proc))
        self.assertEqual(self.progress(), ["phase-01-setup.md"])
        report = proc.stdout.split("FINAL REPORT", 1)[1]
        self.assertIn("Review findings (2)", report, self.show(proc))
        self.assertIn("the error is swallowed", report)
        kept = (self.proj / ".phases" / "reviews.md").read_text(encoding="utf-8")
        self.assertIn("IMPORTANT a.txt:1 — the error is swallowed", kept)
        self.assertIn("plan PLAN.md", kept)

    # --- fix ---------------------------------------------------------------
    def test_fix_sends_critical_and_important_to_one_fix_cycle(self) -> None:
        proc = self.go([{"write": {"a.txt": "a"}}, {"write": {"a.txt": "a2"}}], "--review", "fix",
                       review=[review(IMPORTANT, MINOR, NEEDS), review(APPROVED)])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 2, self.show(proc))
        self.assertEqual(self.reviews(), 2, self.show(proc))
        fix = self.prompt(2).split("Everything below is the original phase prompt", 1)[0]
        self.assertIn("the error is swallowed", fix)
        self.assertNotIn("name `x` says nothing", fix)                # minors only go to the report
        self.assertIn("verify each finding", fix.lower())
        self.assertIn("RALPH-RULING", fix)
        self.assertRegex(fix, r"Attempt 1: failed at gate 4")
        self.assertIn("the error is swallowed", self.review_prompt(2))   # the re-review checks it first
        self.assertEqual(self.progress(), ["phase-01-setup.md"])

    def test_fix_re_reviews_once_then_only_reports(self) -> None:
        proc = self.go([{"write": {"a.txt": "a"}}], "--review", "fix", review=[review(IMPORTANT, NEEDS)])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 2, self.show(proc))
        self.assertEqual(self.reviews(), 2, self.show(proc))
        self.assertIn("Review findings (1)", proc.stdout.split("FINAL REPORT", 1)[1], self.show(proc))
        self.assertEqual(self.progress(), ["phase-01-setup.md"])

    def test_fix_leaves_minors_alone(self) -> None:
        proc = self.go(None, "--review", "fix", review=[review(MINOR, APPROVED)])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 1, self.show(proc))
        self.assertEqual(self.reviews(), 1)

    def test_fix_on_the_last_attempt_only_reports(self) -> None:
        red_red_green = [{"write": {"b.txt": "x"}}, {"write": {"c.txt": "x"}}, {"write": {"a.txt": "a"}}]
        proc = self.go(red_red_green, "--review", "fix", review=[review(IMPORTANT, NEEDS)])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.calls_made(), 3, self.show(proc))
        self.assertEqual(self.reviews(), 1, self.show(proc))

    # --- robustness and cost -----------------------------------------------
    def test_a_silent_reviewer_is_retried_once_then_the_phase_goes_on(self) -> None:
        proc = self.go(review=[review("I looked at it.")])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.reviews(), 2, self.show(proc))
        self.assertIn("no REVIEW-VERDICT", proc.stdout, self.show(proc))
        self.assertEqual(self.progress(), ["phase-01-setup.md"])

    def test_findings_tolerate_markdown_and_are_counted_once(self) -> None:
        proc = self.go(review=[review(f"**{IMPORTANT}**", f"- {IMPORTANT}", f"`{NEEDS}`")])
        self.assertIn("Review findings (1)", proc.stdout.split("FINAL REPORT", 1)[1], self.show(proc))

    def test_the_review_costs_count_in_the_phase(self) -> None:
        proc = self.go([{"write": {"a.txt": "a"}, "result": paid(0.5)}], review=[review(APPROVED, cost=0.25)])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertRegex(proc.stdout, r"COMPLETE \([^)]*\$0\.75", self.show(proc))
        entry = json.loads((self.proj / ".phases" / "appetite.json").read_text(encoding="utf-8"))
        (entries,) = entry["plans"].values()
        self.assertAlmostEqual(entries["phase-01-setup.md"]["cost_usd"], 0.75)

    def test_the_summary_labels_the_reviewer(self) -> None:
        self.go(review=[review(IMPORTANT, NEEDS)])
        out = subprocess.run([sys.executable, str(RALPH), "--summary"], cwd=self.proj, capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=60, check=False,
                             env=dict(os.environ, PYTHONIOENCODING="utf-8")).stdout
        self.assertIn("### Reviewer after attempt 1", out)
        self.assertIn("1 implementation, 0 verifier and 1 reviewer session(s)", out)
        self.assertIn("- REVIEW: IMPORTANT a.txt:1 — the error is swallowed", out)

    def test_startup_names_the_review_mode_and_model(self) -> None:
        proc = self.go()
        self.assertIn("sonnet (gate 4 reviewer)", proc.stdout, self.show(proc))
        self.assertRegex(proc.stdout, r"(?i)gate 4: warn", self.show(proc))


class FinalReview(RalphCase):
    """0.15.0: --final-review reviews the whole branch once the plan's last phase is done."""

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.proj, capture_output=True, text=True,
                              check=True).stdout.strip()

    def setUp(self) -> None:
        super().setUp()
        if shutil.which("git") is None:
            self.skipTest("git not installed")
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")
        self.write("PLAN.md", plan("## Phase 1: Setup\n\n- [ ] Create `a.txt`\n",
                                   "## Phase 2: More\n\n- [ ] Create `b.txt`\n"))
        self.write(".gitignore", ".phases/\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        self.git("switch", "-q", "-c", "feature/x")
        self.need("a.txt")

    def reviews(self) -> int:
        c = self.state / "review-count"
        return int(c.read_text()) if c.exists() else 0

    def go(self, *extra: str, review: list[dict] | None = None) -> subprocess.CompletedProcess:
        calls = [{"write": {"a.txt": "a"}}, {"write": {"b.txt": "b"}}]
        return self.run_ralph("PLAN.md", calls, *extra, git=True, review=review,
                              env_extra={"RALPH_REVIEW": "off"})

    def test_reviews_the_branch_after_the_last_phase(self) -> None:
        final = "REVIEW: IMPORTANT b.txt:1 — b repeats a — two sources of truth"
        proc = self.go("--final-review", review=[review(final, "REVIEW-DECLINED: performance — no load figures",
                                                        NEEDS)])
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.reviews(), 1, self.show(proc))     # gate 4 is off: only the final review ran
        prompt = (self.state / "review-1.txt").read_text(encoding="utf-8")
        self.assertIn("Declined to judge", prompt)
        package = (self.proj / ".phases" / "review" / "branch.diff").read_text(encoding="utf-8")
        self.assertIn("feat: Phase 1: Setup", package)            # the commit list
        self.assertIn("+b", package)
        report = proc.stdout.split("FINAL REPORT", 1)[1]
        self.assertIn("Final review", report, self.show(proc))
        self.assertIn("two sources of truth", report)
        self.assertIn("performance", report)

    def test_not_while_phases_remain(self) -> None:
        proc = self.go("--final-review", "--step")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.reviews(), 0, self.show(proc))

    def test_off_by_default(self) -> None:
        proc = self.go()
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.reviews(), 0, self.show(proc))

    def test_needs_git(self) -> None:
        proc = self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}, {"write": {"b.txt": "b"}}], "--final-review",
                              env_extra={"RALPH_REVIEW": "off"})
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.reviews(), 0)
        self.assertIn("--final-review needs git", proc.stdout, self.show(proc))


HEADER_PLAN = """# Phases: shop

<!-- appetite: none -->
<!-- no-go: a guest checkout -->

### Global Constraints
- Money is integer cents, never float.

### Review Focus
- A refund larger than the payment.

## Phase 1: Setup

- [ ] T01 — Create `a.txt`
      Interfaces: Produces `a.txt` with one line
      Acceptance criteria: `a.txt` exists
"""


class PlanHeader(RalphCase):
    """0.16.0: the plan's Global Constraints reach every session; Review Focus and no-gos reach the reviewer."""

    def go(self, text: str = HEADER_PLAN, review: bool = True) -> subprocess.CompletedProcess:
        self.write("PLAN.md", text)
        self.need("a.txt")
        env = {"RALPH_REVIEW": "" if review else "off"}
        return self.run_ralph("PLAN.md", [{"write": {"a.txt": "a"}}], "--verify", "always", env_extra=env)

    def section(self, prompt: str, heading: str) -> str:
        """The text of one `## heading` section of a prompt ('' when absent)."""
        if f"## {heading}" not in prompt:
            return ""
        return prompt.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]

    def test_constraints_reach_the_implementation_session(self) -> None:
        proc = self.go(review=False)
        self.assertEqual(proc.returncode, 0, self.show(proc))
        constraints = self.section(self.prompt(1), "Global constraints")
        self.assertIn("Money is integer cents", constraints, self.prompt(1))
        self.assertNotIn("A refund larger than the payment", self.prompt(1))   # review focus is the reviewer's

    def test_the_reviewer_gets_constraints_focus_and_no_gos(self) -> None:
        proc = self.go()
        self.assertEqual(proc.returncode, 0, self.show(proc))
        review = (self.state / "review-1.txt").read_text(encoding="utf-8")
        self.assertIn("Money is integer cents", self.section(review, "Global constraints"))
        self.assertIn("A refund larger than the payment", self.section(review, "Review focus"))
        self.assertIn("a guest checkout", review)

    def test_a_plan_without_them_has_no_empty_sections(self) -> None:
        self.go(ONE_PHASE)
        self.assertNotIn("## Global constraints", self.prompt(1))
        review = (self.state / "review-1.txt").read_text(encoding="utf-8")
        self.assertNotIn("## Global constraints", review)
        self.assertNotIn("## Review focus", review)

    def test_level_two_sections_before_phase_1_count_too(self) -> None:
        """/init:project-phases has `## Overview` before the phases: a `## Global Constraints` there is the plan's."""
        text = HEADER_PLAN.replace("### Global Constraints", "## Global Constraints")
        self.go(text, review=False)
        self.assertIn("Money is integer cents", self.section(self.prompt(1), "Global constraints"))

    def test_a_section_inside_a_phase_is_not_the_plans(self) -> None:
        text = ONE_PHASE + "\n### Global Constraints\n- Only this phase.\n"
        self.go(text, review=False)
        self.assertEqual(self.section(self.prompt(1), "Global constraints"), "")
        self.assertIn("Only this phase.", self.prompt(1))           # still in the phase body

    def test_prompts_point_at_the_interfaces_lines(self) -> None:
        self.go(review=False)
        self.assertIn("Interfaces:", self.section(self.prompt(1), "Mandatory rules"))
        verify = (self.state / "verify-1.txt").read_text(encoding="utf-8")
        self.assertIn("Interfaces:", verify)


if __name__ == "__main__":
    unittest.main(verbosity=2)
