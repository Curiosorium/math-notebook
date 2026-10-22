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
dependencies_ready() {
  "$python_bin" - "$repo_root/requirements-workbench.txt" <<'PYTHON'
import importlib.metadata
from pathlib import Path
import sys

for line in Path(sys.argv[1]).read_text().splitlines():
    requirement = line.split("#", 1)[0].strip()
    if not requirement:
        continue
    name, expected = requirement.split("==")
    try:
        if importlib.metadata.version(name) != expected:
            raise SystemExit(1)
    except importlib.metadata.PackageNotFoundError:
        raise SystemExit(1)
# Also catch an installed package with missing or broken transitive dependencies.
import marimo
import sympy
PYTHON
}
if ! dependencies_ready; then
  echo 'Installing the pinned computation dependencies…'
  "$python_bin" -m pip install -r requirements-workbench.txt
  dependencies_ready
fi
port="${MATHNB_DEMO_PORT:-2735}"
if [[ ! "$port" =~ ^[0-9]+$ ]] || ((10#$port < 1 || 10#$port > 65535)); then
  echo 'MATHNB_DEMO_PORT must be an integer between 1 and 65535' >&2
  exit 2
fi
project="${MATHNB_DEMO_PROJECT:-$repo_root/.local/demo-project}"
echo 'Checking real marimo execution before starting the server…'
"$python_bin" scripts/check_compute.py
echo "Demo gallery (on your own computer): http://127.0.0.1:$port/demo/"
echo 'Open the gallery, then choose Project Euler or Geometry & Topology.'
echo 'Keep this terminal open. Press Ctrl+C to stop.'
MATHNB_PYTHON="$python_bin" exec bash scripts/start_workbench.sh "$project" --port "$port"
