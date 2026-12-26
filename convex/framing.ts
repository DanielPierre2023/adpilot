import { mutation, query } from "./_generated/server";
import { v } from "convex/values";
import type { DataModelFromSchemaDefinition, GenericQueryCtx } from "convex/server";
import type schema from "./schema";
import { assertBackend } from "./lib";

// One cursor for this version, no per-account jobs or persistent list of media.
// Traverse the stable (collection, rid, accountId) index, never mutable updatedAt.
type Ctx = Pick<GenericQueryCtx<DataModelFromSchemaDefinition<typeof schema>>, "db">;
const pageSize = 4;
const maxLooks = 12;
const stateKey = { collection: "framing_backfill", rid: "v1", accountId: "__platform__" };
const day = 86400;
const modes = ["default", "close", "wide", "desk", "cafe", "podcast"] as const;
const profile = v.object({
  version: v.literal(1), imageId: v.string(),
  mode: v.union(...modes.map(mode => v.literal(mode))),
});
const ticket = v.object({
  generation: v.number(), id: v.id("records"), revision: v.number(),
  slot: v.number(), imageId: v.string(),
});
type State = {
  cursor: string | null, generation: number, leaseUntil: number, wake: number,
  skipped: number, retry: boolean,
};

async function platformRow(ctx: Ctx, collection: string, rid: string) {
  return ctx.db.query("records").withIndex("by_collection_rid", q =>
    q.eq("collection", collection).eq("rid", rid).eq("accountId", "__platform__")).unique();
}

function verified(twin: any) {
  return twin?.status === "ready" && Number.isFinite(twin.consent?.verifiedAt)
    && twin.consent.verifiedAt > 0;
}

function eligible(accountId: string, rid: string, twin: any) {
  return /^[a-z0-9_-]{1,64}$/.test(accountId) && !["__platform__", "housecast"].includes(accountId)
    && /^tw[0-9a-f]{20}$/.test(rid) && twin?.accountId === accountId && twin.id === rid
    && verified(twin);
}

function validImageId(id: unknown): id is string {
  return typeof id === "string" && /^[A-Za-z0-9_-]{8,128}$/.test(id);
}

function current(cached: any, imageId: string) {
  return cached?.version === 1 && cached.imageId === imageId && modes.includes(cached.mode);
}

async function owned(ctx: Ctx, imageId: string, accountId: string) {
  const owner = (await platformRow(ctx, "media_owner", imageId))?.data;
  return owner?.owner === accountId && owner.kind === "image";
}

function twinPage(ctx: Ctx, cursor: string | null) {
  return ctx.db.query("records")
    .withIndex("by_collection_rid", q => q.eq("collection", "twins"))
    .paginate({ cursor, numItems: pageSize });
}

// Count references (one portrait or look), except unverified, which counts twins.
// No cursor or lease is written. Check ownership even for already cached results.
export const coverage = query({
  args: { auth: v.optional(v.string()), cursor: v.union(v.string(), v.null()) },
  returns: v.object({
    current: v.number(), pending: v.number(), neutral: v.number(), blocked: v.number(),
    unverified: v.number(), cursor: v.union(v.string(), v.null()),
  }),
  handler: async (ctx, { auth, cursor }) => {
    assertBackend(auth);
    const page = await twinPage(ctx, cursor);
    const counts = { current: 0, pending: 0, neutral: 0, blocked: 0, unverified: 0 };
    for (const { accountId, rid, data: twin } of page.page) {
      if (accountId === "__platform__" || accountId === "housecast" || twin?.status === "deleted") continue;
      if (!verified(twin)) {
        counts.unverified++;
        continue;
      }
      const valid = eligible(accountId, rid, twin);
      if (twin.looks != null && !Array.isArray(twin.looks)) counts.blocked++;
      const looks = Array.isArray(twin.looks) ? twin.looks : [];
      let ready = 0;
      for (let slot = -1; slot < looks.length; slot++) {
        const source = slot === -1 ? twin : looks[slot];
        if (slot !== -1 && (source?.status ?? "ready") !== "ready") continue;
        const imageId = slot === -1 ? twin.portraitId : source?.imageId;
        if (slot === -1 && imageId == null) continue;
        // Match the worker's bound on ownership reads. An oversized record
        // must not silently appear complete when extra references are skipped.
        if (!valid || !validImageId(imageId) || (slot !== -1 && ++ready > maxLooks)
            || source.framing?.version > 1 || !(await owned(ctx, imageId, accountId))) {
          counts.blocked++;
        } else if (current(source.framing, imageId)) {
          counts.current++;
          if (source.framing.mode === "default") counts.neutral++;
        } else {
          counts.pending++;
        }
      }
    }
    return { ...counts, cursor: page.isDone ? null : page.continueCursor };
  },
});

