import { internalMutation, internalQuery, mutation, query } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";
import { assertBackend } from "./lib";

// Dynamic brand management, tenant-scoped by accountId: a brand belongs to exactly one
// account, and (accountId, slug) is unique — so two subscribers can hold the same slug
// without colliding, and one can never read or overwrite another's brand. DB logic is
// internal; public gateways authenticate with the backend key (see convex/lib.ts).

async function _find(ctx: any, accountId: string, slug: string) {
  return await ctx.db
    .query("brands")
    .withIndex("by_account", (q: any) => q.eq("accountId", accountId))
    .filter((q: any) => q.eq(q.field("slug"), slug))
    .unique();
}

// --- internal DB logic --------------------------------------------------------
export const _save = internalMutation({
  args: { brand: v.any(), accountId: v.string() },
  handler: async (ctx, { brand, accountId }) => {
    const existing = await _find(ctx, accountId, brand.slug);
    const doc = { accountId, slug: brand.slug, data: brand };
    if (existing) await ctx.db.patch(existing._id, doc);
    else await ctx.db.insert("brands", doc);
    return brand.slug;
  },
});

export const _get = internalQuery({
  args: { slug: v.string(), accountId: v.string() },
  handler: async (ctx, { slug, accountId }) => {
    const row = await _find(ctx, accountId, slug);
    return row ? row.data : null;
  },
});

export const _list = internalQuery({
  args: { accountId: v.string() },
  handler: async (ctx, { accountId }) => {
    const rows = await ctx.db
      .query("brands").withIndex("by_account", (q) => q.eq("accountId", accountId)).collect();
    return rows.map((r) => r.data);
  },
});

export const _delete = internalMutation({
  args: { slug: v.string(), accountId: v.string() },
  handler: async (ctx, { slug, accountId }) => {
    const row = await _find(ctx, accountId, slug);
    if (row) await ctx.db.delete(row._id);
    return slug;
  },
});

// --- public, authenticated gateways -------------------------------------------
export const saveBrand = mutation({
  args: { brand: v.any(), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { brand, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.brands._save, { brand, accountId });
  },
});

export const getBrand = query({
  args: { slug: v.string(), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { slug, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.brands._get, { slug, accountId });
  },
});

export const listBrands = query({
  args: { accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.brands._list, { accountId });
  },
});

export const deleteBrand = mutation({
  args: { slug: v.string(), accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { slug, accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.brands._delete, { slug, accountId });
  },
});
