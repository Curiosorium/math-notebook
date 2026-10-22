#!/usr/bin/env bash
set -euo pipefail
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
if [[ $# -eq 0 ]]; then
  echo 'Usage: bash scripts/start_workbench.sh /absolute/project/directory [--no-compute] [--port 2730]' >&2
  exit 2
fi
python_bin="${MATHNB_PYTHON:-python3}"
if [[ -z "${MATHNB_PYTHON:-}" && -x /workspace/.venvs/math-notebook/bin/python ]]; then
  python_bin=/workspace/.venvs/math-notebook/bin/python
elif [[ -z "${MATHNB_PYTHON:-}" && -x "$repo_root/.venv/bin/python" ]]; then
  python_bin="$repo_root/.venv/bin/python"
fi
export PYTHONPATH="$repo_root/mathnb:$repo_root${PYTHONPATH:+:$PYTHONPATH}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$repo_root/.local/config}"
export XDG_STATE_HOME="${XDG_STATE_HOME:-$repo_root/.local/state}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$repo_root/.local/cache}"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_STATE_HOME" "$XDG_CACHE_HOME"
exec "$python_bin" -m mathnb_web.server "$@"
