#!/usr/bin/env bash

# Simple helper to start the ChatKit backend (similar to cat-lounge UX).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$PROJECT_ROOT"

# Resolve python command (prefer python3)
PYTHON_CMD=""
if command -v python3 &>/dev/null; then
  PYTHON_CMD="python3"
elif command -v python &>/dev/null; then
  PYTHON_CMD="python"
else
  echo "Error: neither python3 nor python found on PATH."
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "Creating virtual env in $PROJECT_ROOT/.venv ..."
  if command -v uv &>/dev/null; then
    uv venv .venv
  else
    "$PYTHON_CMD" -m venv .venv
  fi
fi

source .venv/bin/activate

echo "Installing backend deps (editable) ..."
if command -v uv &>/dev/null; then
  uv pip install -e . >/dev/null
else
  pip install -e . >/dev/null
fi

# Load env vars from the repo's .env.local (if present) so OPENAI_API_KEY
# does not need to be exported manually.
ENV_FILE="$PROJECT_ROOT/../.env.local"
if [ -z "${OPENAI_API_KEY:-}" ] && [ -f "$ENV_FILE" ]; then
  echo "Sourcing OPENAI_API_KEY from $ENV_FILE"
  # shellcheck disable=SC1090
  set -a
  . "$ENV_FILE"
  set +a
fi

# Also check the backend's own .env file
if [ -z "${OPENAI_API_KEY:-}" ] && [ -f "$PROJECT_ROOT/.env" ]; then
  echo "Sourcing OPENAI_API_KEY from $PROJECT_ROOT/.env"
  set -a
  . "$PROJECT_ROOT/.env"
  set +a
fi

# Strip trailing \r from OPENAI_API_KEY (Windows CRLF line endings in .env files)
OPENAI_API_KEY="${OPENAI_API_KEY%$'\r'}"
export OPENAI_API_KEY

if [ -z "${OPENAI_API_KEY:-}" ]; then
  echo "Set OPENAI_API_KEY in your environment or in .env.local before running this script."
  exit 1
fi

echo "Starting ChatKit backend on http://127.0.0.1:8001 ..."
exec uvicorn app.main:app --reload --host 127.0.0.1 --port 8001

