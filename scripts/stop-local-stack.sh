#!/usr/bin/env bash
# Stop services started by scripts/run-local-stack.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PID_DIR="$ROOT/.local-stack"

if [[ ! -d "$PID_DIR" ]]; then
  echo "No local stack running (.local-stack not found)."
  exit 0
fi

stopped=0
for pid_file in "$PID_DIR"/*.pid; do
  [[ -f "$pid_file" ]] || continue
  name="$(basename "$pid_file" .pid)"
  pid="$(cat "$pid_file")"
  if kill -0 "$pid" 2>/dev/null; then
    # Kill process group when possible (npm/vite spawns children).
    pkill -P "$pid" 2>/dev/null || true
    kill "$pid" 2>/dev/null || true
    echo "  stopped $name (pid $pid)"
    stopped=$((stopped + 1))
  fi
  rm -f "$pid_file"
done

if [[ "$stopped" -eq 0 ]]; then
  echo "No running local stack processes found."
else
  echo "Local stack stopped."
fi
