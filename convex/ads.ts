import { internalMutation, internalQuery, mutation, query } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";
import { assertBackend, ADSET_HISTORY_PER_BRAND } from "./lib";

// Campaigns + ad-set history. DB logic is internal; public gateways authenticate
// with the backend key (see convex/lib.ts and CONVEX_SECURITY.md).

// --- internal DB logic --------------------------------------------------------
export const _saveCampaign = internalMutation({
  args: { campaign: v.any() },
  handler: async (ctx, { campaign }) => {
    const existing = await ctx.db
      .query("adCampaigns").withIndex("by_campaignId", (q) => q.eq("campaignId", campaign.id)).unique();
    const doc = { campaignId: campaign.id, brand: campaign.brand, data: campaign };
    if (existing) await ctx.db.patch(existing._id, doc);
    else await ctx.db.insert("adCampaigns", doc);
    return campaign.id;
  },
});

export const _getCampaign = internalQuery({
  args: { id: v.string() },
  handler: async (ctx, { id }) => {
    const row = await ctx.db
      .query("adCampaigns").withIndex("by_campaignId", (q) => q.eq("campaignId", id)).unique();
    return row ? row.data : null;
  },
});

export const _listCampaigns = internalQuery({
  args: { brand: v.optional(v.string()) },
  handler: async (ctx, { brand }) => {
    const rows = brand
      ? await ctx.db.query("adCampaigns").withIndex("by_brand", (q) => q.eq("brand", brand)).collect()
      : await ctx.db.query("adCampaigns").collect();
    return rows.map((r) => r.data);
  },
});

export const _saveAdset = internalMutation({
  args: { adset: v.any() },
  handler: async (ctx, { adset }) => {
    const id = await ctx.db.insert("adSets", { brand: adset.brand, data: adset });
    // Bound history: ad sets have no natural id to dedupe, so cap rows per brand.
    const rows = await ctx.db
      .query("adSets").withIndex("by_brand", (q) => q.eq("brand", adset.brand)).collect();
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
  args: { brand: v.optional(v.string()) },
  handler: async (ctx, { brand }) => {
    const rows = brand
      ? await ctx.db.query("adSets").withIndex("by_brand", (q) => q.eq("brand", brand)).collect()
      : await ctx.db.query("adSets").collect();
    return rows.map((r) => r.data);
  },
});

// --- public, authenticated gateways -------------------------------------------
export const saveCampaign = mutation({
  args: { campaign: v.any(), auth: v.optional(v.string()) },
  handler: async (ctx, { campaign, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.ads._saveCampaign, { campaign });
  },
});

export const getCampaign = query({
  args: { id: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { id, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.ads._getCampaign, { id });
  },
});

export const listCampaigns = query({
  args: { brand: v.optional(v.string()), auth: v.optional(v.string()) },
  handler: async (ctx, { brand, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.ads._listCampaigns, { brand });
  },
});

export const saveAdset = mutation({
  args: { adset: v.any(), auth: v.optional(v.string()) },
  handler: async (ctx, { adset, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.ads._saveAdset, { adset });
  },
});

export const listAdsets = query({
  args: { brand: v.optional(v.string()), auth: v.optional(v.string()) },
  handler: async (ctx, { brand, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.ads._listAdsets, { brand });
  },
});
