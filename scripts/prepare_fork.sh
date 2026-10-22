#!/usr/bin/env bash
set -euo pipefail
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
upstream_commit=b0e402345e0a0c0731e745c8e1183ef0840804b2
if [ ! -d upstream ]; then
  git clone --depth 1 --branch 0.25.2 https://github.com/marimo-team/marimo.git upstream
fi
actual_commit="$(git -C upstream rev-parse HEAD)"
if [ "$actual_commit" != "$upstream_commit" ]; then
  echo "Unexpected upstream revision: $actual_commit. Preserve local work and use marimo 0.25.2." >&2
  exit 1
fi
if git -C upstream apply --reverse --check "$repo_root/patches/marimo-0.25.2.patch" 2>/dev/null; then
  echo 'Fork patch already applied.'
else
  git -C upstream apply --check "$repo_root/patches/marimo-0.25.2.patch"
  git -C upstream apply "$repo_root/patches/marimo-0.25.2.patch"
fi
cd upstream
export COREPACK_HOME="${COREPACK_HOME:-/workspace/.cache/corepack}"
corepack pnpm install --frozen-lockfile --store-dir /workspace/.cache/pnpm
corepack pnpm --filter @marimo-team/llm-info codegen
corepack pnpm --filter @marimo-team/frontend typecheck
NODE_OPTIONS=--max-old-space-size=8192 corepack pnpm --filter @marimo-team/frontend build --outDir ../marimo/_static
