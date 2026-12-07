import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

// AdPilot persistence. The full Campaign/AdSet JSON lives in `data`; a few
// columns are promoted for indexed lookups.
export default defineSchema({
  adCampaigns: defineTable({
    campaignId: v.string(),
    brand: v.string(),
    data: v.any(),
  })
    .index("by_campaignId", ["campaignId"])
    .index("by_brand", ["brand"]),

  adSets: defineTable({
    brand: v.string(),
    data: v.any(),
  }).index("by_brand", ["brand"]),

  // Dynamic brands added at runtime (from the admin UI / API), with or without
  // a website. `slug` is the key; the full BrandProfile JSON lives in `data`.
  brands: defineTable({
    slug: v.string(),
    data: v.any(),
  }).index("by_slug", ["slug"]),

  // Backend-managed secrets/settings (API keys etc.), pasted in the admin UI and
  // read server-side. `key` is the name (e.g. OPENAI_API_KEY); `value` the secret.
  settings: defineTable({
    key: v.string(),
    value: v.string(),
  }).index("by_key", ["key"]),
});
