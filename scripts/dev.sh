#!/usr/bin/env bash
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if ! command -v uv >/dev/null 2>&1; then
  echo "Error: no se encontró 'uv' en el PATH. Instálalo desde https://docs.astral.sh/uv/ antes de continuar." >&2
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "Error: no se encontró 'npm' en el PATH. Instala Node.js (con npm) antes de continuar." >&2
  exit 1
fi

if [[ ! -d "$RAIZ/web/node_modules" ]]; then
  echo "Error: falta la carpeta 'web/node_modules'." >&2
  echo "Instala las dependencias del frontend con:" >&2
  echo "  npm --prefix web install" >&2
  exit 1
fi

if [[ -z "${OPENCODE_GO_API_KEY:-}" && -z "${DEEPSEEK_API_KEY:-}" ]]; then
  echo "Aviso: no están definidas OPENCODE_GO_API_KEY ni DEEPSEEK_API_KEY."
  echo "  Igual puedes revisar documentos ya procesados y extraer tablas de tarifas deterministas;"
  echo "  los bloques que requieren LLM quedarán sin extracción hasta configurar una clave."
  echo ""
fi

PID_MOTOR=""
PID_WEB=""
LIMPIANDO=0

limpiar() {
  local codigo=$?
  if [[ "$LIMPIANDO" -eq 1 ]]; then
    return
  fi
  LIMPIANDO=1
  trap - INT TERM EXIT

  echo ""
  echo "Deteniendo Folio · ICA..."
  for pid in "$PID_WEB" "$PID_MOTOR"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      if command -v pkill >/dev/null 2>&1; then
        pkill -TERM -P "$pid" 2>/dev/null || true
      fi
      kill -TERM "$pid" 2>/dev/null || true
    fi
  done

  for pid in "$PID_WEB" "$PID_MOTOR"; do
    if [[ -n "$pid" ]]; then
      wait "$pid" 2>/dev/null || true
    fi
  done

  exit "$codigo"
}

trap limpiar INT TERM EXIT

echo "Iniciando Folio · ICA desde: $RAIZ"
echo "  - Interfaz Folio · ICA:   http://localhost:3000"
echo "  - API local del motor:    http://127.0.0.1:8000/docs"
echo "Pulsa Ctrl+C para detener ambos servicios."
echo ""

uv run --directory "$RAIZ/motor" motor servir --host 127.0.0.1 --port 8000 &
PID_MOTOR=$!

npm --prefix "$RAIZ/web" run dev &
PID_WEB=$!

wait -n "$PID_MOTOR" "$PID_WEB"
