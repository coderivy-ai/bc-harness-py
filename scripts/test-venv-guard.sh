#!/usr/bin/env bash
#
# test-venv-guard.sh — suite red/green do hook venv-guard.sh.
#
# Cria um projeto temporario com um .venv falso e alimenta o hook com o JSON
# que o Claude Code mandaria. Sem rede, sem tokens, sem tocar no Python real.
#
# Uso: scripts/test-venv-guard.sh        (exit 0 = verde)

set -u
GUARD="$(cd "$(dirname "$0")" && pwd)/venv-guard.sh"
FAILS=0
OKS=0

proj=$(mktemp -d)
trap 'rm -rf "$proj" "$other"' EXIT
other=$(mktemp -d)   # outro projeto, para o caso VIRTUAL_ENV alheio
mkdir -p "$proj/.venv/bin" "$other/.venv/bin"
printf '#!/bin/sh\n' > "$proj/.venv/bin/python"; chmod +x "$proj/.venv/bin/python"
printf '#!/bin/sh\n' > "$other/.venv/bin/python"; chmod +x "$other/.venv/bin/python"
VPY=.venv/bin/python

json() {  # json <cwd> <command> — escapa \ e " para o JSON
  local c=${2//\\/\\\\}; c=${c//\"/\\\"}; c=${c//$'\n'/\\n}
  printf '{"cwd":"%s","tool_input":{"command":"%s"}}' "$1" "$c"
}

# expect <exit> <command> [<linha esperada na sugestao>]
expect() {
  local want=$1 cmd=$2 fix=${3:-} out code
  out=$(json "$proj" "$cmd" | bash "$GUARD" 2>&1); code=$?
  if [ "$code" != "$want" ]; then
    echo "  FAIL [$cmd] exit $code, esperado $want"; FAILS=$((FAILS + 1)); return
  fi
  if [ -n "$fix" ] && ! printf '%s\n' "$out" | grep -qxF "    $fix"; then
    echo "  FAIL [$cmd] sugestao nao contem: $fix"; printf '%s\n' "$out" | sed 's/^/        /'
    FAILS=$((FAILS + 1)); return
  fi
  echo "  ok   [$cmd]"; OKS=$((OKS + 1))
}

echo "== bloqueia o Python global, com a reescrita certa"
expect 2 'python -m pytest -q'                 "$VPY -m pytest -q"
expect 2 'python3 -m pytest -q'                "$VPY -m pytest -q"
expect 2 'python3.12 manage.py check'          "$VPY manage.py check"
expect 2 'python.exe -m pip install x'         "$VPY -m pip install x"
expect 2 'py -3.12 -m pip install -r req.txt'  "$VPY -m pip install -r req.txt"
expect 2 'py -m pytest'                        "$VPY -m pytest"
expect 2 'pip install -r requirements.txt'     "$VPY -m pip install -r requirements.txt"
expect 2 'pip3 install x'                      "$VPY -m pip install x"
expect 2 'pytest -q tests/'                    "$VPY -m pytest -q tests/"
expect 2 'ruff check src'                      "$VPY -m ruff check src"
expect 2 'alembic upgrade head'                "$VPY -m alembic upgrade head"
expect 2 '/usr/bin/python3 x.py'               "$VPY x.py"
expect 2 'FOO=1 BAR=2 pytest -x'               "$VPY -m pytest -x"
expect 2 'time pytest'                         "$VPY -m pytest"

echo "== olha todos os segmentos, nao so o primeiro"
expect 2 'cd src && python x.py'               "$VPY x.py"
expect 2 'ls; pip install x'                   "$VPY -m pip install x"
expect 2 'git status || pytest'                "$VPY -m pytest"
expect 2 'cat req.txt | pip install -r /dev/stdin' "$VPY -m pip install -r /dev/stdin"
expect 2 'ls .venv/bin/ && pip install x'      "$VPY -m pip install x"
expect 2 '(cd src && pytest)'                  "$VPY -m pytest"
expect 2 'pytest -q 2>&1 | tail -5'            "$VPY -m pytest -q 2>&1"
expect 2 'pytest &> out.log'                   "$VPY -m pytest &> out.log"
expect 2 $'echo start\npython x.py'            "$VPY x.py"

echo "== deixa passar"
expect 0 '.venv/bin/python -m pytest -q'
expect 0 '.venv/Scripts/python.exe -m pip install x'
expect 0 'cd src && ../.venv/bin/python x.py'
expect 0 '"$VIRTUAL_ENV"/bin/python x.py'
expect 0 'source .venv/bin/activate && pytest -q'
expect 0 'uv run pytest'
expect 0 'poetry run pytest'
expect 0 'git log --oneline -- src/app.py'
expect 0 'pythonic-tool --help'
expect 0 'npm test'
expect 0 'grep -r pytest .'
expect 0 'ls *.py'

echo "== separadores dentro de aspas nao criam comandos"
expect 0 'git commit -m "fix; then run pytest"'
expect 0 "printf '%s' 'x && python3 -m pytest -q'"
expect 0 'echo "a | pip install x"'
expect 0 $'git commit -m "line one\npython is fine here"'
expect 2 'echo "done"; pytest -q'               "$VPY -m pytest -q"
expect 2 "pytest -k 'a or b' && echo ok"        "$VPY -m pytest -k 'a or b'"

echo "== VIRTUAL_ENV"
out=$(json "$proj" 'pytest -q' | VIRTUAL_ENV="$proj/.venv" bash "$GUARD" 2>&1); code=$?
if [ "$code" = 0 ]; then echo "  ok   venv do proprio projeto ativado: passa"; OKS=$((OKS + 1)); else echo "  FAIL venv do proprio projeto ativado deveria passar (exit $code)"; FAILS=$((FAILS + 1)); fi
out=$(json "$proj" 'pytest -q' | VIRTUAL_ENV="$other/.venv" bash "$GUARD" 2>&1); code=$?
if [ "$code" = 2 ]; then echo "  ok   venv de outro projeto ativado: bloqueia"; OKS=$((OKS + 1)); else echo "  FAIL venv de outro projeto deveria bloquear (exit $code)"; FAILS=$((FAILS + 1)); fi

echo "== sem .venv nao ha nada a guardar"
out=$(json "$(mktemp -d)" 'pip install x' | bash "$GUARD" 2>&1); code=$?
if [ "$code" = 0 ]; then echo "  ok   projeto sem venv: passa"; OKS=$((OKS + 1)); else echo "  FAIL projeto sem venv deveria passar (exit $code)"; FAILS=$((FAILS + 1)); fi

echo
if [ "$FAILS" -eq 0 ]; then echo "OK: $OKS verdes."; else echo "FALHAS: $FAILS / verdes: $OKS"; fi
[ "$FAILS" -eq 0 ]
