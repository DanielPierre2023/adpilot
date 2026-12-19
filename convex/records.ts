import { mutation, query } from "./_generated/server";
import { v } from "convex/values";
import { assertBackend } from "./lib";

// Generic tenant-scoped records + atomic counters — the Convex side of
// adpilot/store/records.py (ConvexStore calls these). Every gateway requires the
// backend key (assertBackend, fail closed). The Python store validates names
// before calling; the checks below repeat them so a bad call can't create rows
// outside the contract.
//
// Atomicity: each mutation here is one Convex transaction (serializable), so
// addCounter's floor check and its write, and drawDown's multi-field debit, can
// never interleave with a concurrent change.

const COLL_RE = /^[a-z][a-z0-9_]{0,47}$/;
const RID_RE = /^[A-Za-z0-9_.:-]{1,128}$/;
const ACCT_RE = /^([a-z0-9_-]{1,64}|__platform__)$/;
const FIELD_RE = /^[A-Za-z][A-Za-z0-9_]{0,63}$/;
const MAX_LIMIT = 1000;
const MAX_SCAN = 5000; // rows examined per list call when a `where` filter is applied

function checkNames(accountId: string | null, collection: string, rid?: string) {
  if (accountId !== null && !ACCT_RE.test(accountId)) throw new Error("invalid account id");
  if (!COLL_RE.test(collection)) throw new Error("invalid collection name");
  if (rid !== undefined && !RID_RE.test(rid)) throw new Error("invalid record id");
}

function matches(data: any, where: any): boolean {
  if (!where) return true;
  for (const k of Object.keys(where)) {
    const a = data ? data[k] : undefined;
    const b = where[k];
    if (JSON.stringify(a === undefined ? null : a) !== JSON.stringify(b === undefined ? null : b)) return false;
  }
  return true;
}

function clamp(limit: number | undefined): number {
  const n = Math.floor(limit ?? 200);
  return Math.max(1, Math.min(MAX_LIMIT, isFinite(n) ? n : 200));
}

async function findRecord(ctx: any, accountId: string, collection: string, rid: string) {
  return await ctx.db
    .query("records")
    .withIndex("by_collection_rid", (q: any) =>
      q.eq("collection", collection).eq("rid", rid).eq("accountId", accountId))
    .unique();
}

async function findCounter(ctx: any, accountId: string, collection: string, rid: string) {
  return await ctx.db
    .query("counters")
    .withIndex("by_key", (q: any) =>
      q.eq("accountId", accountId).eq("collection", collection).eq("rid", rid))
    .unique();
}

async function writeCounter(ctx: any, row: any, key: any, values: any, now: number) {
  if (row) await ctx.db.patch(row._id, { values, updatedAt: now });
  else await ctx.db.insert("counters", { ...key, values, updatedAt: now });
}

// -- records ------------------------------------------------------------------
export const putRecord = mutation({
  args: { accountId: v.string(), collection: v.string(), rid: v.string(), data: v.any(),
          updatedAt: v.number(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, collection, rid, data, updatedAt, auth }) => {
    assertBackend(auth);
    checkNames(accountId, collection, rid);
    const row = await findRecord(ctx, accountId, collection, rid);
    if (row) await ctx.db.patch(row._id, { data, updatedAt });
    else await ctx.db.insert("records", { accountId, collection, rid, data, updatedAt });
    return data;
  },
});

export const getRecord = query({
  args: { accountId: v.string(), collection: v.string(), rid: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, collection, rid, auth }) => {
    assertBackend(auth);
    checkNames(accountId, collection, rid);
    const row = await findRecord(ctx, accountId, collection, rid);
    return row ? row.data : null;
  },
});

export const listRecords = query({
  args: { accountId: v.string(), collection: v.string(), where: v.optional(v.any()),
          limit: v.optional(v.number()), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, collection, where, limit, auth }) => {
    assertBackend(auth);
    checkNames(accountId, collection);
    const n = clamp(limit);
    const q = ctx.db
      .query("records")
      .withIndex("by_account_collection", (q: any) => q.eq("accountId", accountId).eq("collection", collection))
      .order("desc");
    const out: any[] = [];
    let scanned = 0;
    for await (const row of q) {
      if (++scanned > MAX_SCAN) break;
      if (matches(row.data, where)) out.push(row.data);
      if (out.length >= n) break;
    }
    return out;
  },
});

// Platform-internal: one collection across every account (job runner, scheduler,
// admin console). Never wired to a tenant request without a platform-admin check.
export const listAllRecords = query({
  args: { collection: v.string(), where: v.optional(v.any()), limit: v.optional(v.number()),
          auth: v.optional(v.string()) },
  handler: async (ctx, { collection, where, limit, auth }) => {
    assertBackend(auth);
    checkNames(null, collection);
    const n = clamp(limit);
    const q = ctx.db
      .query("records")
      .withIndex("by_collection_updated", (q: any) => q.eq("collection", collection))
      .order("desc");
    const out: any[] = [];
    let scanned = 0;
    for await (const row of q) {
      if (++scanned > MAX_SCAN) break;
      if (matches(row.data, where)) out.push(row.data);
      if (out.length >= n) break;
    }
    return out;
  },
});

