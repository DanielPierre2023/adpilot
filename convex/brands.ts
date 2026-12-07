import { mutation, query } from "./_generated/server";
import { v } from "convex/values";

// Dynamic brand management — mirrors adpilot/store/convex_store.py brand methods.
// Lets you add/edit projects (with or without a website) at runtime.

export const saveBrand = mutation({
  args: { brand: v.any() },
  handler: async (ctx, { brand }) => {
    const existing = await ctx.db
      .query("brands")
      .withIndex("by_slug", (q) => q.eq("slug", brand.slug))
      .unique();
    const doc = { slug: brand.slug, data: brand };
    if (existing) await ctx.db.patch(existing._id, doc);
    else await ctx.db.insert("brands", doc);
    return brand.slug;
  },
});

export const getBrand = query({
  args: { slug: v.string() },
  handler: async (ctx, { slug }) => {
    const row = await ctx.db
      .query("brands")
      .withIndex("by_slug", (q) => q.eq("slug", slug))
      .unique();
    return row ? row.data : null;
  },
});

export const listBrands = query({
  args: {},
  handler: async (ctx) => {
    const rows = await ctx.db.query("brands").collect();
    return rows.map((r) => r.data);
  },
});

export const deleteBrand = mutation({
  args: { slug: v.string() },
  handler: async (ctx, { slug }) => {
    const row = await ctx.db
      .query("brands")
      .withIndex("by_slug", (q) => q.eq("slug", slug))
      .unique();
    if (row) await ctx.db.delete(row._id);
    return slug;
  },
});
