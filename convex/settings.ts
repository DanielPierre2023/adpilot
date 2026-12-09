import { internalMutation, internalQuery, mutation, query } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";
import { assertBackend } from "./lib";

// Backend-managed settings / secrets (API keys, user records, tokens), set from the
// app and read server-side by the Python backend. Stored in your own Convex
// deployment; the API never returns full values to the browser.
//
// SECURITY: the DB logic lives in internalQuery/internalMutation (NOT exposed on
// the public API). The public gateways below authenticate with the backend key and
// delegate to the internal functions. See convex/lib.ts and CONVEX_SECURITY.md.

// --- internal DB logic (not publicly callable) --------------------------------
export const _save = internalMutation({
  args: { key: v.string(), value: v.string() },
  handler: async (ctx, { key, value }) => {
    const existing = await ctx.db
      .query("settings").withIndex("by_key", (q) => q.eq("key", key)).unique();
    if (existing) await ctx.db.patch(existing._id, { value });
    else await ctx.db.insert("settings", { key, value });
    return key;
  },
});

export const _get = internalQuery({
  args: { key: v.string() },
  handler: async (ctx, { key }) => {
    const row = await ctx.db
      .query("settings").withIndex("by_key", (q) => q.eq("key", key)).unique();
    return row ? row.value : null;
  },
});

export const _list = internalQuery({
  args: {},
  handler: async (ctx) => {
    const rows = await ctx.db.query("settings").collect();
    const out: Record<string, string> = {};
    for (const r of rows) out[r.key] = r.value;
    return out;
  },
});

export const _delete = internalMutation({
  args: { key: v.string() },
  handler: async (ctx, { key }) => {
    const row = await ctx.db
      .query("settings").withIndex("by_key", (q) => q.eq("key", key)).unique();
    if (row) await ctx.db.delete(row._id);
    return key;
  },
});

// --- public, authenticated gateways (the Python ConvexStore calls these) -------
export const saveSetting = mutation({
  args: { key: v.string(), value: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { key, value, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.settings._save, { key, value });
  },
});

export const getSetting = query({
  args: { key: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { key, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.settings._get, { key });
  },
});

export const listSettings = query({
  args: { auth: v.optional(v.string()) },
  handler: async (ctx, { auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.settings._list, {});
  },
});

export const deleteSetting = mutation({
  args: { key: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { key, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.settings._delete, { key });
  },
});
