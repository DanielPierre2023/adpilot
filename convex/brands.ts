import { internalMutation, internalQuery, mutation, query } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";
import { assertBackend } from "./lib";

// Dynamic brand management. DB logic is internal; public gateways authenticate with
// the backend key (see convex/lib.ts and CONVEX_SECURITY.md).

// --- internal DB logic --------------------------------------------------------
export const _save = internalMutation({
  args: { brand: v.any() },
  handler: async (ctx, { brand }) => {
    const existing = await ctx.db
      .query("brands").withIndex("by_slug", (q) => q.eq("slug", brand.slug)).unique();
    const doc = { slug: brand.slug, data: brand };
    if (existing) await ctx.db.patch(existing._id, doc);
    else await ctx.db.insert("brands", doc);
    return brand.slug;
  },
});

export const _get = internalQuery({
  args: { slug: v.string() },
  handler: async (ctx, { slug }) => {
    const row = await ctx.db
      .query("brands").withIndex("by_slug", (q) => q.eq("slug", slug)).unique();
    return row ? row.data : null;
  },
});

export const _list = internalQuery({
  args: {},
  handler: async (ctx) => {
    const rows = await ctx.db.query("brands").collect();
    return rows.map((r) => r.data);
  },
});

export const _delete = internalMutation({
  args: { slug: v.string() },
  handler: async (ctx, { slug }) => {
    const row = await ctx.db
      .query("brands").withIndex("by_slug", (q) => q.eq("slug", slug)).unique();
    if (row) await ctx.db.delete(row._id);
    return slug;
  },
});

// --- public, authenticated gateways -------------------------------------------
export const saveBrand = mutation({
  args: { brand: v.any(), auth: v.optional(v.string()) },
  handler: async (ctx, { brand, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.brands._save, { brand });
  },
});

export const getBrand = query({
  args: { slug: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { slug, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.brands._get, { slug });
  },
});

export const listBrands = query({
  args: { auth: v.optional(v.string()) },
  handler: async (ctx, { auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.brands._list, {});
  },
});

export const deleteBrand = mutation({
  args: { slug: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { slug, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.brands._delete, { slug });
  },
});
