// The adCampaigns table round-trip against the REAL Convex functions: save a campaign,
// list it, get it back. Guards the "campaigns cannot be saved" regression.
import { convexTest } from "convex-test";
import { expect, test, vi, afterEach } from "vitest";
import schema from "./schema";
import { api } from "./_generated/api";

const modules = import.meta.glob("./**/!(*.*.*)*.*s");
afterEach(() => vi.unstubAllEnvs());

test("saveCampaign persists to adCampaigns and listCampaigns/getCampaign return it", async () => {
  vi.stubEnv("NODE_ENV", "production");          // Convex injects this in prod
  vi.stubEnv("ADPILOT_ALLOW_OPEN_STORE", "1");     // dev opt-in: this test is about the table, not auth
  const t = convexTest(schema, modules);
  const acc = "acc_1";
  const campaign = { id: "demo-awareness-abc123", brand: "demo", platform: "meta",
    objective: "awareness", daily_budget: 0, currency: "EUR", status: "draft",
    variant_ids: ["demo-meta-1", "demo-meta-2"] };

  expect(await t.query(api.ads.listCampaigns, { accountId: acc })).toEqual([]);
  await t.mutation(api.ads.saveCampaign, { campaign, accountId: acc });

  const list = await t.query(api.ads.listCampaigns, { accountId: acc });
  expect(list.length).toBe(1);
  expect(list[0].id).toBe("demo-awareness-abc123");
  expect(list[0].brand).toBe("demo");

  const got = await t.query(api.ads.getCampaign, { id: "demo-awareness-abc123", accountId: acc });
  expect(got.brand).toBe("demo");
  expect(got.variant_ids.length).toBe(2);

  // tenant scoping: another account sees nothing
  expect(await t.query(api.ads.listCampaigns, { accountId: "acc_2" })).toEqual([]);
});
