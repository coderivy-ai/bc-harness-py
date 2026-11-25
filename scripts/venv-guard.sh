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
#
# O comando e dividido em segmentos (&&, ||, ;, |, &, quebra de linha — fora
# de aspas) e o primeiro token de CADA segmento e checado: `cd src && python
# x.py` e bloqueado tanto quanto `python x.py`. Nao entende heredocs nem
# `bash -c "..."`: o corpo de um heredoc pode gerar falso positivo, e o texto
# de um `bash -c` nao e inspecionado.

set -u
set -f   # tokens como `*.py` nunca viram glob

INPUT="$(cat)"

# --- pre-filtro barato: roda em todo Bash call, sai cedo se nao ha suspeito
case "$INPUT" in
  *python*|*pip*|*pytest*|*alembic*|*uvicorn*|*ruff*|*black*|*mypy*|*'py '*|*py.exe*) ;;
  *) exit 0 ;;
esac

# --- extrai cwd e comando com o primeiro parser que REALMENTE funciona
#
# `command -v python3` nao basta: no Windows o `python3` do PATH costuma ser o
# stub de App Execution Alias da Microsoft Store, que imprime um anuncio de
# instalacao, nao le stdin e sai 0. O guard acreditava nele, extraia string
# vazia e falhava aberto — sem bloquear nada e sem dizer por que. Por isso a
# saida de cada candidato precisa comecar com a marca OK<RS>; o stub nunca a
# imprime. Uma unica chamada por candidato: no Windows cada partida de Python
# custa ~300 ms, e este hook roda antes de todo comando suspeito.
RS=$'\036'
OUT=""
for cand in jq python python3 py; do
  command -v "$cand" > /dev/null 2>&1 || continue
  if [ "$cand" = jq ]; then
    OUT=$(printf '%s' "$INPUT" | jq -j '"OK\u001e" + (.cwd // "") + "\u001e" + (.tool_input.command // "")' 2>/dev/null)
  else
    OUT=$(printf '%s' "$INPUT" | "$cand" -c 'import json,sys
d=json.load(sys.stdin); c=(d.get("tool_input") or {}).get("command") or ""
sys.stdout.buffer.write(("OK\x1e"+(d.get("cwd") or "")+"\x1e"+c).encode("utf-8"))' 2>/dev/null)
  fi
  case "$OUT" in "OK$RS"*) break ;; *) OUT="" ;; esac
done
[ -n "$OUT" ] || exit 0   # sem parser confiavel: falha aberto, de proposito
OUT="${OUT#"OK$RS"}"
CWD="${OUT%%"$RS"*}"
CMD="${OUT#*"$RS"}"
CWD="${CWD%$'\r'}"

[ -n "$CMD" ] || exit 0
[ -n "$CWD" ] && cd "$CWD" 2>/dev/null

# --- so guarda projetos que realmente tem venv
VENV_PY=""
[ -x ".venv/Scripts/python.exe" ] && VENV_PY=".venv/Scripts/python.exe"
[ -z "$VENV_PY" ] && [ -x ".venv/bin/python" ] && VENV_PY=".venv/bin/python"
[ -z "$VENV_PY" ] && exit 0   # sem venv: nada a proteger

# --- shell ja ativado no venv DESTE projeto: o `python` do PATH ja e o certo.
# Um VIRTUAL_ENV de outro projeto nao conta — continua guardando.
if [ -n "${VIRTUAL_ENV:-}" ]; then
  here=$(cd .venv 2>/dev/null && pwd -P)
  there=$(cd "$VIRTUAL_ENV" 2>/dev/null && pwd -P)
  [ -n "$here" ] && [ "$here" = "$there" ] && exit 0
fi
# O proprio comando ativa o venv do projeto (`source .venv/bin/activate && ...`).
case "$CMD" in
  *.venv/bin/activate*|*.venv/Scripts/activate*|*'.venv\Scripts\activate'*) exit 0 ;;
esac

