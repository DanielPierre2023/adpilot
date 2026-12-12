import { internalMutation, internalQuery, mutation, query } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";
import { assertBackend } from "./lib";

// Subscriptions. Exactly one per account — the subscriber's plan, credit balance and
// billing. Upsert by accountId. Same secured internal/public split as settings.ts.

const subArgs = {
  accountId: v.string(),
  plan: v.string(),
  status: v.string(),
  credits: v.any(),
  providers: v.optional(v.any()),
  stripeCustomerId: v.optional(v.string()),
  currentPeriodEnd: v.optional(v.string()),
  discountPct: v.optional(v.number()),
  adminHold: v.optional(v.boolean()),
  pastDueSince: v.optional(v.string()),
  createdAt: v.string(),
  updatedAt: v.optional(v.string()),
};

export const _save = internalMutation({
  args: subArgs,
  handler: async (ctx, s) => {
    const existing = await ctx.db
      .query("subscriptions").withIndex("by_account", (q) => q.eq("accountId", s.accountId)).unique();
    if (existing) await ctx.db.patch(existing._id, s);
    else await ctx.db.insert("subscriptions", s);
    return s.accountId;
  },
});

export const _get = internalQuery({
  args: { accountId: v.string() },
  handler: async (ctx, { accountId }) =>
    await ctx.db.query("subscriptions").withIndex("by_account", (q) => q.eq("accountId", accountId)).unique(),
});

export const _list = internalQuery({
  args: {},
  handler: async (ctx) => await ctx.db.query("subscriptions").collect(),
});

export const _delete = internalMutation({
  args: { accountId: v.string() },
  handler: async (ctx, { accountId }) => {
    const row = await ctx.db
      .query("subscriptions").withIndex("by_account", (q) => q.eq("accountId", accountId)).unique();
    if (row) await ctx.db.delete(row._id);
    return accountId;
  },
});

export const saveSubscription = mutation({
  args: { ...subArgs, auth: v.optional(v.string()) },
  handler: async (ctx, a) => {
    assertBackend(a.auth);
    const { auth, ...s } = a;
    return await ctx.runMutation(internal.subscriptions._save, s);
  },
});

export const getSubscription = query({
  args: { accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.subscriptions._get, { accountId });
  },
});

export const listSubscriptions = query({
  args: { auth: v.optional(v.string()) },
  handler: async (ctx, { auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.subscriptions._list, {});
  },
});

export const deleteSubscription = mutation({
  args: { accountId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.subscriptions._delete, { accountId });
  },
});
