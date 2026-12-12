import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

// AdPilot persistence. Two levels of identity:
//   • Platform Admin  — ADD / the operator. Oversees every account. Has no subscription.
//   • Account Owner   — a paying subscriber. Owns one account (tenant), carries its
//                       subscription, and can invite editor/viewer teammates.
// Customer content (brands, campaigns, ad sets) is scoped to an account via `accountId`
// so an owner sees only their own, while a platform admin can read across all accounts.
export default defineSchema({
  // People. `platformAdmin` grants cross-account oversight (the operator, not a tenant
  // role). `accountId` + `accountRole` place a normal user inside their tenant.
  users: defineTable({
    userId: v.string(),
    email: v.string(),
    name: v.string(),
    passwordHash: v.string(),
    platformAdmin: v.boolean(),            // true = operator (ADD); oversees everything
    accountId: v.optional(v.string()),     // tenant this user belongs to (null for pure admins)
    accountRole: v.optional(v.string()),   // owner | member, within their account
    permissions: v.optional(v.array(v.string())), // member capabilities granted by the owner
    createdAt: v.string(),
  })
    .index("by_email", ["email"])
    .index("by_userId", ["userId"])
    .index("by_account", ["accountId"]),

  // Tenants. One per subscriber, created at signup and owned by an account owner.
  accounts: defineTable({
    accountId: v.string(),
    name: v.string(),
    ownerUserId: v.string(),
    createdAt: v.string(),
  })
    .index("by_accountId", ["accountId"])
    .index("by_owner", ["ownerUserId"]),

  // Subscriptions. Exactly one per account — the subscriber's plan, credit balance and
  // billing. Platform admins never have one.
  subscriptions: defineTable({
    accountId: v.string(),
    plan: v.string(),                       // trial | starter | growth | ...
    status: v.string(),                     // trial | active | past_due | canceled
    credits: v.any(),                       // { included, purchased, used }  (included < 0 => unlimited)
    providers: v.optional(v.any()),         // per-account engine selection / BYO API keys
    stripeCustomerId: v.optional(v.string()),
    currentPeriodEnd: v.optional(v.string()),
    discountPct: v.optional(v.number()),    // admin-granted discount (0–100)
    adminHold: v.optional(v.boolean()),     // admin block, independent of the billing status
    pastDueSince: v.optional(v.string()),   // when status became past_due (grace period)
    createdAt: v.string(),
    updatedAt: v.optional(v.string()),
  }).index("by_account", ["accountId"]),

  // Platform secrets only (API keys etc.). No people and no billing live here anymore.
  settings: defineTable({
    key: v.string(),
    value: v.string(),
  }).index("by_key", ["key"]),

  // Customer content, now tenant-scoped via `accountId` (optional so the 5 existing
  // brand rows stay valid; new writes always set it).
  brands: defineTable({
    accountId: v.optional(v.string()),
    slug: v.string(),
    data: v.any(),
  })
    .index("by_slug", ["slug"])
    .index("by_account", ["accountId"])
    .index("by_account_slug", ["accountId", "slug"]),

  adCampaigns: defineTable({
    accountId: v.optional(v.string()),
    campaignId: v.string(),
    brand: v.string(),
    data: v.any(),
  })
    .index("by_campaignId", ["campaignId"])
    .index("by_brand", ["brand"])
    .index("by_account", ["accountId"])
    .index("by_account_campaignId", ["accountId", "campaignId"])
    .index("by_account_brand", ["accountId", "brand"]),

  adSets: defineTable({
    accountId: v.optional(v.string()),
    brand: v.string(),
    data: v.any(),
  })
    .index("by_brand", ["brand"])
    .index("by_account", ["accountId"])
    .index("by_account_brand", ["accountId", "brand"]),

  // Generic tenant-scoped records (see convex/records.ts and adpilot/store/records.py).
  // One row per (accountId, collection, rid). accountId is always set: a tenant id,
  // "default" (the house workspace) or "__platform__" (platform-global collections).
  records: defineTable({
    accountId: v.string(),
    collection: v.string(),
    rid: v.string(),
    data: v.any(),
    updatedAt: v.number(),                  // epoch seconds (as sent by the backend)
  })
    .index("by_account_collection", ["accountId", "collection", "updatedAt"])
    .index("by_collection_rid", ["collection", "rid", "accountId"])
    .index("by_collection_updated", ["collection", "updatedAt"]),

  // Atomic numeric counters, one row per (accountId, collection, rid); `values` holds
  // { field: number }. Every change runs inside one mutation (a serializable
  // transaction), so a balance check and its debit can never interleave.
  counters: defineTable({
    accountId: v.string(),
    collection: v.string(),
    rid: v.string(),
    values: v.any(),
    updatedAt: v.number(),
  }).index("by_key", ["accountId", "collection", "rid"]),
});
