// Untyped api/internal proxies via the public anyApi — api.users.listUsers resolves to
// the "users:listUsers" reference exactly like the generated proxy. Harness-only.
import { anyApi } from "convex/server";
export const api = anyApi;
export const internal = anyApi;
