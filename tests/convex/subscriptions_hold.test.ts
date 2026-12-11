// The subscriptions table keeps the admin hold and past-due start as their own fields,
// and a later save that sends adminHold:false clears the hold (patch semantics).
import { convexTest } from "convex-test";
import { expect, test, vi, afterEach } from "vitest";
import schema from "./schema";
import { api } from "./_generated/api";

const modules = import.meta.glob("./**/!(*.*.*)*.*s");
afterEach(() => vi.unstubAllEnvs());

test("adminHold and pastDueSince round-trip and the hold can be cleared", async () => {
  vi.stubEnv("ADPILOT_BACKEND_KEY", "k3y");
  const t = convexTest(schema, modules);
  const base = { accountId: "acc_1", plan: "pro", credits: { included: 1000, purchased: 0, used: 0 },
    createdAt: "2026-12-01T00:00:00Z", auth: "k3y" };

  await t.mutation(api.subscriptions.saveSubscription,
    { ...base, status: "past_due", adminHold: true, pastDueSince: "2026-12-10T00:00:00Z" });
  let got = await t.query(api.subscriptions.getSubscription, { accountId: "acc_1", auth: "k3y" });
  expect(got.adminHold).toBe(true);
  expect(got.pastDueSince).toBe("2026-12-10T00:00:00Z");
  expect(got.status).toBe("past_due");

  await t.mutation(api.subscriptions.saveSubscription, { ...base, status: "active", adminHold: false });
  got = await t.query(api.subscriptions.getSubscription, { accountId: "acc_1", auth: "k3y" });
  expect(got.adminHold).toBe(false);
  expect(got.status).toBe("active");
});
