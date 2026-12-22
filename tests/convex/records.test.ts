// convex/records.ts: tenant-scoped records + atomic counters behind the backend key.
import { convexTest } from "convex-test";
import { expect, test, vi, afterEach } from "vitest";
import schema from "./schema";
import { api } from "./_generated/api";

const modules = import.meta.glob("./**/!(*.*.*)*.*s");
afterEach(() => vi.unstubAllEnvs());
const K = { auth: "k3y" };

test("records are scoped by account and need the key", async () => {
  vi.stubEnv("ADPILOT_BACKEND_KEY", "k3y");
  const t = convexTest(schema, modules);
  await t.mutation(api.records.putRecord, { accountId: "acme", collection: "posts", rid: "p1",
    data: { caption: "A", status: "pending" }, updatedAt: 1, ...K });
  await t.mutation(api.records.putRecord, { accountId: "globex", collection: "posts", rid: "p1",
    data: { caption: "B", status: "posted" }, updatedAt: 2, ...K });
  expect((await t.query(api.records.getRecord, { accountId: "acme", collection: "posts", rid: "p1", ...K })).caption).toBe("A");
  const a = await t.query(api.records.listRecords, { accountId: "acme", collection: "posts", ...K });
  expect(a.map((r: any) => r.caption)).toEqual(["A"]);
  const pending = await t.query(api.records.listAllRecords, { collection: "posts", where: { status: "pending" }, ...K });
  expect(pending.map((r: any) => r.caption)).toEqual(["A"]);
  expect(await t.mutation(api.records.deleteRecord, { accountId: "globex", collection: "posts", rid: "p1", ...K })).toBe(true);
  expect(await t.query(api.records.getRecord, { accountId: "globex", collection: "posts", rid: "p1", ...K })).toBeNull();
  await expect(t.query(api.records.getRecord, { accountId: "acme", collection: "posts", rid: "p1" })).rejects.toThrow();
  await expect(t.mutation(api.records.putRecord, { accountId: "acme", collection: "posts", rid: "../x",
    data: {}, updatedAt: 1, ...K })).rejects.toThrow();
});

test("counters enforce the floor and draw down in order", async () => {
  vi.stubEnv("ADPILOT_BACKEND_KEY", "k3y");
  const t = convexTest(schema, modules);
  const key = { accountId: "acme", collection: "ent", rid: "bal" };
  expect(await t.mutation(api.records.addCounter, { ...key, field: "inc", delta: 5, now: 1, ...K })).toBe(5);
  await expect(t.mutation(api.records.addCounter, { ...key, field: "inc", delta: -6, floor: 0, now: 1, ...K }))
    .rejects.toThrow(/insufficient balance/);
  await t.mutation(api.records.setCounter, { ...key, field: "pur", value: 3, now: 1, ...K });
  expect(await t.mutation(api.records.setCounter, { ...key, field: "pur", value: 99, onlyIfAbsent: true, now: 1, ...K })).toBe(3);
  expect(await t.mutation(api.records.drawDown, { ...key, fields: ["inc", "pur"], amount: 7, now: 1, ...K }))
    .toEqual({ inc: 5, pur: 2 });
  await expect(t.mutation(api.records.drawDown, { ...key, fields: ["inc", "pur"], amount: 2, now: 1, ...K }))
    .rejects.toThrow(/insufficient balance/);
  expect(await t.query(api.records.getCounters, { ...key, ...K })).toEqual({ inc: 0, pur: 1 });
  expect(await t.query(api.records.getCounters, { ...key, accountId: "globex", ...K })).toEqual({});
});

test("control ledger checks all revisions before reserving any budget", async () => {
  vi.stubEnv("ADPILOT_BACKEND_KEY", "k3y");
  const t = convexTest(schema, modules);
  const accountId = "agency";
  const rows = [{rid:"daily", expected:0, value:{units:2}},
                {rid:"action", expected:0, value:{status:"reserved"}}];
  const apply = (changes: typeof rows) => t.mutation(api.records.commitControl, {accountId, rows:changes, ...K});
  await expect(t.mutation(api.records.commitControl, {accountId, rows})).rejects.toThrow();
  expect(await t.mutation(api.records.commitControl, {accountId, rows, expires:1, ...K})).toBe(false);
  expect(await apply(rows)).toBe(true);
  expect(await apply([{...rows[0],expected:1,value:{units:4}},rows[1]])).toBe(false);
  const key = {collection:"tool_control",rid:"daily",...K};
  expect((await t.query(api.records.getRecord,{accountId,...key})).units).toBe(2);
  expect(await t.query(api.records.getRecord,{accountId:"other",...key})).toBeNull();
  await expect(apply([rows[0],rows[0]])).rejects.toThrow();
});

test("device read fence observes revocation, expiry and independent worker updates", async () => {
  vi.stubEnv("ADPILOT_BACKEND_KEY", "k3y");
  const t = convexTest(schema, modules);
  const accountId = "agency";
  const rid = "private.desktop";
  const commit = (rows: {rid: string; expected: number; value?: object}[], expires?: number) =>
    t.mutation(api.records.commitControl, {accountId, rows, ...K, ...(expires === undefined ? {} : {expires})});
  const fence = [{rid, expected: 1}];
  expect(await commit([{rid, expected: 0, value: {job: {status: "approved"}}}])).toBe(true);
  expect(await commit(fence, 1)).toBe(false);
  expect(await commit(fence)).toBe(true);
  expect(await commit([{rid: "web.browser.v1", expected: 0, value: {items: []}}])).toBe(true);
  expect(await commit(fence)).toBe(true);
  expect(await commit([{rid, expected: 1, value: {audit: ["revoked"]}}])).toBe(true);
  expect(await commit(fence)).toBe(false);
  expect(await commit([{rid, expected: 1, value: {job: {status: "completed"}}}])).toBe(false);
  const row = await t.query(api.records.getRecord, {accountId, rid, collection: "tool_control", ...K});
  expect(row.seq).toBe(2);
  expect(row.job).toBeUndefined();
});
