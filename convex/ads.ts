import { mutation, query } from "./_generated/server";
import { v } from "convex/values";

// Mirrors adpilot/store/base.py::Store. The Python ConvexStore calls these.

export const saveCampaign = mutation({
  args: { campaign: v.any() },
  handler: async (ctx, { campaign }) => {
    const existing = await ctx.db
      .query("adCampaigns")
      .withIndex("by_campaignId", (q) => q.eq("campaignId", campaign.id))
      .unique();
    const doc = { campaignId: campaign.id, brand: campaign.brand, data: campaign };
    if (existing) await ctx.db.patch(existing._id, doc);
    else await ctx.db.insert("adCampaigns", doc);
    return campaign.id;
  },
});

export const getCampaign = query({
  args: { id: v.string() },
  handler: async (ctx, { id }) => {
    const row = await ctx.db
      .query("adCampaigns")
      .withIndex("by_campaignId", (q) => q.eq("campaignId", id))
      .unique();
    return row ? row.data : null;
  },
});

export const listCampaigns = query({
  args: { brand: v.optional(v.string()) },
  handler: async (ctx, { brand }) => {
    const rows = brand
      ? await ctx.db.query("adCampaigns").withIndex("by_brand", (q) => q.eq("brand", brand)).collect()
      : await ctx.db.query("adCampaigns").collect();
    return rows.map((r) => r.data);
  },
});

export const saveAdset = mutation({
  args: { adset: v.any() },
  handler: async (ctx, { adset }) => {
    return await ctx.db.insert("adSets", { brand: adset.brand, data: adset });
  },
});

export const listAdsets = query({
  args: { brand: v.optional(v.string()) },
  handler: async (ctx, { brand }) => {
    const rows = brand
      ? await ctx.db.query("adSets").withIndex("by_brand", (q) => q.eq("brand", brand)).collect()
      : await ctx.db.query("adSets").collect();
    return rows.map((r) => r.data);
  },
});