// Only patch the selected image on the current record. A late job cannot
// restore a deleted twin, undo a replacement or roll back a voice change.
export const annotate = mutation({
  args: { auth: v.optional(v.string()), accountId: v.string(), rid: v.string(),
          lookId: v.union(v.null(), v.string()), result: profile },
  returns: v.boolean(),
  handler: async (ctx, { auth, accountId, rid, lookId, result }) => {
    assertBackend(auth);
    const row = await ctx.db.query("records").withIndex("by_collection_rid", q =>
      q.eq("collection", "twins").eq("rid", rid).eq("accountId", accountId)).unique();
    if (!row || !eligible(accountId, rid, row.data)) return false;
    if (!(await owned(ctx, result.imageId, accountId))) return false;
    const data = { ...row.data };
    if (lookId === null) {
      if (data.portraitId !== result.imageId || data.framing?.version > 1) return false;
      data.framing = result;
    } else {
      if (!Array.isArray(data.looks)) return false;
      const index = data.looks.findIndex((look: any) => look?.id === lookId
        && (look.status ?? "ready") === "ready" && look.imageId === result.imageId);
      if (index < 0 || data.looks[index].framing?.version > 1) return false;
      data.looks = data.looks.map((look: any, i: number) => i === index ? { ...look, framing: result } : look);
    }
    await ctx.db.patch(row._id, { data });
    return true;
  },
});

async function step(ctx: Ctx, state: State) {
  // At most four records, each with a portrait and at most 12 active looks.
  const page = await twinPage(ctx, state.cursor);
  let skip = state.skipped;
  for (const row of page.page) {
    const { data: twin, accountId, rid } = row;
    if (!eligible(accountId, rid, twin)) continue;
    const looks = Array.isArray(twin.looks) ? twin.looks : [];
    let ready = 0;
    for (let slot = -1; slot < looks.length && ready < maxLooks; slot++) {
      const source = slot === -1 ? twin : looks[slot];
      if (!source || (slot !== -1 && (source.status ?? "ready") !== "ready")) continue;
      const imageId = slot === -1 ? twin.portraitId : source.imageId;
      if (!validImageId(imageId)) continue;
      if (slot !== -1) ready++;
      const cached = source.framing;
      if (cached?.version > 1 || current(cached, imageId)) continue;
      if (!(await owned(ctx, imageId, accountId))) continue;
      if (skip-- > 0) continue;
      return { page, row, imageId, slot };
    }
  }
  return { page };
}

export const claim = mutation({
  args: { auth: v.optional(v.string()) },
  returns: v.object({ wait: v.number(), ticket: v.union(v.null(), ticket) }),
  handler: async (ctx, { auth }) => {
    assertBackend(auth);
    const now = Date.now() / 1000;
    const row = await platformRow(ctx, stateKey.collection, stateKey.rid);
    const state: State = row?.data ?? {
      cursor: null, generation: 0, leaseUntil: 0, wake: 0, skipped: 0, retry: false,
    };
    const wait = Math.max(state.wake, state.leaseUntil) - now;
    if (wait > 0) return { wait, ticket: null };
    // A worker crashed or timed out. Defer that image for one pass, so a bad
    // file cannot strand other accounts. An old generation can never commit.
    if (state.leaseUntil) {
      state.retry = true;
      state.skipped++;
      state.leaseUntil = 0;
    }
    const candidate = await step(ctx, state);
    let work = null;
    if (candidate.row) {
      state.generation++;
      state.leaseUntil = now + 45;
      work = { generation: state.generation, id: candidate.row._id,
               revision: candidate.row.updatedAt, slot: candidate.slot, imageId: candidate.imageId };
    } else {
      state.skipped = 0;
      state.cursor = candidate.page.isDone ? null : candidate.page.continueCursor;
      if (candidate.page.isDone) {
        // Reconcile missed uploads after worker outages. Never reread bytes
        // for an already-current image, even on the next pass.
        state.wake = now + (state.retry ? day : 7 * day);
        state.retry = false;
      }
    }
    const change = { data: state, updatedAt: now };
    if (row) await ctx.db.patch(row._id, change);
    else await ctx.db.insert("records", { ...stateKey, ...change });
    return { wait: Math.max(0, state.wake - now), ticket: work };
  },
});

export const finish = mutation({
  args: { auth: v.optional(v.string()), ticket, result: v.union(v.null(), profile) },
  returns: v.boolean(),
  handler: async (ctx, { auth, ticket: t, result }) => {
    assertBackend(auth);
    const now = Date.now() / 1000;
    const control = await platformRow(ctx, stateKey.collection, stateKey.rid);
    if (!control) return false;
    const state: State = control.data;
    if (state.generation !== t.generation || state.leaseUntil <= now) return false;
    // Recompute the authorized candidate inside this transaction. Never save
    // a stale snapshot of the twin, re-create erased data or move its sort key.
    const { row, slot, imageId } = await step(ctx, state);
    const same = row && row._id === t.id && row.updatedAt === t.revision
      && slot === t.slot && imageId === t.imageId;
    let saved = false;
    if (same && row && result && imageId === result.imageId) {
      const data = { ...row.data };
      if (slot === -1) data.framing = result;
      else data.looks = data.looks.map((look: unknown, i: number) =>
        i === slot ? { ...data.looks[i], framing: result } : look);
      await ctx.db.patch(row._id, { data });
      saved = true;
    } else if (same) {
      state.skipped++;
      state.retry = true;
    } else {
      state.skipped = 0;
    }
    state.leaseUntil = 0;
    await ctx.db.patch(control._id, { data: state, updatedAt: now });
    return saved;
  },
});