export const deleteRecord = mutation({
  args: { accountId: v.string(), collection: v.string(), rid: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, collection, rid, auth }) => {
    assertBackend(auth);
    checkNames(accountId, collection, rid);
    const row = await findRecord(ctx, accountId, collection, rid);
    if (!row) return false;
    await ctx.db.delete(row._id);
    return true;
  },
});

// -- counters -----------------------------------------------------------------
export const getCounters = query({
  args: { accountId: v.string(), collection: v.string(), rid: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, collection, rid, auth }) => {
    assertBackend(auth);
    checkNames(accountId, collection, rid);
    const row = await findCounter(ctx, accountId, collection, rid);
    return row ? row.values : {};
  },
});

// Add `delta` to one field. Throws "insufficient balance" (changing nothing) when the
// result would fall below `floor`. Returns the new value.
export const addCounter = mutation({
  args: { accountId: v.string(), collection: v.string(), rid: v.string(), field: v.string(),
          delta: v.number(), floor: v.optional(v.number()), now: v.number(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, collection, rid, field, delta, floor, now, auth }) => {
    assertBackend(auth);
    checkNames(accountId, collection, rid);
    if (!FIELD_RE.test(field)) throw new Error("invalid counter field");
    const row = await findCounter(ctx, accountId, collection, rid);
    const values = { ...(row ? row.values : {}) };
    const next = (values[field] ?? 0) + delta;
    if (floor !== undefined && next < floor) {
      throw new Error(`insufficient balance: ${field} available=${values[field] ?? 0}`);
    }
    values[field] = next;
    await writeCounter(ctx, row, { accountId, collection, rid }, values, now);
    return next;
  },
});

// Set one field; with onlyIfAbsent the existing value is kept. Returns the field's value.
export const setCounter = mutation({
  args: { accountId: v.string(), collection: v.string(), rid: v.string(), field: v.string(),
          value: v.number(), onlyIfAbsent: v.optional(v.boolean()), now: v.number(),
          auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, collection, rid, field, value, onlyIfAbsent, now, auth }) => {
    assertBackend(auth);
    checkNames(accountId, collection, rid);
    if (!FIELD_RE.test(field)) throw new Error("invalid counter field");
    const row = await findCounter(ctx, accountId, collection, rid);
    const values = { ...(row ? row.values : {}) };
    if (onlyIfAbsent && field in values) return values[field];
    values[field] = value;
    await writeCounter(ctx, row, { accountId, collection, rid }, values, now);
    return value;
  },
});

// Take `amount` from `fields` in order (each floored at 0) in ONE transaction. Throws
// "insufficient balance" (changing nothing) when their sum is short. Returns
// { field: taken }.
export const drawDown = mutation({
  args: { accountId: v.string(), collection: v.string(), rid: v.string(), fields: v.array(v.string()),
          amount: v.number(), now: v.number(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, collection, rid, fields, amount, now, auth }) => {
    assertBackend(auth);
    checkNames(accountId, collection, rid);
    for (const f of fields) if (!FIELD_RE.test(f)) throw new Error("invalid counter field");
    if (amount < 0) throw new Error("amount must be >= 0");
    const row = await findCounter(ctx, accountId, collection, rid);
    const values = { ...(row ? row.values : {}) };
    let avail = 0;
    for (const f of fields) avail += Math.max(0, values[f] ?? 0);
    if (avail < amount) throw new Error(`insufficient balance: available=${avail}`);
    const taken: Record<string, number> = {};
    let left = amount;
    for (const f of fields) {
      const t = Math.min(Math.max(0, values[f] ?? 0), left);
      if (t) values[f] = (values[f] ?? 0) - t;
      taken[f] = t;
      left -= t;
    }
    await writeCounter(ctx, row, { accountId, collection, rid }, values, now);
    return taken;
  },
});

// Optimistic transaction for the tool policy, action ledger and daily budget.
// A row with no value is a read fence (e.g. the policy at confirmation time).
export const commitControl = mutation({
  args: { accountId: v.string(), auth: v.optional(v.string()), expires: v.optional(v.number()),
    rows: v.array(v.object({ rid: v.string(), expected: v.number(), value: v.optional(v.any()) })) },
  handler: async (ctx, { accountId, auth, expires, rows }) => {
    assertBackend(auth);
    const collection = "tool_control";
    if (!rows.length || rows.length > 6 || new Set(rows.map(r => r.rid)).size !== rows.length)
      throw new Error("invalid control transaction");
    const now = Date.now() / 1000;
    if (expires !== undefined && now >= expires) return false;
    const pending = [];
    for (const { rid, expected, value } of rows) {
      checkNames(accountId, collection, rid);
      const old = await findRecord(ctx, accountId, collection, rid);
      if ((old ? old.data.seq : 0) !== expected) return false;
      if (value !== undefined) {
        const data = { ...value, seq: expected + 1, id: rid, accountId, updatedAt: now };
        pending.push({ old, data, rid });
      }
    }
    for (const { old, data, rid } of pending) {
      if (old) await ctx.db.patch(old._id, { data, updatedAt: now });
      else await ctx.db.insert("records", { accountId, collection, rid, data, updatedAt: now });
    }
    return true;
  },
});
