// users:hasAnyUser answers with one indexed read and is behind the backend key.
import { convexTest } from "convex-test";
import { expect, test, vi, afterEach } from "vitest";
import schema from "./schema";
import { api } from "./_generated/api";

const modules = import.meta.glob("./**/!(*.*.*)*.*s");
afterEach(() => vi.unstubAllEnvs());

test("hasAnyUser is false on an empty table, true after a save, and needs the key", async () => {
  vi.stubEnv("ADPILOT_BACKEND_KEY", "k3y");
  const t = convexTest(schema, modules);
  expect(await t.query(api.users.hasAnyUser, { auth: "k3y" })).toBe(false);
  await t.mutation(api.users.saveUser, {
    userId: "u1", email: "a@x.com", name: "A", passwordHash: "h", platformAdmin: true,
    createdAt: "2026-12-11T00:00:00Z", auth: "k3y",
  });
  expect(await t.query(api.users.hasAnyUser, { auth: "k3y" })).toBe(true);
  await expect(t.query(api.users.hasAnyUser, { auth: "wrong" })).rejects.toThrow();
  await expect(t.query(api.users.hasAnyUser, {})).rejects.toThrow();
});
