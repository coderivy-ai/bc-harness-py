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
import unittest
from pathlib import Path

RALPH = Path(os.environ.get("RALPH_PY") or Path(__file__).resolve().parent / "ralph.py")

# The fake engine. Reads the prompt on stdin, saves it as prompt-<n>.txt, then
# plays call <n> of the script in $MOCK_CALLS (the last entry repeats):
#   {"write": {"path": "content"}, "say": ["text", ...],
#    "result": {...} | null (no result event at all), "exit": 0}
MOCK = r'''
import json, os, sys
from pathlib import Path
state = Path(os.environ["MOCK_STATE"])
calls = json.loads(Path(os.environ["MOCK_CALLS"]).read_text(encoding="utf-8"))
counter = state / "count"
n = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(n))
prompt = sys.stdin.buffer.read()
(state / f"prompt-{n}.txt").write_bytes(prompt.replace(b"\r\n", b"\n"))
call = calls[min(n, len(calls)) - 1]
for path, content in (call.get("write") or {}).items():
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(content, encoding="utf-8")
def emit(event):
    sys.stdout.write(json.dumps(event) + "\n")
emit({"type": "system", "subtype": "init"})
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

    def run_ralph(self, plan_rel: str, calls: list[dict], *extra: str) -> subprocess.CompletedProcess:
        calls_file = self.state / "calls.json"
        calls_file.write_text(json.dumps(calls), encoding="utf-8")
        env = dict(os.environ)
        env.update(
            PATH=str(self.bin) + os.pathsep + env.get("PATH", ""),
            MOCK_STATE=str(self.state),
            MOCK_CALLS=str(calls_file),
            PYTHONIOENCODING="utf-8",
        )
        env.pop("CLAUDECODE", None)
        cmd = [
            sys.executable, str(RALPH), "--input", plan_rel, "--yes", "--no-git",
            "--on-budget", "ignore", "--test-cmd", f"{sys.executable} check.py", *extra,
        ]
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
