"""Offline tests for the Codex adapter and dual-host package."""
import io
import json
import os
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import ralph
import venv_guard


def encoded(event):
    return json.dumps(event)


def message(text):
    return {"type":"item.completed", "item":{"id":"m","type":"agent_message","text":text}}


class CodexTests(unittest.TestCase):
    def test_engine_and_role_flags(self):
        with patch.multiple(ralph, MODEL="gpt-test", VERIFY_MODEL="", REVIEW_MODEL="gpt-review"):
            impl = ralph.codex_command("impl")
            verify = ralph.codex_command("verify")
            review = ralph.codex_command("review")
            self.assertIn("workspace-write", impl)
            self.assertIn("read-only", verify)
            self.assertIn("--ignore-user-config", review)
            self.assertIn("gpt-test", impl)
            self.assertNotIn("--model", verify)
            self.assertIn("gpt-review", review)
            self.assertNotIn("--dangerously-skip-permissions", impl)
            self.assertEqual(impl[-1], "-")

    def test_events_gate_zero_and_usage(self):
        events = ralph.CodexEvents()
        log = io.StringIO()
        progress = ralph.StreamProgress(log, "off", echo_result=False)
        for event in ({"type":"thread.started"}, message("RALPH-TASK 1 START"),
                      message("RALPH-TASK 1 DONE\nTASK 1: DONE"),
                      {"type":"turn.completed", "usage":{"input_tokens":100, "cached_input_tokens":40, "output_tokens":12}}):
            for normalized in events.translate(event):
                progress.feed(encoded(normalized))
        progress.finish()
        self.assertTrue(progress.saw_result)
        self.assertFalse(progress.error)
        self.assertIn("TASK 1: DONE", log.getvalue())
        self.assertEqual(progress.usage.total_input, 100)
        self.assertEqual(progress.usage.cache_read, 40)
        self.assertEqual(progress.usage.output, 12)
        self.assertFalse(progress.usage.cost_known)
        self.assertEqual(progress.usage.short(), "USD unavailable")

    def test_failed_or_truncated_turn(self):
        events = ralph.CodexEvents()
        self.assertFalse(events.translate({"type":"thread.started"})[0].get("is_error"))
        failed = events.translate({"type":"turn.failed","error":{"message":"usage limit reached"}})[0]
        self.assertTrue(failed["is_error"])
        self.assertIn("usage limit reached",failed["result"])
        self.assertTrue(events.translate({"type":"turn.completed"})[0]["is_error"])
        self.assertTrue(ralph.CodexEvents().translate({"type":"turn.completed"})[0]["is_error"])

    def test_raw_jsonl_summary(self):
        records = [
            {"type":"ralph_session","role":"impl","engine":"codex"},
            message("RALPH-TASK 1 START"),
            {"type":"item.completed","item":{"id":"f","type":"file_change","changes":[{"path":"src/a.py","kind":"update"}]}},
            {"type":"item.started","item":{"id":"c","type":"command_execution","command":"python -m pytest"}},
            {"type":"item.completed","item":{"id":"c","type":"command_execution","command":"python -m pytest","exit_code":0,"aggregated_output":"1 passed in 0.01s"}},
            message("RALPH-TASK 1 DONE"),
            {"type":"turn.completed","usage":{"input_tokens":20,"cached_input_tokens":10,"output_tokens":5}},
        ]
        result = ralph._summarize_events([encoded(r) for r in records],"impl")[0]
        self.assertEqual(result.outcome,"success")
        self.assertEqual(result.usage.total_input,20)
        self.assertIn("src/a.py",result.files)
        self.assertTrue(result.tests)
        self.assertEqual(result.tasks_done,1)

    def test_windows_guard(self):
        with tempfile.TemporaryDirectory() as temp:
            venv = Path(temp)/".venv"/"Scripts"
            venv.mkdir(parents=True)
            (venv/"python.exe").touch()
            self.assertTrue(venv_guard.violations("cd src; py -3.12 -m pytest",temp,{}))
            self.assertTrue(venv_guard.violations("pip install x && pytest",temp,{}))
            self.assertFalse(venv_guard.violations("git commit -m 'do not run; pytest'",temp,{}))
            self.assertFalse(venv_guard.violations("& '.venv/Scripts/python.exe' -m pytest",temp,{}))
            self.assertFalse(venv_guard.violations("pytest",temp,{"VIRTUAL_ENV":str(venv.parent)}))

    def test_full_runner_with_fake_codex(self):
        # Actual subprocess and stdin/JSONL integration; no Codex login or network.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bindir = root / "bin"
            bindir.mkdir()
            (bindir / "mock.py").write_text(r"""import json, sys
from pathlib import Path
prompt = sys.stdin.read()
def emit(e): print(json.dumps(e), flush=True)
emit({"type": "thread.started", "thread_id": "fake"})
if "RALPH-VERIFY" in prompt:
    assert "read-only" in sys.argv
    reply = "TASK 1: DONE"
elif "RALPH-REVIEW" in prompt:
    assert "read-only" in sys.argv
    reply = "REVIEW-VERDICT: APPROVED"
else:
    assert "workspace-write" in sys.argv
    assert "This is Codex" in prompt
    Path("work.txt").write_text("done")
    reply = "RALPH-TASK 1 START\nRALPH-TASK 1 DONE"
emit({"type":"item.completed","item":{"type":"agent_message","id":"m","text":reply}})
emit({"type":"turn.completed","usage":{"input_tokens":100,"cached_input_tokens":10,"output_tokens":20}})
""", encoding="utf-8")
            if os.name == "nt":
                (bindir/"codex.cmd").write_text(f'@"{sys.executable}" "%~dp0mock.py" %*\r\n')
            else:
                shim=bindir/"codex"
                shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/mock.py" "$@"\n')
                shim.chmod(0o755)
            (root/"PLAN.md").write_text("# Plan\n\n<!-- appetite: none -->\n\n## Phase 1 - Work\n- [ ] Create work.txt\n")
            env = dict(os.environ, PATH=str(bindir)+os.pathsep+os.environ["PATH"],
                       PYTHONIOENCODING="utf-8")
            proc = subprocess.run([sys.executable, str(Path(ralph.__file__).resolve()),
                                   "--engine","codex","--input","PLAN.md","--yes","--no-git",
                                   "--verify","always","--review","warn","--on-budget","ignore",
                                   "--scope-check","warn","--test-cmd",f'"{sys.executable}" -c "print(123)"'],
                                  cwd=root, env=env, text=True, encoding="utf-8", errors="replace",
                                  capture_output=True, timeout=120)
            self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
            self.assertTrue((root/"work.txt").exists())
            self.assertIn("USD unavailable",proc.stdout)
            self.assertIn("gate 3",proc.stdout)
            self.assertIn("gate 4",proc.stdout)
            self.assertIn('"engine": "codex"',next((root/".phases/logs").glob("phase-*.jsonl")).read_text())
            summary=subprocess.run([sys.executable,str(Path(ralph.__file__).resolve()),"--summary"],
                                   cwd=root,env=env,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=30)
            self.assertEqual(summary.returncode,0,summary.stdout+summary.stderr)
            self.assertIn("USD unavailable",summary.stdout)

    def test_package_links(self):
        root=Path(__file__).resolve().parents[1]
        manifest=json.loads((root/"plugin.json").read_text(encoding="utf-8"))
        claude=json.loads((root/".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"],claude["name"])
        self.assertEqual(manifest["version"],claude["version"])
        self.assertTrue((root/manifest["extensions"]["com.openai"]["hooks"]).is_file())
        for skill in root.glob("skills/*/SKILL.md"):
            content=skill.read_text()
            for rel in __import__("re").findall(r"\]\((\.\./[^)]+)\)",content):
                self.assertTrue((skill.parent/rel).is_file(),rel)
            # Claude Code discovers skills/ too: hidden there, or every command would appear twice.
            self.assertIn("\ndisable-model-invocation: true\n",content)
            self.assertIn("\nuser-invocable: false\n",content)
        self.assertEqual(len(list(root.glob("skills/*/SKILL.md"))),8)
        self.assertEqual(manifest["description"],claude["description"])


if __name__=="__main__":
    unittest.main()
