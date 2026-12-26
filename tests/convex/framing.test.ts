import { convexTest } from "convex-test";
import { expect, test, vi, afterEach } from "vitest";
import schema from "./schema";
import { api } from "./_generated/api";

const modules = import.meta.glob("./**/!(*.*.*)*.*s");
const key = { auth: "server" };
const rid = (i: number) => "tw" + i.toString(16).padStart(20, "0");
const snapshot = (imageId: string) => ({ version: 1, imageId, mode: "default" });
afterEach(() => vi.unstubAllEnvs());

function setup() {
  vi.stubEnv("ADPILOT_BACKEND_KEY", key.auth);
  const t = convexTest(schema, modules);
  const put = (collection: string, id: string, accountId: string, data: any, updatedAt = 1) =>
    t.mutation(api.records.putRecord, { collection, rid: id, accountId, updatedAt,
      data: { id, accountId, ...data }, ...key });
  const twin = (i: number, account: string, data: any, revision = 1) =>
    put("twins", rid(i), account, { status: "ready", consent: { verifiedAt: 1 }, ...data }, revision);
  const get = (i: number, accountId: string) => t.query(api.records.getRecord,
    { ...key, collection: "twins", rid: rid(i), accountId });
  const owner = (imageId: string, account: string, kind = "image") =>
    put("media_owner", imageId, "__platform__", { owner: account, kind });
  const claim = () => t.mutation(api.framing.claim, key);
  const finish = (ticket: any, result: any = snapshot(ticket.imageId)) =>
    t.mutation(api.framing.finish, { ...key, ticket, result });
  return { t, twin, owner, claim, finish, get };
}

test("only backend, exact result fields, serialized claims and idempotent finish", async () => {
  const { t, twin, owner, claim, finish, get } = setup();
  await twin(1, "inactive", { portraitId: "portrait1", direction: "manual", voice: { status: "ready" },
    looks: [{ status: "failed", imageId: "failed01" }, { imageId: "look0001" }] });
  for (const id of ["portrait1", "look0001", "failed01"]) await owner(id, "inactive");
  await expect(t.mutation(api.framing.claim, {})).rejects.toThrow();
  const { ticket } = await claim();
  expect(ticket.imageId).toBe("portrait1");
  expect((await claim()).ticket).toBeNull();
  await expect(t.mutation(api.framing.finish, { ticket, result: null })).rejects.toThrow();
  await expect(finish(ticket, { ...snapshot("portrait1"), landmarks: [] })).rejects.toThrow();
  await expect(finish(ticket, { ...snapshot("portrait1"), mode: "untrusted" })).rejects.toThrow();
  expect(await finish(ticket)).toBe(true);
  expect(await finish(ticket)).toBe(false);
  const look = (await claim()).ticket;
  expect(look.imageId).toBe("look0001");
  expect(await finish(look)).toBe(true);
  expect((await claim()).ticket).toBeNull();
  expect(await get(1, "inactive")).toMatchObject({ framing: snapshot("portrait1"),
    direction: "manual", voice: { status: "ready" }, looks: [
      { status: "failed", imageId: "failed01" }, { imageId: "look0001", framing: snapshot("look0001") },
    ] });
});

test("stable pagination crosses tenants and ignores missing, foreign, non-image or unconsented media", async () => {
  const { twin, owner, claim, finish, get } = setup();
  await owner("myimage1", "a");
  await owner("myimage2", "b");
  await owner("myaudio1", "a", "audio");
  await twin(1, "a", { portraitId: "myimage2" });
  await twin(2, "a", { portraitId: "myaudio1" });
  await twin(3, "a", { portraitId: "unknown1" });
  await twin(4, "a", { portraitId: "myimage1", consent: {} });
  await twin(5, "a", { portraitId: "myimage1", status: "deleted" });
  await twin(6, "a", { portraitId: "myimage1", status: "checking" });
  await twin(7, "a", { portraitId: "myimage1", framing: snapshot("myimage1") });
  await twin(8, "a", { portraitId: "myimage1", framing: { ...snapshot("myimage1"), version: 2 } });
  await twin(9, "a", { portraitId: "myimage1", framing: snapshot("oldimage") });
  await twin(9, "b", { portraitId: "myimage2" });
  const ids = [];
  for (let i = 0; i < 10; i++) {
    const { ticket, wait } = await claim();
    if (wait) break;
    if (ticket) {
      ids.push(ticket.imageId);
      expect(await finish(ticket)).toBe(true);
    }
  }
  expect(ids).toEqual(["myimage1", "myimage2"]);
  expect((await get(9, "a")).framing).toEqual(snapshot("myimage1"));
  expect((await get(9, "b")).framing).toEqual(snapshot("myimage2"));
  expect((await get(8, "a")).framing.version).toBe(2);
  expect((await claim()).wait).toBeGreaterThan(86400);
});

