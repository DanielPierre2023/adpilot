import { mutation } from "./_generated/server";
import { v } from "convex/values";
import { assertBackend } from "./lib";

// GDPR erasure (adpilot/gdpr.py -> ConvexStore.purge_account / delete_media).
//
// purgeAccount deletes up to `limit` rows of ONE tenant from ONE table and returns
// how many it deleted; the backend calls it repeatedly until it returns 0, so each
// mutation stays small (Convex limits the writes per transaction). Only the listed
// tables can be purged, always by the account index — never a table scan, never
// another tenant. "__platform__" and "default" are refused: platform-global data
// and the house workspace are never erased this way.
//
// deleteMedia removes file-storage blobs by id (the ids come from the tenant's own
// media index). Unknown or malformed ids are skipped.

const ACCT_RE = /^[a-z0-9_-]{1,64}$/;
const TABLES = ["brands", "adCampaigns", "adSets", "records", "counters"] as const;

export const purgeAccount = mutation({
  args: { accountId: v.string(), table: v.string(), limit: v.optional(v.number()),
          auth: v.optional(v.string()) },
  handler: async (ctx, { accountId, table, limit, auth }) => {
    assertBackend(auth);
    if (!ACCT_RE.test(accountId) || accountId === "default" || accountId === "__platform__") {
      throw new Error("invalid account id");
    }
    if (!(TABLES as readonly string[]).includes(table)) throw new Error("table not purgeable");
    const n = Math.max(1, Math.min(500, Math.floor(limit ?? 200)));
    let rows: any[];
    if (table === "records") {
      rows = await ctx.db.query("records")
        .withIndex("by_account_collection", (q: any) => q.eq("accountId", accountId)).take(n);
    } else if (table === "counters") {
      rows = await ctx.db.query("counters")
        .withIndex("by_key", (q: any) => q.eq("accountId", accountId)).take(n);
    } else {
      rows = await (ctx.db.query(table as any) as any)
        .withIndex("by_account", (q: any) => q.eq("accountId", accountId)).take(n);
    }
    for (const r of rows) await ctx.db.delete(r._id);
    return rows.length;
  },
});

export const deleteMedia = mutation({
  args: { ids: v.array(v.string()), auth: v.optional(v.string()) },
  handler: async (ctx, { ids, auth }) => {
    assertBackend(auth);
    let deleted = 0;
    for (const id of ids.slice(0, 200)) {
      try {
        await ctx.storage.delete(id as any);
        deleted++;
      } catch {
        // unknown / malformed id: nothing to delete
      }
    }
    return deleted;
  },
});