# --- classifica o primeiro token de um segmento
#   interp: interpretador global (python, python3, python3.12, py, *.exe)
#   tool:   pip ou ferramenta que roda como modulo (pytest, ruff, ...)
kind_of() {   # resultado em KIND (sem subshell: fork custa caro no Git Bash)
  local b="${1##*/}"
  b="${b##*\\}"
  b="${b%.exe}"
  case "$b" in
    python|python3|python3.[0-9]|python3.[0-9][0-9]|py) KIND=interp ;;
    pip|pip3|pip3.[0-9]|pip3.[0-9][0-9]|pytest|alembic|uvicorn|ruff|black|mypy) KIND=tool ;;
    *) KIND=none ;;
  esac
  BASE="$b"
}

# --- percorre os segmentos
# Corta em &&, ||, ;, |, & e quebra de linha, mas so FORA de aspas: um
# `git commit -m "fix; rode pytest"` ou `printf '...python...'` nao vira comando.
# Redirecoes (`2>&1`, `&>`) nao separam. Segmentos saem separados por \036.
SEGMENTS=$(printf '%s' "$CMD" | awk 'BEGIN { RS = "\001"; SEP = "\036"; SQ = sprintf("%c", 39) } {
  out = ""; q = ""; n = length($0)
  for (i = 1; i <= n; i++) {
    c = substr($0, i, 1); two = substr($0, i, 2)
    if (q != "") {
      out = out c
      if (c == q) q = ""
      else if (c == "\\" && q == "\"" && i < n) { i++; out = out substr($0, i, 1) }
      continue
    }
    if (c == SQ || c == "\"") { q = c; out = out c; continue }
    if (c == "\\" && i < n)       { out = out two; i++; continue }
    if (two == ">&" || two == "&>") { out = out two; i++; continue }
    if (two == "&&" || two == "||") { out = out SEP; i++; continue }
    if (c == ";" || c == "|" || c == "&" || c == "\n") { out = out SEP; continue }
    out = out c
  }
  printf "%s%s", out, SEP
}')
BAD=""
FIX=""
while IFS= read -r -d $'\036' seg; do
  seg="${seg//$'\n'/ }"
  seg="${seg%$'\r'}"
  # primeiro token real: pula atribuicoes (FOO=bar), prefixos e aberturas de grupo
  first=""
  rest=""
  for tok in $seg; do
    if [ -z "$first" ]; then
      case "$tok" in
        *=*|'('|'{'|'!'|time|exec|command|nohup|env|sudo) continue ;;
      esac
      first="${tok#[(\{]}"
      first="${first%[)\}]}"   # `(cd src && pytest)`: o fecho do grupo cola no token
      rest="${seg#*"$tok"}"
      continue
    fi
    break
  done
  [ -n "$first" ] || continue

  # caminho explicito para o venv: ja esta certo
  case "$first" in
    *.venv/bin/*|*.venv/Scripts/*|*'.venv\Scripts\'*|*'$VIRTUAL_ENV'*|*'${VIRTUAL_ENV}'*) continue ;;
  esac

  kind_of "$first"
  [ "$KIND" = none ] && continue

  # o launcher do Windows aceita um seletor de versao: `py -3.12 -m pip ...`
  rest="${rest#"${rest%%[![:space:]]*}"}"
  rest="${rest%"${rest##*[![:space:]]}"}"
  if [ "$BASE" = py ]; then
    case "$rest" in
      -[0-9]*' '*) rest="${rest#* }" ;;
      -[0-9]*)     rest="" ;;
    esac
  fi

  if [ "$KIND" = interp ]; then
    fixed="$VENV_PY${rest:+ $rest}"
  else
    mod="$BASE"
    case "$mod" in pip*) mod=pip ;; esac
    fixed="$VENV_PY -m $mod${rest:+ $rest}"
  fi
  seg="${seg#"${seg%%[![:space:]]*}"}"
  BAD="${BAD}    ${seg%"${seg##*[![:space:]]}"}"$'\n'
  FIX="${FIX}    ${fixed}"$'\n'
done <<< "$SEGMENTS"

[ -n "$BAD" ] || exit 0

cat >&2 <<MSG
[venv-guard] Este projeto tem um virtualenv em .venv/, mas o comando usaria o
Python global:

$BAD
Rode pelo interpretador do projeto:

$FIX
Instalar no Python global nao da erro — ele funciona e rebaixa pacotes de
outras ferramentas da maquina. Por isso este comando e bloqueado, nao avisado.
MSG
exit 2
