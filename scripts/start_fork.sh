#!/usr/bin/env bash
set -euo pipefail
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
export PYTHONPATH="$repo_root/upstream:$repo_root/mathnb:$repo_root${PYTHONPATH:+:$PYTHONPATH}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-/workspace/.config}"
export XDG_STATE_HOME="${XDG_STATE_HOME:-/workspace/.local/state}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-/workspace/.cache}"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_STATE_HOME" "$XDG_CACHE_HOME"
exec "${MATHNB_PYTHON:-/workspace/.venvs/math-notebook/bin/python}" -m marimo edit --headless --no-token --host 127.0.0.1 --port "${MATHNB_PORT:-2718}" --skip-update-check "$@"
