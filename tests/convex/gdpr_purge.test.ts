// convex/gdpr.ts: purgeAccount erases one tenant only and refuses the house
// workspace and platform-global data.
import { convexTest } from "convex-test";
import { expect, test, vi, afterEach } from "vitest";
import schema from "./schema";
import { api } from "./_generated/api";

const modules = import.meta.glob("./**/!(*.*.*)*.*s");
afterEach(() => vi.unstubAllEnvs());
const K = { auth: "k3y" };

test("purgeAccount deletes one tenant's records and nothing else", async () => {
  vi.stubEnv("ADPILOT_BACKEND_KEY", "k3y");
  const t = convexTest(schema, modules);
  for (const accountId of ["acme", "globex", "__platform__"]) {
    await t.mutation(api.records.putRecord, { accountId, collection: "posts", rid: "p1",
      data: { caption: accountId }, updatedAt: 1, ...K });
  }
  expect(await t.mutation(api.gdpr.purgeAccount, { accountId: "acme", table: "records", ...K })).toBe(1);
  expect(await t.mutation(api.gdpr.purgeAccount, { accountId: "acme", table: "records", ...K })).toBe(0);
  expect(await t.query(api.records.getRecord, { accountId: "acme", collection: "posts", rid: "p1", ...K })).toBeNull();
  expect((await t.query(api.records.getRecord, { accountId: "globex", collection: "posts", rid: "p1", ...K })).caption)
    .toBe("globex");
  for (const accountId of ["default", "__platform__"]) {
    await expect(t.mutation(api.gdpr.purgeAccount, { accountId, table: "records", ...K })).rejects.toThrow(/invalid account/);
  }
  expect((await t.query(api.records.getRecord, { accountId: "__platform__", collection: "posts", rid: "p1", ...K })).caption)
    .toBe("__platform__");
  await expect(t.mutation(api.gdpr.purgeAccount, { accountId: "acme", table: "users", ...K })).rejects.toThrow(/not purgeable/);
  await expect(t.mutation(api.gdpr.purgeAccount, { accountId: "acme", table: "records" })).rejects.toThrow();
});
