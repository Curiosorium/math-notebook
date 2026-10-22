#!/usr/bin/env bash
set -euo pipefail
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root/web"
export npm_config_cache="${npm_config_cache:-$repo_root/.local/npm-cache}"
npm ci --ignore-scripts
python3 "$repo_root/scripts/collect_notices.py"
npm run build
