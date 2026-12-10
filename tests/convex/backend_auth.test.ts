// Regression suite for the backend-key guard (convex/lib.ts :: assertBackend),
// run against the REAL Convex functions with Convex's official convex-test harness.
//
// Why this exists: Convex injects process.env.NODE_ENV=production into every
// production deployment. An earlier version of assertBackend treated NODE_ENV as an
// enforcement trigger, so with no ADPILOT_BACKEND_KEY set it threw
// "server misconfigured" on EVERY public gateway — signup/login/admin 500'd across
// the whole platform. The Python test-suite never caught it because it mocks the
// store; only running the actual Convex functions does. This suite does exactly that.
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
// THE OUTAGE REGRESSION. production (NODE_ENV=production) + no key + no explicit
// enforce flag must FAIL OPEN — every gateway works. This is the exact signup path
// that was returning "Internal Server Error".
// ---------------------------------------------------------------------------
describe("production (NODE_ENV=production) with no backend key — must fail OPEN", () => {
  test("the full signup path (listUsers -> getUserByEmail -> saveUser) succeeds", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("ADPILOT_BACKEND_KEY", "");
    vi.stubEnv("ADPILOT_ENFORCE_BACKEND_KEY", "");
    vi.stubEnv("ADPILOT_ENV", "production"); // even this general marker must NOT enforce
    const t = convexTest(schema, modules);

    expect(await t.query(api.users.listUsers, {})).toEqual([]);           // count==0 -> first=admin
    expect(await t.query(api.users.getUserByEmail, { email: admin.email })).toBeNull();
    await t.mutation(api.users.saveUser, admin);
    const got = await t.query(api.users.getUserByEmail, { email: admin.email });
    expect(got?.platformAdmin).toBe(true);
    expect((await t.query(api.users.listUsers, {})).length).toBe(1);
  });

  test("settings / brands / ads gateways also work under production env", async () => {
    vi.stubEnv("NODE_ENV", "production");
    const t = convexTest(schema, modules);
    await t.mutation(api.settings.saveSetting, { key: "k", value: "v" });
    expect(await t.query(api.settings.getSetting, { key: "k" })).toBe("v");
    expect(await t.query(api.brands.listBrands, { accountId: "acc_1" })).toEqual([]);
    expect(await t.query(api.ads.listCampaigns, { accountId: "acc_1" })).toEqual([]);
  });
});

// ---------------------------------------------------------------------------
// FULL multi-tenant signup, end to end through the real functions.
// ---------------------------------------------------------------------------
test("end-to-end: first user = platform admin, second = tenant owner + account + trial sub", async () => {
  vi.stubEnv("NODE_ENV", "production");
  const t = convexTest(schema, modules);

  await t.mutation(api.users.saveUser, admin);
  await t.mutation(api.users.saveUser, owner);
  await t.mutation(api.accounts.saveAccount, {
    accountId: "acc_1", name: "Acme's workspace", ownerUserId: "u_owner",
    createdAt: "2026-01-02T00:00:00Z",
  });
  await t.mutation(api.subscriptions.saveSubscription, {
    accountId: "acc_1", plan: "trial", status: "trial",
    credits: { included: 20, purchased: 0, used: 0 }, createdAt: "2026-01-02T00:00:00Z",
  });

  expect((await t.query(api.users.listUsers, {})).length).toBe(2);
  expect((await t.query(api.accounts.listAccounts, {})).length).toBe(1);
  const sub = await t.query(api.subscriptions.getSubscription, { accountId: "acc_1" });
  expect(sub?.status).toBe("trial");
  expect((await t.query(api.users.listUsers, { accountId: "acc_1" })).length).toBe(1); // tenant scoping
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

describe("explicit lockdown without a key", () => {
  test("ADPILOT_ENFORCE_BACKEND_KEY=1 and no key -> fails closed loudly", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("ADPILOT_BACKEND_KEY", "");
    vi.stubEnv("ADPILOT_ENFORCE_BACKEND_KEY", "1");
    const t = convexTest(schema, modules);
    await expect(t.query(api.users.listUsers, {})).rejects.toThrow(/server misconfigured/);
  });
});
