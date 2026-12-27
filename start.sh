#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

if [ ! -d ".venv" ]; then
  echo "Virtual environment not found. Running ./setup.sh first..."
  ./setup.sh
fi

source .venv/bin/activate

if [ "${1:-}" = "--dev" ]; then
  echo "Starting in DEV mode (FastAPI :8000 + Vite :5173)..."
  (cd backend && uvicorn main:app --reload --host 127.0.0.1 --port 8000) &
  BACK_PID=$!
  trap "kill $BACK_PID 2>/dev/null || true" EXIT
  cd frontend && npm run dev
else
  echo "Starting Local Chess Coach at http://127.0.0.1:8000 ..."
  (sleep 1.5 && xdg-open "http://127.0.0.1:8000" >/dev/null 2>&1 || true) &
  cd backend
  exec uvicorn main:app --host 127.0.0.1 --port 8000
fi
