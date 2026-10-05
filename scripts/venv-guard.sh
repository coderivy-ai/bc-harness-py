#!/usr/bin/env bash
#
# venv-guard.sh — hook PreToolUse (Bash) do bc-harness-py.
#
# Se o projeto atual tem um virtualenv (.venv/ presente), bloqueia comandos que
# rodariam Python/pip no interpretador GLOBAL e devolve ao agente o comando
# equivalente dentro do venv.
#
# Por que isso importa: um `pip install -r requirements.txt` no interpretador
# global nao falha — ele funciona, e rebaixa versoes de pacotes compartilhados
# por outras ferramentas da maquina. O estrago e silencioso e demorado de
# desfazer. Mesma ideia do guard de ambiente do bc-harness original: impedir
# que a ferramenta rode fora do ambiente onde o projeto realmente vive.
#
# Entrada: JSON do hook no stdin ({ cwd, tool_input.command, ... }).
# Saida:   exit 0 = deixa passar; exit 2 = bloqueia (stderr vai para o agente).
# Sem parser JSON disponivel (jq/python3), falha aberto: nao bloqueia nada.

set -u

INPUT="$(cat)"

# --- pre-filtro barato: roda em todo Bash call, sai cedo se nao ha suspeito
case "$INPUT" in
  *python*|*pip*|*pytest*|*alembic*|*uvicorn*|*ruff*|*black*|*mypy*) ;;
  *) exit 0 ;;
esac

# --- escolhe um parser JSON que REALMENTE funciona
#
# `command -v python3` nao basta: no Windows o `python3` do PATH costuma ser o
# stub de App Execution Alias da Microsoft Store, que imprime um anuncio de
# instalacao, nao le stdin e sai 0. O guard acreditava nele, extraia string
# vazia e falhava aberto — sem bloquear nada e sem dizer por que. Por isso aqui
# cada candidato e testado com um JSON conhecido antes de ser usado.
PARSER=""
for cand in jq python3 python py; do
  command -v "$cand" > /dev/null 2>&1 || continue
  case "$cand" in
    jq) printf '{"a":"ok"}' | jq -r '.a' 2>/dev/null | grep -qx 'ok' && PARSER="jq" && break ;;
    *)  printf '{"a":"ok"}' | "$cand" -c 'import json,sys;print(json.load(sys.stdin)["a"])' 2>/dev/null \
          | grep -qx 'ok' && PARSER="$cand" && break ;;
  esac
done
[ -z "$PARSER" ] && exit 0   # sem parser confiavel: falha aberto, de proposito

if [ "$PARSER" = "jq" ]; then
  CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty')
  CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
else
  CWD=$(printf '%s' "$INPUT" | "$PARSER" -c 'import json,sys;print(json.load(sys.stdin).get("cwd",""))' 2>/dev/null)
  CMD=$(printf '%s' "$INPUT" | "$PARSER" -c 'import json,sys;print((json.load(sys.stdin).get("tool_input") or {}).get("command",""))' 2>/dev/null)
fi

[ -n "$CMD" ] || exit 0
[ -n "$CWD" ] && cd "$CWD" 2>/dev/null

# --- so guarda projetos que realmente tem venv
VENV_PY=""
[ -x ".venv/Scripts/python.exe" ] && VENV_PY=".venv/Scripts/python.exe"
[ -z "$VENV_PY" ] && [ -x ".venv/bin/python" ] && VENV_PY=".venv/bin/python"
[ -z "$VENV_PY" ] && exit 0   # sem venv: nada a proteger

# --- ja esta usando o venv? (caminho explicito, ou shell ativado)
case "$CMD" in
  *.venv/bin/*|*.venv/Scripts/*|*'$VIRTUAL_ENV'*) exit 0 ;;
esac
# VIRTUAL_ENV setado pelo activate: o `python` do PATH ja e o certo.
[ -n "${VIRTUAL_ENV:-}" ] && exit 0

# --- primeiro token do comando (ignora prefixos de env: FOO=bar cmd)
FIRST=""
for tok in $CMD; do
  case "$tok" in
    *=*) continue ;;
    *) FIRST="$tok"; break ;;
  esac
done
BASE="$(basename -- "${FIRST:-}")"

case "$BASE" in
  python|python3|python.exe|pip|pip3|pytest|alembic|uvicorn|ruff|black|mypy) ;;
  *) exit 0 ;;
esac

cat >&2 <<MSG
[venv-guard] Este projeto tem um virtualenv em .venv/, mas o comando usaria o
Python global:

    $CMD

Rode pelo interpretador do projeto:

    $VENV_PY -m ${BASE#python*}${BASE:+ }...

Exemplos:
    $VENV_PY -m pip install -r requirements.txt
    $VENV_PY -m pytest -q
    $VENV_PY -m alembic upgrade head

Instalar no Python global nao da erro — ele funciona e rebaixa pacotes de
outras ferramentas da maquina. Por isso este comando e bloqueado, nao avisado.
MSG
exit 2
