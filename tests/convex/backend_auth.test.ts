// Regression suite for the backend-key guard (convex/lib.ts :: assertBackend),
// run against the REAL Convex functions with Convex's official convex-test harness.
//
// The guard FAILS CLOSED: with no ADPILOT_BACKEND_KEY every gateway refuses unless the
// explicit developer opt-in ADPILOT_ALLOW_OPEN_STORE=1 is set. NODE_ENV (which Convex
// sets to production everywhere) plays no part. The Python suite mocks the store, so
// only running the actual Convex functions can prove this.
//
// Run it with the offline harness: `bash tests/convex/run.sh` (see README.md).
import { convexTest } from "convex-test";
import { expect, test, describe, vi, afterEach } from "vitest";
import schema from "./schema";
import { api } from "./_generated/api";

// Load the REAL function modules (the glob excludes dotted names like *.test.ts).
const modules = import.meta.glob("./**/!(*.*.*)*.*s");

const admin = {
  userId: "u_admin", email: "admin@add.example", name: "ADD Admin",
  passwordHash: "hash", platformAdmin: true, createdAt: "2026-01-01T00:00:00Z",
};
const owner = {
  userId: "u_owner", email: "owner@acme.example", name: "Acme Owner",
  passwordHash: "hash", platformAdmin: false, accountId: "acc_1", accountRole: "owner",
  permissions: [], createdAt: "2026-01-02T00:00:00Z",
};

afterEach(() => vi.unstubAllEnvs());

// ---------------------------------------------------------------------------
// FAIL CLOSED. No ADPILOT_BACKEND_KEY configured -> every gateway refuses, whatever
// NODE_ENV says. The open store must never be reachable by accident.
// ---------------------------------------------------------------------------
describe("no backend key configured -> FAILS CLOSED", () => {
  test("every public gateway refuses with 'server misconfigured'", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("ADPILOT_BACKEND_KEY", "");
    vi.stubEnv("ADPILOT_ALLOW_OPEN_STORE", "");
    const t = convexTest(schema, modules);
    await expect(t.query(api.users.listUsers, {})).rejects.toThrow(/server misconfigured/);
    await expect(t.mutation(api.users.saveUser, admin)).rejects.toThrow(/server misconfigured/);
    await expect(t.query(api.settings.listSettings, {})).rejects.toThrow(/server misconfigured/);
    await expect(t.query(api.subscriptions.listSubscriptions, {})).rejects.toThrow(/server misconfigured/);
    await expect(t.query(api.brands.listBrands, { accountId: "acc_1" })).rejects.toThrow(/server misconfigured/);
  });

  test("a presented auth value does not help when no key is configured", async () => {
    vi.stubEnv("ADPILOT_BACKEND_KEY", "");
    const t = convexTest(schema, modules);
    await expect(t.query(api.users.listUsers, { auth: "anything" })).rejects.toThrow(/server misconfigured/);
  });

  test("ADPILOT_ALLOW_OPEN_STORE=1 is the explicit developer opt-in to an open store", async () => {
    vi.stubEnv("ADPILOT_BACKEND_KEY", "");
    vi.stubEnv("ADPILOT_ALLOW_OPEN_STORE", "1");
    const t = convexTest(schema, modules);
    expect(await t.query(api.users.listUsers, {})).toEqual([]);
    await t.mutation(api.settings.saveSetting, { key: "k", value: "v" });
    expect(await t.query(api.settings.getSetting, { key: "k" })).toBe("v");
  });

  test("any other value of the opt-in does not open the store", async () => {
    vi.stubEnv("ADPILOT_BACKEND_KEY", "");
    vi.stubEnv("ADPILOT_ALLOW_OPEN_STORE", "true");
    const t = convexTest(schema, modules);
    await expect(t.query(api.users.listUsers, {})).rejects.toThrow(/server misconfigured/);
  });
});

// ---------------------------------------------------------------------------
// FULL multi-tenant signup, end to end through the real functions.
// ---------------------------------------------------------------------------
test("end-to-end: first user = platform admin, second = tenant owner + account + trial sub", async () => {
  vi.stubEnv("NODE_ENV", "production");
  vi.stubEnv("ADPILOT_BACKEND_KEY", "k3y");
  const t = convexTest(schema, modules);
  const auth = "k3y";

  await t.mutation(api.users.saveUser, { ...admin, auth });
  await t.mutation(api.users.saveUser, { ...owner, auth });
  await t.mutation(api.accounts.saveAccount, {
    accountId: "acc_1", name: "Acme's workspace", ownerUserId: "u_owner",
    createdAt: "2026-01-02T00:00:00Z", auth,
  });
  await t.mutation(api.subscriptions.saveSubscription, {
    accountId: "acc_1", plan: "trial", status: "trial",
    credits: { included: 20, purchased: 0, used: 0 }, createdAt: "2026-01-02T00:00:00Z", auth,
  });

  expect((await t.query(api.users.listUsers, { auth })).length).toBe(2);
  expect((await t.query(api.accounts.listAccounts, { auth })).length).toBe(1);
  const sub = await t.query(api.subscriptions.getSubscription, { accountId: "acc_1", auth });
  expect(sub?.status).toBe("trial");
  expect((await t.query(api.users.listUsers, { accountId: "acc_1", auth })).length).toBe(1); // tenant scoping
});

// ---------------------------------------------------------------------------
// Enforcement still works when the operator turns it on.
// ---------------------------------------------------------------------------
describe("enforcement when a key IS configured", () => {
  test("matching auth succeeds; wrong and missing auth are rejected", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("ADPILOT_BACKEND_KEY", "s3cret");
    const t = convexTest(schema, modules);

    await t.mutation(api.users.saveUser, { ...admin, auth: "s3cret" });                 // ok
    await expect(t.query(api.users.listUsers, { auth: "wrong" })).rejects.toThrow(/unauthorized/);
    await expect(t.query(api.users.listUsers, {})).rejects.toThrow(/unauthorized/);
  });
});

describe("key comparison", () => {
  test("a key that only shares a prefix with the configured key is rejected", async () => {
    vi.stubEnv("ADPILOT_BACKEND_KEY", "s3cret-long-key");
    const t = convexTest(schema, modules);
    await expect(t.query(api.users.listUsers, { auth: "s3cret" })).rejects.toThrow(/unauthorized/);
    await expect(t.query(api.users.listUsers, { auth: "s3cret-long-key-x" })).rejects.toThrow(/unauthorized/);
  });
});
