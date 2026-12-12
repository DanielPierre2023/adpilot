#!/usr/bin/env bash
# Offline tests for the Cloudflare Worker (deploy/cloudflare/worker/index.ts).
# Builds a throwaway harness in a temp dir (vitest; @cloudflare/containers is mocked),
# so nothing touches the deploy directory or any Cloudflare account.
# Usage:  bash tests/worker/run.sh
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cp "$REPO_ROOT/deploy/cloudflare/worker/index.ts" "$WORK/index.ts"
cp "$REPO_ROOT/tests/worker/worker.test.ts" "$WORK/worker.test.ts"
cd "$WORK"
npm init -y >/dev/null 2>&1
npm install --no-audit --no-fund "vitest@^2.1.0" >/dev/null 2>&1
npx vitest run
