#!/bin/sh
# Run the whole app locally (without Docker): FastAPI backend on :8000, Vite frontend on :5173.
# Works from any folder; safe to re-run. Press Ctrl+C to stop both servers.
set -eu

ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
BACKEND_PORT=8000 # frontend/vite.config.ts proxies /api here

# --- Python 3.10+ (the system python3 on macOS is often too old) ----------------------------
find_python() {
  for candidate in ${PYTHON:-} python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" >/dev/null 2>&1 &&
      "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
      echo "$candidate"
      return 0
    fi
  done
  return 1
}

if ! command -v npm >/dev/null 2>&1; then
  echo "npm not found: install Node.js 20+ first." >&2
  exit 1
fi

# --- backend setup --------------------------------------------------------------------------
cd "$BACKEND"
if [ ! -x .venv/bin/python ]; then
  PY="$(find_python)" || { echo "Python 3.10+ not found (set PYTHON=/path/to/python3.x)." >&2; exit 1; }
  echo "Creating backend/.venv with $PY"
  "$PY" -m venv .venv
fi
echo "Installing backend requirements"
.venv/bin/pip install --quiet --disable-pip-version-check -r requirements.txt

if [ ! -f .env ]; then
  echo "Creating backend/.env from .env.example (set SECRET_KEY and LLM_MODEL there)"
  cp .env.example .env
fi

echo "Seeding database (demo user + sample CSVs into empty tables)"
.venv/bin/python -m app.seed

# --- start backend in the background; both servers are stopped when this script exits -------
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port "$BACKEND_PORT" --reload &
BACKEND_PID=$!
FRONTEND_PID=""
cleanup() {
  trap - EXIT INT TERM
  echo "Stopping servers"
  kill $FRONTEND_PID "$BACKEND_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT TERM

echo "Waiting for the backend on port $BACKEND_PORT"
i=0
until curl -fs "http://127.0.0.1:$BACKEND_PORT/api/health" >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -ge 30 ] || ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "Backend did not start (is port $BACKEND_PORT already in use?)" >&2
    exit 1
  fi
  sleep 1
done

# --- frontend -------------------------------------------------------------------------------
cd "$FRONTEND"
if [ ! -f node_modules/.package-lock.json ] || [ package-lock.json -nt node_modules/.package-lock.json ]; then
  echo "Installing frontend dependencies"
  npm install
fi

echo "Open http://localhost:5173 and sign in as alice.white@crm.com / test@123"
# Run Vite directly (npm would leave a stray child process) and wait, so Ctrl+C stops both servers.
./node_modules/.bin/vite &
FRONTEND_PID=$!
wait "$FRONTEND_PID"
