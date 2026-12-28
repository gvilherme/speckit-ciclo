#!/usr/bin/env bash
# Roda o agente no Copilot CLI de verdade, com HOME isolado e modelo falso.
# Uso: no_copilot.sh <repo-ficticio> <roteiro.json> <saida.jsonl> [args do copilot]
set -euo pipefail
aqui="$(cd "$(dirname "$0")/.." && pwd)"
repo="$1" roteiro="$(realpath "$2")" log="$(realpath -m "$3")"; shift 3
casa="$(mktemp -d)"
mkdir -p "$casa/.copilot" && cp -r "$aqui/copilot/." "$casa/.copilot/"
porta=$((20000 + RANDOM % 20000))
: > "$log"
python3 "$aqui/testes/modelo_falso.py" "$porta" "$roteiro" "$log" & srv=$!
trap 'kill $srv; rm -rf "$casa"' EXIT
sleep 1
cd "$repo"
env -i PATH="$PATH" HOME="$casa" JAVA_TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:-}" MAVEN_ARGS="-Dmaven.repo.local=$HOME/.m2/repository" \
  COPILOT_OFFLINE=true COPILOT_AUTO_UPDATE=false \
  COPILOT_PROVIDER_BASE_URL="http://127.0.0.1:$porta/v1" COPILOT_PROVIDER_TYPE=openai COPILOT_MODEL=falso \
  timeout 240 "${COPILOT_BIN:-copilot}" --trust-folder --allow-all-tools --no-ask-user -p "revise a mudança" "$@"