test("rechecks consent, revision, owner, slot and deletion before saving", async () => {
  for (const change of ["revoke", "revision", "owner", "replace", "delete"]) {
    const { t, twin, owner, claim, finish, get } = setup();
    await owner("portrait1", "a");
    await twin(1, "a", { looks: [{ imageId: "portrait1" }] });
    const { ticket } = await claim();
    if (change === "owner") await owner("portrait1", "b");
    if (change === "delete") await t.mutation(api.records.deleteRecord,
      { ...key, rid: rid(1), collection: "twins", accountId: "a" });
    if (change === "replace") await twin(1, "a", { looks: [{ imageId: "portrait2" }] });
    if (change === "revoke") await twin(1, "a", { looks: [{ imageId: "portrait1" }], consent: {} });
    if (change === "revision") await twin(1, "a", { looks: [{ imageId: "portrait1" }] }, 2);
    const before = await get(1, "a");
    expect(await finish(ticket)).toBe(false);
    expect(await get(1, "a")).toEqual(before);
  }
});

test("expired leases and failed images defer without starving other accounts", async () => {
  const { t, twin, owner, claim, finish, get } = setup();
  for (const id of ["a", "b", "c"]) {
    await twin(1, id, { portraitId: "picture" + id });
    await owner("picture" + id, id);
  }
  const stale = (await claim()).ticket;
  const expire = (field: string) => t.run(async ctx => {
    const control = await ctx.db.query("records").withIndex("by_collection_rid",
      q => q.eq("collection", "framing_backfill")).unique();
    await ctx.db.patch(control!._id, { data: { ...control!.data, [field]: 1 } });
  });
  await expire("leaseUntil");
  const failed = (await claim()).ticket;
  expect(failed.imageId).toBe("pictureb");
  expect(await finish(stale)).toBe(false);
  expect(await finish(failed, null)).toBe(false);
  const next = (await claim()).ticket;
  expect(next.imageId).toBe("picturec");
  expect(await finish(next)).toBe(true);
  expect((await get(1, "c")).framing).toEqual(snapshot("picturec"));
  expect((await claim()).wait).toBeGreaterThan(80000);
  await expire("wake");
  expect((await claim()).ticket.imageId).toBe("picturea");
});

test("late photo analysis cannot re-create, replace or revert the current twin", async () => {
  const { t, twin, owner, get } = setup();
  const annotate = (id = "portrait1", lookId: string | null = null) =>
    t.mutation(api.framing.annotate, { ...key, accountId: "a", rid: rid(1), lookId, result: snapshot(id) });
  await owner("portrait1", "a");
  await owner("look0001", "a");
  await twin(1, "a", { portraitId: "portrait1", voice: { status: "new" },
    looks: [{ id: "look", imageId: "look0001", status: "ready" }] });
  await expect(t.mutation(api.framing.annotate, { accountId: "a", rid: rid(1),
    lookId: null, result: snapshot("portrait1") })).rejects.toThrow();
  expect(await annotate()).toBe(true);
  expect(await annotate("look0001", "wrong")).toBe(false);
  expect(await annotate("look0001", "look")).toBe(true);
  expect(await get(1, "a")).toMatchObject({ voice: { status: "new" },
    framing: snapshot("portrait1"), looks: [{ framing: snapshot("look0001") }] });
  await twin(1, "a", { portraitId: "portrait2" });
  expect(await annotate()).toBe(false);
  expect(await annotate("look0001", "look")).toBe(false);
  await twin(1, "a", { portraitId: "portrait1", consent: {} });
  expect(await annotate()).toBe(false);
  await twin(1, "a", { portraitId: "portrait1" });
  await owner("portrait1", "b");
  expect(await annotate()).toBe(false);
  await owner("portrait1", "a");
  await twin(1, "a", { portraitId: "portrait1", status: "deleted" });
  expect(await annotate()).toBe(false);
  await t.mutation(api.records.deleteRecord, { ...key, collection: "twins", rid: rid(1), accountId: "a" });
  expect(await annotate()).toBe(false);
  expect(await get(1, "a")).toBeNull();
});
