#!/usr/bin/env bash
# Offline regression runner for the Convex backend-key guard.
#
# Runs tests/convex/backend_auth.test.ts against the REAL Convex functions using
# Convex's official convex-test harness. Needs no Convex deployment, no login and no
# network beyond the npm install. It builds a throwaway harness in a temp dir so the
# repo's convex/ stays pristine and nothing here touches `convex deploy`.
#
# Usage:  bash tests/convex/run.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
HERE="$REPO_ROOT/tests/convex"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "• Building harness in $WORK"
mkdir -p "$WORK/convex/_generated"
# The genuine functions + schema under test:
cp "$REPO_ROOT"/convex/*.ts "$WORK/convex/"
# Codegen stand-ins built from public convex/server primitives (real _generated is
# produced by `npx convex codegen`; we avoid needing a deployment):
cp "$HERE"/shims/server.js "$WORK/convex/_generated/server.js"
cp "$HERE"/shims/api.js    "$WORK/convex/_generated/api.js"
# The test itself:
cp "$HERE"/backend_auth.test.ts "$WORK/convex/backend_auth.test.ts"

cat > "$WORK/vitest.config.ts" <<'CFG'
import { defineConfig } from "vitest/config";
export default defineConfig({
  test: { environment: "node", server: { deps: { inline: ["convex-test"] } } },
});
CFG

cd "$WORK"
npm init -y >/dev/null 2>&1
echo "• Installing toolchain (convex, convex-test, vitest)…"
npm install --no-audit --no-fund \
  "convex@^1.17.0" "convex-test@^0.0.76" "vitest@^2.1.0" "@edge-runtime/vm" >/dev/null 2>&1

echo "• Running the real Convex functions…"
npx vitest run
