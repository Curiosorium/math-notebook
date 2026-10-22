#!/usr/bin/env bash
# Minimal demo entry: Python only; no Node/frontend build required.
set -euo pipefail
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
python_bin="${MATHNB_PYTHON:-}"
if [[ -z "$python_bin" ]]; then
  if [[ -x "$repo_root/.venv/bin/python" ]]; then
    python_bin="$repo_root/.venv/bin/python"
  elif [[ -x /workspace/.venvs/math-notebook/bin/python ]]; then
    python_bin=/workspace/.venvs/math-notebook/bin/python
  else
    python3 -m venv "$repo_root/.venv"
    python_bin="$repo_root/.venv/bin/python"
  fi
fi
if ! "$python_bin" -c 'import marimo, sympy' >/dev/null 2>&1; then
  "$python_bin" -m pip install -r requirements-workbench.txt
fi
port="${MATHNB_DEMO_PORT:-2735}"
if [[ ! "$port" =~ ^[0-9]+$ ]] || ((10#$port < 1 || 10#$port > 65535)); then
  echo 'MATHNB_DEMO_PORT must be an integer between 1 and 65535' >&2
  exit 2
fi
project="${MATHNB_DEMO_PROJECT:-$repo_root/.local/demo-project}"
echo "Demo gallery (on your own computer): http://127.0.0.1:$port/demo/"
echo 'Open the gallery, then choose Project Euler or Geometry & Topology.'
echo 'Keep this terminal open. Press Ctrl+C to stop.'
MATHNB_PYTHON="$python_bin" exec bash scripts/start_workbench.sh "$project" --port "$port"
