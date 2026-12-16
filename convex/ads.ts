import { internalMutation, internalQuery, mutation, query } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";
import { assertBackend, ADSET_HISTORY_PER_BRAND } from "./lib";

// Campaigns + ad-set history, tenant-scoped by accountId: a campaign/ad set belongs to
// exactly one account, and reads are filtered by accountId so one subscriber can never
// see another's. DB logic is internal; public gateways authenticate with the backend
// key (see convex/lib.ts and CONVEX_SECURITY.md).

// --- internal DB logic --------------------------------------------------------
export const _saveCampaign = internalMutation({
  args: { campaign: v.any(), accountId: v.string() },
  handler: async (ctx, { campaign, accountId }) => {
    // keyed by (accountId, campaignId): a campaign id chosen by one tenant can never
    // overwrite another tenant's campaign with the same id
    const existing = await ctx.db
      .query("adCampaigns")
      .withIndex("by_account_campaignId", (q) => q.eq("accountId", accountId).eq("campaignId", campaign.id))
      .unique();
    const doc = { accountId, campaignId: campaign.id, brand: campaign.brand, data: campaign };
    if (existing) await ctx.db.patch(existing._id, doc);
    else await ctx.db.insert("adCampaigns", doc);
    return campaign.id;
  },
});

export const _getCampaign = internalQuery({
  args: { id: v.string(), accountId: v.string() },
  handler: async (ctx, { id, accountId }) => {
    const row = await ctx.db
      .query("adCampaigns")
      .withIndex("by_account_campaignId", (q) => q.eq("accountId", accountId).eq("campaignId", id))
      .unique();
    // tenant check (defence in depth: the index already scopes by account)
    return row && row.accountId === accountId ? row.data : null;
  },
});

export const _listCampaigns = internalQuery({
  args: { brand: v.optional(v.string()), accountId: v.string() },
  handler: async (ctx, { brand, accountId }) => {
    const rows = brand
      ? await ctx.db.query("adCampaigns")
          .withIndex("by_account_brand", (q) => q.eq("accountId", accountId).eq("brand", brand)).collect()
      : await ctx.db.query("adCampaigns").withIndex("by_account", (q) => q.eq("accountId", accountId)).collect();
    return rows.map((r) => r.data);
  },
});

export const _saveAdset = internalMutation({
  args: { adset: v.any(), accountId: v.string() },
  handler: async (ctx, { adset, accountId }) => {
    const id = await ctx.db.insert("adSets", { accountId, brand: adset.brand, data: adset });
    // Bound history per (account, brand): ad sets have no natural id to dedupe.
    const rows = await ctx.db
      .query("adSets")
      .withIndex("by_account_brand", (q) => q.eq("accountId", accountId).eq("brand", adset.brand))
      .collect();
    if (rows.length > ADSET_HISTORY_PER_BRAND) {
      const excess = rows
        .sort((a, b) => (a._creationTime as number) - (b._creationTime as number))
        .slice(0, rows.length - ADSET_HISTORY_PER_BRAND);
      for (const r of excess) await ctx.db.delete(r._id);
    }
    return id;
  },
});

export const _listAdsets = internalQuery({
  args: { brand: v.optional(v.string()), accountId: v.string() },
  handler: async (ctx, { brand, accountId }) => {
    const rows = brand
      ? await ctx.db.query("adSets")
          .withIndex("by_account_brand", (q) => q.eq("accountId", accountId).eq("brand", brand)).collect()
      : await ctx.db.query("adSets").withIndex("by_account", (q) => q.eq("accountId", accountId)).collect();
    return rows.map((r) => r.data);
  },
});

// The row stores created_at as the backend serialises it ("...Z"); the dashboard names
// the row by the same instant in isoformat ("...+00:00"). Both must match the row.
function sameInstant(a: string, b: string): boolean {
  const norm = (s: string) => s.trim().replace(/\+00:00$/, "Z");
  if (norm(a) === norm(b)) return true;
  const x = Date.parse(a), y = Date.parse(b);
  return Number.isFinite(x) && Number.isFinite(y) && x === y;
}

export const _deleteAdset = internalMutation({
  // An ad set has no natural id: the dashboard names it by brand + the created_at it
  // was listed with. Only rows of THIS account are read, so another tenant's row with
  // the same brand and time can never go.
  args: { brand: v.string(), createdAt: v.string(), accountId: v.string() },
  handler: async (ctx, { brand, createdAt, accountId }) => {
    const rows = await ctx.db
      .query("adSets")
      .withIndex("by_account_brand", (q) => q.eq("accountId", accountId).eq("brand", brand))
      .collect();
    let n = 0;
    for (const r of rows) {
      if (sameInstant(String((r.data || {}).created_at || ""), createdAt)) { await ctx.db.delete(r._id); n += 1; }
    }
    return n;
  },
});

export const _deleteCampaign = internalMutation({
  args: { id: v.string(), accountId: v.string() },
  handler: async (ctx, { id, accountId }) => {
    const row = await ctx.db
      .query("adCampaigns")
      .withIndex("by_account_campaignId", (q) => q.eq("accountId", accountId).eq("campaignId", id))
      .unique();
    if (!row) return false;
    await ctx.db.delete(row._id);
    return true;
  },
});

// --- public, authenticated gateways -------------------------------------------
export const saveCampaign = mutation({
  args: { campaign: v.any(), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { campaign, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.ads._saveCampaign, { campaign, accountId });
  },
});

export const getCampaign = query({
  args: { id: v.string(), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { id, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.ads._getCampaign, { id, accountId });
  },
});

export const listCampaigns = query({
  args: { brand: v.optional(v.string()), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { brand, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.ads._listCampaigns, { brand, accountId });
  },
});

export const saveAdset = mutation({
  args: { adset: v.any(), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { adset, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.ads._saveAdset, { adset, accountId });
  },
});

export const listAdsets = query({
  args: { brand: v.optional(v.string()), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { brand, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.ads._listAdsets, { brand, accountId });
  },
});

export const deleteAdset = mutation({
  args: { brand: v.string(), createdAt: v.string(), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { brand, createdAt, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.ads._deleteAdset, { brand, createdAt, accountId });
  },
});

export const deleteCampaign = mutation({
  args: { id: v.string(), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { id, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.ads._deleteCampaign, { id, accountId });
  },
});
