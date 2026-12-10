// Stand-in for Convex codegen output, built from PUBLIC convex/server primitives.
// The real convex/_generated/server.js is these same generic wrappers with DataModel
// types layered on; at runtime they are identical, so the functions under test are
// the genuine ones. Used only by the offline test harness (see run.sh); the real
// _generated is produced by `npx convex codegen` and is never committed.
import {
  queryGeneric, mutationGeneric,
  internalQueryGeneric, internalMutationGeneric,
  actionGeneric, internalActionGeneric, httpActionGeneric,
} from "convex/server";
export const query = queryGeneric;
export const mutation = mutationGeneric;
export const internalQuery = internalQueryGeneric;
export const internalMutation = internalMutationGeneric;
export const action = actionGeneric;
export const internalAction = internalActionGeneric;
export const httpAction = httpActionGeneric;
