import { convexTest } from "convex-test";
import { expect, test, describe, vi, afterEach } from "vitest";
import schema from "./schema";

const modules = import.meta.glob("./**/!(*.*.*)*.*s");
afterEach(() => vi.unstubAllEnvs());

// Realistic small PNG (1x1) as bytes
const PNG = Uint8Array.from(atob(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
), c => c.charCodeAt(0));

const H = { "x-adpilot-key": "s3cret" };

describe("durable image storage (Convex file storage via http.ts)", () => {
  test("store then fetch returns the SAME bytes (round-trip)", async () => {
    vi.stubEnv("ADPILOT_BACKEND_KEY", "s3cret");
    const t = convexTest(schema, modules);
    const store = await t.fetch("/storeImage", { method: "POST", body: PNG, headers: H });
    expect(store.status).toBe(200);
    const { id } = await store.json();
    expect(typeof id).toBe("string");
    expect(id.length).toBeGreaterThan(0);

    const got = await t.fetch(`/getImage?id=${encodeURIComponent(id)}`, { method: "GET", headers: H });
    expect(got.status).toBe(200);
    expect(got.headers.get("Cache-Control")).toBe("private, no-store");
    expect(got.headers.get("Content-Type")).toBe("image/png");
    const back = new Uint8Array(await got.arrayBuffer());
    expect(Array.from(back)).toEqual(Array.from(PNG));   // byte-for-byte identical
  });

  test("missing id -> 400, unknown id -> 404, empty body -> 400", async () => {
    vi.stubEnv("ADPILOT_BACKEND_KEY", "s3cret");
    const t = convexTest(schema, modules);
    expect((await t.fetch("/getImage", { method: "GET", headers: H })).status).toBe(400);
    expect((await t.fetch("/getImage?id=nope", { method: "GET", headers: H })).status).toBe(404);
    expect((await t.fetch("/storeImage", { method: "POST", body: new Uint8Array(0), headers: H })).status).toBe(400);
  });

  test("no key configured -> FAILS CLOSED (503) on both routes", async () => {
    vi.stubEnv("ADPILOT_BACKEND_KEY", "");
    vi.stubEnv("ADPILOT_ALLOW_OPEN_STORE", "");
    const t = convexTest(schema, modules);
    expect((await t.fetch("/storeImage", { method: "POST", body: PNG })).status).toBe(503);
    expect((await t.fetch("/getImage?id=x", { method: "GET" })).status).toBe(503);
    expect((await t.fetch("/getImage?id=x", { method: "GET", headers: H })).status).toBe(503);
  });

  test("auth: with a key set, the x-adpilot-key header is required", async () => {
    vi.stubEnv("ADPILOT_BACKEND_KEY", "s3cret");
    const t = convexTest(schema, modules);
    expect((await t.fetch("/storeImage", { method: "POST", body: PNG })).status).toBe(401);
    expect((await t.fetch("/storeImage", { method: "POST", body: PNG, headers: { "x-adpilot-key": "s3cre" } })).status).toBe(401);
    const ok = await t.fetch("/storeImage", { method: "POST", body: PNG, headers: { "x-adpilot-key": "s3cret" } });
    expect(ok.status).toBe(200);
  });
});
