import { internalMutation, internalQuery, mutation, query } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";
import { assertBackend } from "./lib";

// People. A platform admin (ADD) oversees everything; an account owner / editor /
// viewer belongs to one account. Same security model as settings.ts: DB logic lives
// in internal* functions, the public gateways authenticate with the backend key.

const userArgs = {
  userId: v.string(),
  email: v.string(),
  name: v.string(),
  passwordHash: v.string(),
  platformAdmin: v.boolean(),
  accountId: v.optional(v.string()),
  accountRole: v.optional(v.string()),
  permissions: v.optional(v.array(v.string())),
  createdAt: v.string(),
};

// --- internal DB logic (not publicly callable) --------------------------------
export const _save = internalMutation({
  args: userArgs,
  handler: async (ctx, u) => {
    const existing = await ctx.db
      .query("users").withIndex("by_email", (q) => q.eq("email", u.email)).unique();
    if (existing) await ctx.db.patch(existing._id, u);
    else await ctx.db.insert("users", u);
    return u.userId;
  },
});

export const _getByEmail = internalQuery({
  args: { email: v.string() },
  handler: async (ctx, { email }) =>
    await ctx.db.query("users").withIndex("by_email", (q) => q.eq("email", email)).unique(),
});

export const _getById = internalQuery({
  args: { userId: v.string() },
  handler: async (ctx, { userId }) =>
    await ctx.db.query("users").withIndex("by_userId", (q) => q.eq("userId", userId)).unique(),
});

export const _list = internalQuery({
  args: { accountId: v.optional(v.string()) },
  handler: async (ctx, { accountId }) =>
    accountId
      ? await ctx.db.query("users").withIndex("by_account", (q) => q.eq("accountId", accountId)).collect()
      : await ctx.db.query("users").collect(),
});

export const _hasAny = internalQuery({
  args: {},
  handler: async (ctx) => (await ctx.db.query("users").first()) !== null,
});

export const _delete = internalMutation({
  args: { email: v.string() },
  handler: async (ctx, { email }) => {
    const row = await ctx.db
      .query("users").withIndex("by_email", (q) => q.eq("email", email)).unique();
    if (row) await ctx.db.delete(row._id);
    return email;
  },
});

// --- public, authenticated gateways (the Python ConvexStore calls these) -------
export const saveUser = mutation({
  args: { ...userArgs, auth: v.optional(v.string()) },
  handler: async (ctx, a) => {
    assertBackend(a.auth);
    const { auth, ...u } = a;
    return await ctx.runMutation(internal.users._save, u);
  },
});

export const getUserByEmail = query({
  args: { email: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { email, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.users._getByEmail, { email });
  },
});

export const getUserById = query({
  args: { userId: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { userId, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.users._getById, { userId });
  },
});

export const listUsers = query({
  args: { accountId: v.optional(v.string()), auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.users._list, { accountId });
  },
});

export const hasAnyUser = query({
  args: { auth: v.optional(v.string()) },
  handler: async (ctx, { auth }) => {
    assertBackend(auth);
    return await ctx.runQuery(internal.users._hasAny, {});
  },
});

export const deleteUser = mutation({
  args: { email: v.string(), auth: v.optional(v.string()) },
  handler: async (ctx, { email, auth }) => {
    assertBackend(auth);
    return await ctx.runMutation(internal.users._delete, { email });
  },
});
