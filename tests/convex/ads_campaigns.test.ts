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

test("deleteAdset removes only this account's row with that brand + created_at; deleteCampaign its record", async () => {
  vi.stubEnv("NODE_ENV", "production");
  vi.stubEnv("ADPILOT_ALLOW_OPEN_STORE", "1");
  const t = convexTest(schema, modules);
  const a = "acc_a", b = "acc_b", at = "2026-12-15T10:00:00+00:00";
  const row = (created_at: string) => ({ brand: "demo", objective: "awareness", variants: [], created_at });
  await t.mutation(api.ads.saveAdset, { adset: row(at), accountId: a });
  await t.mutation(api.ads.saveAdset, { adset: row("2026-12-15T11:00:00+00:00"), accountId: a });
  await t.mutation(api.ads.saveAdset, { adset: row(at), accountId: b });   // same brand + time, other tenant
  await t.mutation(api.ads.saveCampaign, { campaign: { id: "demo-awareness-1", brand: "demo", variant_ids: ["v1"] }, accountId: a });

  expect(await t.mutation(api.ads.deleteAdset, { brand: "demo", createdAt: at, accountId: a })).toBe(1);
  const left = await t.query(api.ads.listAdsets, { accountId: a });
  expect(left.map((r: any) => r.created_at)).toEqual(["2026-12-15T11:00:00+00:00"]);
  expect((await t.query(api.ads.listAdsets, { accountId: b })).length).toBe(1);   // untouched
  expect(await t.mutation(api.ads.deleteAdset, { brand: "demo", createdAt: at, accountId: a })).toBe(0);

  expect(await t.mutation(api.ads.deleteCampaign, { id: "demo-awareness-1", accountId: b })).toBe(false);
  expect((await t.query(api.ads.listCampaigns, { accountId: a })).length).toBe(1);
  expect(await t.mutation(api.ads.deleteCampaign, { id: "demo-awareness-1", accountId: a })).toBe(true);
  expect(await t.query(api.ads.listCampaigns, { accountId: a })).toEqual([]);
});

test("deleteAdset matches the stored 'Z' timestamp when the dashboard sends '+00:00' (and the reverse)", async () => {
  vi.stubEnv("NODE_ENV", "production");
  vi.stubEnv("ADPILOT_ALLOW_OPEN_STORE", "1");
  const t = convexTest(schema, modules);
  const a = "acc_a";
  const row = (created_at: string) => ({ brand: "demo", objective: "awareness", variants: [], created_at });
  // the backend stores pydantic's JSON form (microseconds + Z); the history row key is isoformat (+00:00)
  await t.mutation(api.ads.saveAdset, { adset: row("2026-12-15T20:05:05.454068Z"), accountId: a });
  await t.mutation(api.ads.saveAdset, { adset: row("2026-12-15T21:00:00+00:00"), accountId: a });
  await t.mutation(api.ads.saveAdset, { adset: row("2026-12-15T22:00:00.000000Z"), accountId: a });
  expect(await t.mutation(api.ads.deleteAdset, { brand: "demo", createdAt: "2026-12-15T20:05:05.454068+00:00", accountId: a })).toBe(1);
  expect(await t.mutation(api.ads.deleteAdset, { brand: "demo", createdAt: "2026-12-15T21:00:00Z", accountId: a })).toBe(1);
  // a different second never matches
  expect(await t.mutation(api.ads.deleteAdset, { brand: "demo", createdAt: "2026-12-15T22:00:01+00:00", accountId: a })).toBe(0);
  expect((await t.query(api.ads.listAdsets, { accountId: a })).length).toBe(1);
});
