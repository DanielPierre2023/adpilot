import { internalMutation, internalQuery, mutation, query } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";
import { assertBackend } from "./lib";

// Tenants. One account per subscriber, owned by an account owner. Same secured
// internal/public split as settings.ts.

const accountArgs = {
  accountId: v.string(),
  name: v.string(),
  ownerUserId: v.string(),
  createdAt: v.string(),
};

export const _save = internalMutation({
  args: accountArgs,
  handler: async (ctx, a) => {
    const existing = await ctx.db
      .query("accounts").withIndex("by_accountId", (q) => q.eq("accountId", a.accountId)).unique();
    if (existing) await ctx.db.patch(existing._id, a);
    else await ctx.db.insert("accounts", a);
    return a.accountId;
  },
});

export const _get = internalQuery({
  args: { accountId: v.string() },
  handler: async (ctx, { accountId }) =>
    await ctx.db.query("accounts").withIndex("by_accountId", (q) => q.eq("accountId", accountId)).unique(),
});

export const _list = internalQuery({
  args: {},
  handler: async (ctx) => await ctx.db.query("accounts").collect(),
});

export const _delete = internalMutation({
  args: { accountId: v.string() },
  handler: async (ctx, { accountId }) => {
    const row = await ctx.db
      .query("accounts").withIndex("by_accountId", (q) => q.eq("accountId", accountId)).unique();
    if (row) await ctx.db.delete(row._id);
    return accountId;
  },
});

export const saveAccount = mutation({
  args: { ...accountArgs, auth: v.optional(v.string()) },
  handler: async (ctx, a) => {
    assertBackend(a.auth);
    const { auth, ...rec } = a;
    return await ctx.runMutation(internal.accounts._save, rec);
  },
});

export const getAccount = query({
  args: { accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.accounts._get, { accountId });
  },
});

export const listAccounts = query({
  args: { auth: v.optional(v.string()) },
  handler: async (ctx, { auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.accounts._list, {});
  },
});

export const deleteAccount = mutation({
  args: { accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.accounts._delete, { accountId });
  },
});
