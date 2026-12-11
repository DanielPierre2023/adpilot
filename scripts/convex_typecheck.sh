#!/usr/bin/env bash
# Type-check convex/*.ts offline: copies the functions to a temp dir, writes the
# generated-code stubs `npx convex codegen` would produce (typed against
# convex/schema.ts, so index names and fields are checked), and runs tsc.
# Needs Node + npm; touches no deployment.   Usage: bash scripts/convex_typecheck.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cp -r "$ROOT/convex" "$WORK/convex"
rm -rf "$WORK/convex/_generated" && mkdir -p "$WORK/convex/_generated"
cat > "$WORK/convex/_generated/server.ts" <<'TS'
import {
  queryGeneric, mutationGeneric, internalQueryGeneric, internalMutationGeneric, actionGeneric,
  internalActionGeneric, httpActionGeneric,
  type QueryBuilder, type MutationBuilder, type ActionBuilder, type HttpActionBuilder,
  type DataModelFromSchemaDefinition,
} from "convex/server";
import schema from "../schema";
export type DataModel = DataModelFromSchemaDefinition<typeof schema>;
export const query: QueryBuilder<DataModel, "public"> = queryGeneric;
export const internalQuery: QueryBuilder<DataModel, "internal"> = internalQueryGeneric;
export const mutation: MutationBuilder<DataModel, "public"> = mutationGeneric;
export const internalMutation: MutationBuilder<DataModel, "internal"> = internalMutationGeneric;
export const action: ActionBuilder<DataModel, "public"> = actionGeneric;
export const internalAction: ActionBuilder<DataModel, "internal"> = internalActionGeneric;
export const httpAction: HttpActionBuilder = httpActionGeneric;
TS
cat > "$WORK/convex/_generated/api.ts" <<'TS'
import { anyApi } from "convex/server";
export const api: any = anyApi;
export const internal: any = anyApi;
TS
cat > "$WORK/tsconfig.json" <<'JSON'
{"compilerOptions":{"target":"es2022","module":"esnext","moduleResolution":"bundler","strict":true,
 "noEmit":true,"skipLibCheck":true,"lib":["es2022","dom"],"types":["node"]},"include":["convex/**/*.ts"]}
JSON
cd "$WORK"
npm init -y >/dev/null 2>&1
npm install --no-audit --no-fund "convex@^1.17.0" typescript @types/node >/dev/null 2>&1
npx tsc -p . && echo "convex typecheck OK"
