"""Codex Windows PreToolUse hook: catch accidental global Python commands.

This is a guardrail, not a security boundary or a complete shell parser.
It mirrors the existing Bash guard for common PowerShell and chained commands.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys

TOKEN = re.compile(r"""(?:"[^"]*"|'[^']*'|[^\s"'&|;])+""")
INTERPRETER = re.compile(r"python(?:3(?:\.\d+)?)?|py", re.I)
MODULE = re.compile(r"pip(?:3(?:\.\d+)?)?|pytest|alembic|uvicorn|ruff|black|mypy", re.I)


def segments(command):
    """Split shell chains without interpreting separators in quoted strings."""
    quote = ""
    start = 0
    escaped = False
    for i, c in enumerate(command):
        if escaped:
            escaped = False
            continue
        if c == "`" or (quote == '"' and c == "\\"):
            escaped = True
            continue
        if quote:
            if c == quote:
                quote = ""
        elif c in ("'", '"'):
            quote = c
        elif c in ";|\n&":
            if c == "&" and (i and command[i-1] == ">" or i + 1 < len(command) and command[i+1] == ">"):
                continue
            yield command[start:i].strip()
            start = i+1
    yield command[start:].strip()


def violations(command, cwd, environ=None):
    root = Path(cwd).resolve()
    venv = root / ".venv"
    if not venv.is_dir():
        return []
    vpy = next((p for p in (venv / "Scripts/python.exe", venv / "bin/python") if p.is_file()), None)
    if vpy is None:
        return []
    environ = os.environ if environ is None else environ
    active = environ.get("VIRTUAL_ENV")
    if active and Path(active).resolve() == venv.resolve():
        return []
    found = []
    for segment in segments(command):
        for match in TOKEN.finditer(segment):
            token = match.group().strip("'\042").strip("(){}")
            if not token or "=" in token or token.lower() in ("&", ".", "!", "time", "exec", "command", "nohup", "env", "sudo"):
                continue
            base = token.replace("\\", "/").rsplit("/", 1)[-1].lower().removesuffix(".exe")
            resolved = (root / token).resolve()
            if resolved.is_relative_to(venv.resolve()) or token.lower().startswith(("$env:virtual_env", "$virtual_env", "${virtual_env}")):
                break
            if INTERPRETER.fullmatch(base) or MODULE.fullmatch(base):
                rest = segment[match.end():].strip()
                if base == "py":
                    rest = re.sub(r"^-\d+(?:\.\d+)?(?:\s+|$)", "", rest)
                module = "" if INTERPRETER.fullmatch(base) else " -m " + ("pip" if base.startswith("pip") else base)
                fixed = f'.venv/{vpy.relative_to(venv).as_posix()}{module}' + (f" {rest}" if rest else "")
                found.append((segment, fixed))
            break
    return found


def main():
    try:
        data = json.load(sys.stdin)
        command = (data.get("tool_input") or {}).get("command") or ""
        result = violations(command, data.get("cwd") or os.getcwd())
    except (OSError, ValueError, TypeError, AttributeError):
        return 0
    if not result:
        return 0
    print("[venv-guard] Project has a .venv; use its interpreter instead of global Python:", file=sys.stderr)
    for bad, fixed in result:
        print(f"  {bad}\n  -> {fixed}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
