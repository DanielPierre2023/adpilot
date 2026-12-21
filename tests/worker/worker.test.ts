// The Cloudflare Worker (deploy/cloudflare/worker/index.ts): secrets reach the container,
// the forwarded request carries the public scheme, and the cron drives the scheduler.
import { describe, expect, test, vi } from "vitest";

vi.mock("@cloudflare/containers", () => {
  class Container {
    envVars: Record<string, string> = {};
    ctx: unknown; env: unknown;
    constructor(ctx: unknown, env: unknown) { this.ctx = ctx; this.env = env; }
  }
  return { Container, getContainer: vi.fn() };
});

import worker, { AdPilotContainer, AdPilotRenderContainer, containerEnv, envFingerprint, restartIfEnvChanged,
  ENV_FINGERPRINT_KEY, runScheduled, toContainerRequest, CONTAINER_ENV_KEYS,
  apiInstanceName, edgeLimit, isRenderRequest, pathsForCron, MAINTENANCE_CRON,
  visitorCountry, VISITOR_COUNTRY_HEADER, edgeCacheKey, isEdgeCacheable, withEdgeCache } from "./index";
import { getContainer } from "@cloudflare/containers";

describe("containerEnv", () => {
  test("copies allow-listed secrets, skips empty/unknown/bindings, defaults ADPILOT_ENV", () => {
    const env = {
      ADPILOT_BACKEND_KEY: "bk", ADPILOT_AUTH_SECRET: "as", STRIPE_SECRET_KEY: "sk",
      META_APP_SECRET: "ms", OPENAI_API_KEY: "", NOT_ALLOWED: "x",
      ADPILOT_CONTAINER: { binding: true },
    };
    const out = containerEnv(env);
    expect(out).toEqual({
      ADPILOT_BACKEND_KEY: "bk", ADPILOT_AUTH_SECRET: "as", STRIPE_SECRET_KEY: "sk",
      META_APP_SECRET: "ms", ADPILOT_ENV: "production",
    });
  });

  test("forwards the web tools pilot configuration", () => {
    const flags = { ADPILOT_PRIVATE_TOOLS: "{}", ADPILOT_WEB_TOOLS: "{}", ADPILOT_BROWSER_KEYS: "{}", ADPILOT_PLACES_KEY: "test", ADPILOT_SITE_TWO_PERSON: "1" };
    expect(containerEnv(flags)).toMatchObject(flags);
  });

  test("passes the workspace rollout and repository ACL to containers", () => {
    const flags = { ADPILOT_INTELLIGENCE: "tenant", ADPILOT_INTELLIGENCE_TOOLS: "design",
      ADPILOT_CODE_MAP_ACL: '{"DanielPierre2023/adpilot":["engineer"]}' };
    expect(containerEnv(flags)).toMatchObject(flags);
  });

  test("an explicit ADPILOT_ENV is kept", () => {
    expect(containerEnv({ ADPILOT_ENV: "staging" }).ADPILOT_ENV).toBe("staging");
  });

  test("the allow-list covers every security-critical secret", () => {
    for (const k of ["ADPILOT_BACKEND_KEY", "ADPILOT_AUTH_SECRET", "ADPILOT_CRON_SECRET",
      "ADPILOT_SETUP_TOKEN", "ADPILOT_ENCRYPTION_KEY", "ADPILOT_OPEN_SIGNUP", "STRIPE_SECRET_KEY",
      "STRIPE_WEBHOOK_SECRET", "META_APP_ID", "META_APP_SECRET", "ANTHROPIC_API_KEY",
      "OPENAI_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "REPLICATE_API_TOKEN"]) {
      expect(CONTAINER_ENV_KEYS).toContain(k);
    }
  });

  test("the Reddit and Snapchat app settings reach the container", () => {
    for (const k of ["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT", "REDDIT_API_APPROVED",
      "SNAPCHAT_CLIENT_ID", "SNAPCHAT_CLIENT_SECRET", "SNAPCHAT_PUBLIC_PROFILE_APPROVED",
      "SNAPCHAT_DEFAULT_LOCALE"]) {
      expect(CONTAINER_ENV_KEYS).toContain(k);
    }
  });

  test("the container class receives the env as envVars", () => {
    const c = new AdPilotContainer({}, { ADPILOT_BACKEND_KEY: "bk", ADPILOT_CRON_SECRET: "cs" });
    expect(c.envVars).toEqual({ ADPILOT_BACKEND_KEY: "bk", ADPILOT_CRON_SECRET: "cs", ADPILOT_ENV: "production" });
    expect(c.defaultPort).toBe(8080);
  });
});

describe("request forwarding", () => {
  test("sets X-Forwarded-Proto/Host from the public URL, overriding client values", () => {
    const r = toContainerRequest(new Request("https://app.example.com/app", {
      headers: { "X-Forwarded-Proto": "http", "X-Forwarded-Host": "evil.example" },
    }));
    expect(r.headers.get("X-Forwarded-Proto")).toBe("https");
    expect(r.headers.get("X-Forwarded-Host")).toBe("app.example.com");
    expect(new URL(r.url).pathname).toBe("/app");
  });

  test("strips the legacy /api/adpilot prefix and keeps method + body", async () => {
    const r = toContainerRequest(new Request("https://app.example.com/api/adpilot/generate?x=1", {
      method: "POST", body: JSON.stringify({ a: 1 }), headers: { "content-type": "application/json" },
    }));
    expect(new URL(r.url).pathname).toBe("/generate");
    expect(new URL(r.url).search).toBe("?x=1");
    expect(r.method).toBe("POST");
    expect(await r.json()).toEqual({ a: 1 });
  });

  test("fetch() hands the forwarded request to the container", async () => {
    const seen: Request[] = [];
    (getContainer as any).mockReturnValue({ fetch: async (req: Request) => { seen.push(req); return new Response("ok"); } });
    const res = await worker.fetch(new Request("https://app.example.com/health"), { ADPILOT_CONTAINER: {} });
    expect(await res.text()).toBe("ok");
    expect(seen[0].headers.get("X-Forwarded-Proto")).toBe("https");
  });
});

describe("visitor country (VAT display)", () => {
  // the Workers runtime puts request.cf on the incoming request; emulate it here
  const withCf = (req: Request, cf: unknown): Request => {
    Object.defineProperty(req, "cf", { value: cf });
    return req;
  };

  test("forwards request.cf.country as X-Visitor-Country", () => {
    const r = toContainerRequest(withCf(new Request("https://app.example.com/"), { country: "DE" }));
    expect(VISITOR_COUNTRY_HEADER).toBe("X-Visitor-Country");
    expect(r.headers.get("X-Visitor-Country")).toBe("DE");
  });

  test("overwrites a client-sent value", () => {
    const r = toContainerRequest(withCf(new Request("https://app.example.com/", {
      headers: { "X-Visitor-Country": "LU" },
    }), { country: "FI" }));
    expect(r.headers.get("X-Visitor-Country")).toBe("FI");
  });

  test("strips a client-sent value when Cloudflare gives no country", () => {
    const r = toContainerRequest(new Request("https://app.example.com/", { headers: { "x-visitor-country": "LU" } }));
    expect(r.headers.get("X-Visitor-Country")).toBeNull();
    const r2 = toContainerRequest(withCf(new Request("https://app.example.com/", {
      headers: { "x-visitor-country": "LU" },
    }), {}));
    expect(r2.headers.get("X-Visitor-Country")).toBeNull();
  });

  test("drops malformed values", () => {
    for (const bad of ["de", "DEU", "", "D\nE", 49, null]) {
      expect(visitorCountry(withCf(new Request("https://app.example.com/"), { country: bad }))).toBe("");
    }
    expect(visitorCountry(withCf(new Request("https://app.example.com/"), { country: "T1" }))).toBe("T1");
  });

  test("fetch() passes the header on to the container", async () => {
    const seen: Request[] = [];
    (getContainer as any).mockReturnValue({ fetch: async (req: Request) => { seen.push(req); return new Response("ok"); } });
    await worker.fetch(withCf(new Request("https://app.example.com/"), { country: "CY" }), { ADPILOT_CONTAINER: {} });
    expect(seen[0].headers.get("X-Visitor-Country")).toBe("CY");
  });
});

describe("cron", () => {
  test("POSTs both scheduler endpoints with the cron secret; tolerates 404 on /jobs/run", async () => {
    const calls: Request[] = [];
    const fetcher = { fetch: async (req: Request) => {
      calls.push(req);
      return new Response("{}", { status: new URL(req.url).pathname === "/jobs/run" ? 404 : 200 });
    } };
    const out = await runScheduled({ ADPILOT_CRON_SECRET: "cs" }, fetcher);
    expect(out).toEqual({ "/publish/run-due": 200, "/jobs/run": 404 });
    expect(calls.map((c) => [c.method, new URL(c.url).pathname, c.headers.get("X-Cron-Secret")])).toEqual([
      ["POST", "/publish/run-due", "cs"], ["POST", "/jobs/run", "cs"],
    ]);
  });

  test("does nothing without a cron secret", async () => {
    const fetcher = { fetch: vi.fn() };
    expect(await runScheduled({}, fetcher as any)).toEqual({});
    expect(fetcher.fetch).not.toHaveBeenCalled();
  });

  test("a failing endpoint does not stop the next one", async () => {
    let n = 0;
    const fetcher = { fetch: async () => { n++; if (n === 1) throw new Error("boom"); return new Response("", { status: 200 }); } };
    expect(await runScheduled({ ADPILOT_CRON_SECRET: "cs" }, fetcher)).toEqual({ "/publish/run-due": 0, "/jobs/run": 200 });
  });

  test("scheduled() runs through waitUntil", async () => {
    const calls: string[] = [];
    (getContainer as any).mockReturnValue({ fetch: async (req: Request) => { calls.push(new URL(req.url).pathname); return new Response(""); } });
    const pending: Promise<unknown>[] = [];
    await worker.scheduled({}, { ADPILOT_CONTAINER: {}, ADPILOT_CRON_SECRET: "cs" }, { waitUntil: (p) => pending.push(p) });
    await Promise.all(pending);
    expect(calls).toEqual(["/publish/run-due", "/jobs/run"]);
  });
});

describe("ops: edge rate limit, routing, maintenance cron", () => {
  test("credential POSTs are limited per ip + path; others pass", async () => {
    const keys: string[] = [];
    const env = { AUTH_LIMITER: { limit: async ({ key }: { key: string }) => { keys.push(key); return { success: false }; } } };
    const blocked = await edgeLimit(new Request("https://a.example/auth/login", {
      method: "POST", headers: { "cf-connecting-ip": "203.0.113.9" } }), env);
    expect(blocked?.status).toBe(429);
    expect(blocked?.headers.get("retry-after")).toBe("60");
    expect(keys).toEqual(["203.0.113.9:/auth/login"]);
    expect(await edgeLimit(new Request("https://a.example/auth/login"), env)).toBeNull();          // GET
    expect(await edgeLimit(new Request("https://a.example/generate", { method: "POST" }), env)).toBeNull();
    expect(await edgeLimit(new Request("https://a.example/auth/login", { method: "POST" }), {})).toBeNull();
  });

  test("a limiter error fails open", async () => {
    const env = { AUTH_LIMITER: { limit: async () => { throw new Error("x"); } } };
    expect(await edgeLimit(new Request("https://a.example/auth/signup", { method: "POST" }), env)).toBeNull();
  });

  test("fetch() answers 429 without touching the container", async () => {
    const fetchSpy = vi.fn();
    (getContainer as any).mockReturnValue({ fetch: fetchSpy });
    const res = await worker.fetch(new Request("https://a.example/auth/password/forgot", { method: "POST" }),
      { ADPILOT_CONTAINER: {}, AUTH_LIMITER: { limit: async () => ({ success: false }) } } as any);
    expect(res.status).toBe(429);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  test("instances: 1 keeps the singleton; N spreads over named instances", () => {
    expect(apiInstanceName({})).toBeUndefined();
    expect(apiInstanceName({ ADPILOT_API_INSTANCES: "3" }, () => 0)).toBeUndefined();
    expect(apiInstanceName({ ADPILOT_API_INSTANCES: "3" }, () => 0.99)).toBe("api-2");
    expect(apiInstanceName({ ADPILOT_API_INSTANCES: "junk" }, () => 0.99)).toBeUndefined();
  });

  test("render calls go to the render container only when it is bound", async () => {
    expect(isRenderRequest(new Request("https://a.example/creatives/abc/render", { method: "POST" }))).toBe(true);
    expect(isRenderRequest(new Request("https://a.example/video", { method: "POST" }))).toBe(true);
    expect(isRenderRequest(new Request("https://a.example/video/file/x"))).toBe(false);
    const used: unknown[] = [];
    (getContainer as any).mockImplementation((binding: unknown) => { used.push(binding); return { fetch: async () => new Response("ok") }; });
    const render = { r: 1 }, api = { a: 1 };
    await worker.fetch(new Request("https://a.example/video", { method: "POST" }), { ADPILOT_CONTAINER: api, ADPILOT_RENDER_CONTAINER: render } as any);
    await worker.fetch(new Request("https://a.example/video", { method: "POST" }), { ADPILOT_CONTAINER: api } as any);
    expect(used).toEqual([render, api]);
    (getContainer as any).mockReset();
  });

  test("the daily cron runs maintenance; the minute cron the scheduler", async () => {
    expect(pathsForCron(MAINTENANCE_CRON)).toEqual(["/ops/maintenance/run"]);
    expect(pathsForCron("* * * * *")).toEqual(["/publish/run-due", "/jobs/run"]);
    const calls: string[] = [];
    (getContainer as any).mockReturnValue({ fetch: async (req: Request) => { calls.push(new URL(req.url).pathname); return new Response(""); } });
    const pending: Promise<unknown>[] = [];
    await worker.scheduled({ cron: MAINTENANCE_CRON }, { ADPILOT_CONTAINER: {}, ADPILOT_CRON_SECRET: "cs" } as any,
      { waitUntil: (p) => pending.push(p) });
    await Promise.all(pending);
    expect(calls).toEqual(["/ops/maintenance/run"]);
  });

  test("overage prices reach the container", () => {
    for (const k of ["ADPILOT_OVERAGE_CREDIT_PRICE_EUR", "ADPILOT_OVERAGE_PUBLISH_PRICE_EUR",
      "STRIPE_PRICE_OVERAGE_CREDIT", "STRIPE_PRICE_OVERAGE_PUBLISH"]) {
      expect(CONTAINER_ENV_KEYS).toContain(k);
    }
    expect(containerEnv({ ADPILOT_OVERAGE_CREDIT_PRICE_EUR: "0.15" }).ADPILOT_OVERAGE_CREDIT_PRICE_EUR).toBe("0.15");
  });

  test("image providers, OpenRouter attribution and log config reach the container", () => {
    for (const k of ["IDEOGRAM_API_KEY", "RECRAFT_API_KEY", "FAL_API_KEY", "FAL_KEY",
      "ADPILOT_OPENROUTER_REFERER", "ADPILOT_OPENROUTER_TITLE", "ADPILOT_LOG_CONFIG",
      "ADPILOT_PUBLIC_ORIGIN", "ADPILOT_ALLOWED_ORIGINS"]) {
      expect(CONTAINER_ENV_KEYS).toContain(k);
    }
    expect(containerEnv({ ADPILOT_PUBLIC_ORIGIN: "https://adpilot.daniel-dobos.workers.dev" }).ADPILOT_PUBLIC_ORIGIN)
      .toBe("https://adpilot.daniel-dobos.workers.dev");
  });

  test("ops settings reach the container", () => {
    for (const k of ["SENTRY_DSN", "RESEND_API_KEY", "ADPILOT_REQUIRE_ADMIN_MFA", "ADPILOT_MEDIA_RETENTION_DAYS",
      "ADPILOT_TRUST_XFF"]) {
      expect(CONTAINER_ENV_KEYS).toContain(k);
    }
  });
});

describe("secret changes reach a running container", () => {
  function fakeCtx(running: boolean, stored?: string) {
    const data = new Map<string, unknown>(stored === undefined ? [] : [[ENV_FINGERPRINT_KEY, stored]]);
    return {
      container: { running },
      storage: { get: async (k: string) => data.get(k), put: async (k: string, v: unknown) => { data.set(k, v); } },
      data,
    };
  }

  test("the fingerprint depends on names and values, not order, and holds no value", async () => {
    const a = await envFingerprint({ A: "1", B: "secret-value" });
    expect(a).toBe(await envFingerprint({ B: "secret-value", A: "1" }));
    expect(a).not.toBe(await envFingerprint({ A: "1", B: "other" }));
    expect(a).toMatch(/^[0-9a-f]{64}$/);
    expect(a).not.toContain("secret");
  });

  test("a running container started before a secret was added is stopped once", async () => {
    const ctx = fakeCtx(true);                       // first deploy of this code: nothing stored
    const stop = vi.fn(async () => {});
    expect(await restartIfEnvChanged(ctx, { ADPILOT_BACKEND_KEY: "bk" }, stop)).toBe(true);
    expect(stop).toHaveBeenCalledTimes(1);
    // the next Durable Object restart with the same env leaves the container alone
    expect(await restartIfEnvChanged(ctx, { ADPILOT_BACKEND_KEY: "bk" }, stop)).toBe(false);
    expect(stop).toHaveBeenCalledTimes(1);
    // a changed secret stops it again
    expect(await restartIfEnvChanged(ctx, { ADPILOT_BACKEND_KEY: "new" }, stop)).toBe(true);
    expect(stop).toHaveBeenCalledTimes(2);
  });

  test("a stopped container is not touched; the env is just recorded", async () => {
    const ctx = fakeCtx(false);
    const stop = vi.fn(async () => {});
    expect(await restartIfEnvChanged(ctx, { A: "1" }, stop)).toBe(false);
    expect(stop).not.toHaveBeenCalled();
    expect(ctx.data.get(ENV_FINGERPRINT_KEY)).toBe(await envFingerprint({ A: "1" }));
  });

  test("both container classes run the check when the Durable Object starts", async () => {
    for (const Cls of [AdPilotContainer, AdPilotRenderContainer]) {
      const ctx: any = fakeCtx(true);
      const pending: Promise<unknown>[] = [];
      ctx.blockConcurrencyWhile = (fn: () => Promise<unknown>) => { const p = fn(); pending.push(p); return p; };
      const c: any = new Cls(ctx, { ADPILOT_BACKEND_KEY: "bk" });
      c.destroy = vi.fn(async () => {});
      await Promise.all(pending);
      expect(c.destroy).toHaveBeenCalledTimes(1);
      expect(ctx.data.get(ENV_FINGERPRINT_KEY)).toBe(await envFingerprint(c.envVars));
    }
  });
});

describe("edge cache for versioned static assets", () => {
  const V = "0123456789abcdef";
  const immutable = (body = "css") => new Response(body, {
    status: 200, headers: { "cache-control": "public, max-age=31536000, immutable" } });
  function memCache() {
    const m = new Map<string, Response>();
    return {
      m,
      match: vi.fn(async (k: Request) => { const r = m.get(k.url); return r ? r.clone() : undefined; }),
      put: vi.fn(async (k: Request, r: Response) => { m.set(k.url, r); }),
    };
  }

  test("only GETs of /static/* and /app/{studio,extensions}.{js,css} with ?v=<16 hex> have a key", () => {
    const ok = [`/static/video-editor.css?v=${V}`, `/static/fonts/fonts.css?v=${V}`, `/app/studio.js?v=${V}`,
      `/app/studio.css?v=${V}`, `/app/extensions.js?v=${V}`, `/static/ext/60-intelligence.css?v=${V}`];
    for (const p of ok) {
      const k = edgeCacheKey(new Request(`https://a.example${p}`, { headers: { cookie: "adpilot_session=x" } }));
      expect(k?.url).toBe(`https://a.example${p}`);
      expect(k?.headers.get("cookie")).toBeNull();            // keyed by URL only, never by cookie
    }
    const no = ["/app", "/app?v=" + V, "/auth/me?v=" + V, "/brands?v=" + V, "/static/x.css",
      `/static/x.css?v=${V}&u=1`, "/static/x.css?v=OLD", `/static/x.css?v=${V.toUpperCase()}`,
      `/app/other.js?v=${V}`, `/api/adpilot/static/x.css?v=${V}`, `/static/a//b.css?v=${V}`];
    for (const p of no) expect(edgeCacheKey(new Request(`https://a.example${p}`))).toBeNull();
    expect(edgeCacheKey(new Request(`https://a.example/static/x.css?v=${V}`, { method: "POST" }))).toBeNull();
  });

  test("only a 200 the origin marked immutable (and that sets no cookie) is stored", () => {
    expect(isEdgeCacheable(immutable())).toBe(true);
    expect(isEdgeCacheable(new Response("x", { headers: { "cache-control": "no-cache" } }))).toBe(false);
    expect(isEdgeCacheable(new Response("x", { status: 404, headers: { "cache-control": "immutable" } }))).toBe(false);
    expect(isEdgeCacheable(new Response("x", { headers: { "cache-control": "private, immutable" } }))).toBe(false);
    expect(isEdgeCacheable(new Response("x", { headers: { "cache-control": "public, immutable", "set-cookie": "a=b" } })))
      .toBe(false);
  });

  test("a miss goes to the origin and is stored; the next request is served from the edge", async () => {
    const cache = memCache();
    const origin = vi.fn(async () => immutable("body-1"));
    const req = () => new Request(`https://a.example/app/studio.js?v=${V}`);
    const waits: Promise<unknown>[] = [];
    const ctx = { waitUntil: (p: Promise<unknown>) => { waits.push(p); } };
    expect(await (await withEdgeCache(req(), origin, ctx, cache)).text()).toBe("body-1");
    await Promise.all(waits);
    expect(cache.put).toHaveBeenCalledTimes(1);
    expect(await (await withEdgeCache(req(), origin, ctx, cache)).text()).toBe("body-1");
    expect(origin).toHaveBeenCalledTimes(1);
  });

  test("a response the origin did not mark immutable is never stored", async () => {
    const cache = memCache();
    const origin = vi.fn(async () => new Response("old", { headers: { "cache-control": "no-cache" } }));
    await withEdgeCache(new Request(`https://a.example/static/x.css?v=${V}`), origin, undefined, cache);
    await withEdgeCache(new Request(`https://a.example/static/x.css?v=${V}`), origin, undefined, cache);
    expect(cache.put).not.toHaveBeenCalled();
    expect(origin).toHaveBeenCalledTimes(2);
  });

  test("the studio page and the API bypass the cache entirely", async () => {
    const cache = memCache();
    const origin = vi.fn(async () => immutable());
    for (const p of ["/app", "/auth/me", "/brands", "/static/x.css"]) {
      await withEdgeCache(new Request(`https://a.example${p}`), origin, undefined, cache);
    }
    expect(cache.match).not.toHaveBeenCalled();
    expect(cache.put).not.toHaveBeenCalled();
    expect(origin).toHaveBeenCalledTimes(4);
  });

  test("a cache failure never fails the request", async () => {
    const cache = { match: vi.fn(async () => { throw new Error("down"); }),
      put: vi.fn(async () => { throw new Error("down"); }) };
    const res = await withEdgeCache(new Request(`https://a.example/static/x.css?v=${V}`), async () => immutable("ok"),
      undefined, cache);
    expect(await res.text()).toBe("ok");
  });

  test("worker.fetch serves versioned assets through the edge cache", async () => {
    const cache = memCache();
    (globalThis as any).caches = { default: cache };
    const fetchSpy = vi.fn(async () => immutable("bundle"));
    (getContainer as any).mockReturnValue({ fetch: fetchSpy });
    const waits: Promise<unknown>[] = [];
    const ctx = { waitUntil: (p: Promise<unknown>) => { waits.push(p); } };
    try {
      const url = `https://a.example/app/extensions.js?v=${V}`;
      await worker.fetch(new Request(url), { ADPILOT_CONTAINER: {} } as any, ctx);
      await Promise.all(waits);
      const res = await worker.fetch(new Request(url), { ADPILOT_CONTAINER: {} } as any, ctx);
      expect(await res.text()).toBe("bundle");
      expect(fetchSpy).toHaveBeenCalledTimes(1);
      await worker.fetch(new Request("https://a.example/app"), { ADPILOT_CONTAINER: {} } as any, ctx);
      expect(fetchSpy).toHaveBeenCalledTimes(2);
    } finally {
      delete (globalThis as any).caches;
    }
  });
});

describe("staging container isolation", () => {
  const pilot = {
    ADPILOT_STAGE: "staging", ADPILOT_BACKEND_KEY: "test-backend",
    ADPILOT_AUTH_SECRET: "test-session", ADPILOT_CRON_SECRET: "test-cron",
    CONVEX_URL: "https://pilot-001.eu-west-1.convex.cloud/",
  };
  test("supplies both endpoints and retains production authentication", () => {
    expect(containerEnv({...pilot, ADPILOT_ENV: "dev", ADPILOT_STORE: "json"})).toMatchObject({
      ADPILOT_ENV: "production", ADPILOT_STAGE: "staging", ADPILOT_STORE: "convex",
      CONVEX_URL: "https://pilot-001.eu-west-1.convex.cloud",
      CONVEX_SITE_URL: "https://pilot-001.eu-west-1.convex.site",
    });
  });
  test.each([
    {CONVEX_URL: ""}, {ADPILOT_BACKEND_KEY: ""}, {ADPILOT_CRON_SECRET: " "},
    {ADPILOT_AUTH_SECRET: ""}, {CONVEX_URL: "https://coordinated-otter-408.eu-west-1.convex.cloud"},
    {CONVEX_SITE_URL: "https://another.convex.site"}, {CONVEX_URL: "http://pilot.convex.cloud"},
  ])("rejects incomplete or mixed deployment settings %#", (override) => {
    expect(() => containerEnv({...pilot,...override})).toThrow(/Staging requires/);
  });
  test("known staging origin is guarded independently of the marker", () => {
    expect(() => containerEnv({ADPILOT_PUBLIC_ORIGIN:"https://adpilot-staging.daniel-dobos.workers.dev"})).toThrow();
  });
});

describe("private staging edge", () => {
  const origin = "https://adpilot-staging.test.workers.dev";
  const password = "a".repeat(64);
  const env = {ADPILOT_STAGE: "staging", ADPILOT_PUBLIC_ORIGIN: origin,
    STAGING_PASSWORD: password, ADPILOT_CONTAINER: {}};
  test("denies missing or incorrect access before reaching the app", async () => {
    vi.mocked(getContainer).mockClear();
    expect((await worker.fetch(new Request(origin), env)).status).toBe(401);
    expect((await worker.fetch(new Request(origin, {headers: {"X-Staging-Access": "b".repeat(64)}}), env)).status).toBe(401);
    expect((await worker.fetch(new Request(origin), {...env, STAGING_PASSWORD: ""})).status).toBe(403);
    expect((await worker.fetch(new Request("https://other.example"), env)).status).toBe(403);
    expect(getContainer).not.toHaveBeenCalled();
    expect(CONTAINER_ENV_KEYS).not.toContain("STAGING_PASSWORD");
  });
  test("strips staging credentials and preserves API bearer", async () => {
    const fetch = vi.fn(async (_req: Request) => new Response("ok"));
    vi.mocked(getContainer).mockReturnValue({fetch} as any);
    for (const basic of [true, false]) {
      const headers = new Headers();
      headers.set("Authorization", basic ? "Basic " + btoa("staging:" + password) : "Bearer test");
      if (!basic) headers.set("X-Staging-Access", password);
      expect((await worker.fetch(new Request(origin + "/app", {headers}), env)).status).toBe(200);
      const forwarded = fetch.mock.calls.at(-1)![0].headers;
      expect(forwarded.get("Authorization")).toBe(basic ? null : "Bearer test");
      expect(forwarded.has("X-Staging-Access")).toBe(false);
    }
  });
});

test("staging rollout changes the restart fingerprint without claiming the image revision", async () => {
  const base = { ADPILOT_STAGE: "staging", CONVEX_URL: "https://demo.convex.cloud",
    ADPILOT_BACKEND_KEY: "k", ADPILOT_AUTH_SECRET: "a", ADPILOT_CRON_SECRET: "c" };
  const vars = containerEnv({...base, ADPILOT_STAGE_ROLLOUT: "a".repeat(40), ADPILOT_STAGING_REVISION: "bad"});
  expect(vars.ADPILOT_STAGING_REVISION).toBeUndefined();
  expect(await envFingerprint(vars)).not.toEqual(await envFingerprint(containerEnv(base)));
  expect(containerEnv({ADPILOT_STAGE_ROLLOUT: "b".repeat(40)}).ADPILOT_STAGE_ROLLOUT).toBeUndefined();
});

describe("internal owner workspace", () => {
  const base = {
    ADPILOT_PUBLIC_ORIGIN: "https://adpilot.daniel-dobos.workers.dev",
    ADPILOT_OWNER_TOOLS: "1",
    ADPILOT_OWNER_EXPORT_ORIGIN: "https://add-individual-solutions.com",
  };
  test("preserves customer selections and only adds the internal account", () => {
    const vars = containerEnv({...base, ADPILOT_INTELLIGENCE:"pilot",
      ADPILOT_WEB_TOOLS:'{"pilot":["rebuild"]}', ADPILOT_PRIVATE_TOOLS:'{"pilot":[]}'});
    expect(vars.ADPILOT_INTELLIGENCE).toBe("pilot,default");
    for (const k of ["ADPILOT_TOOL_CONTROL","ADPILOT_TOOL_CATALOG","ADPILOT_INTEL_EXPORT"]) {
      expect(vars[k]).toBe("default");
    }
    expect(JSON.parse(vars.ADPILOT_WEB_TOOLS)).toEqual({pilot:["rebuild"],default:["places","browser","rebuild"]});
    expect(JSON.parse(vars.ADPILOT_PRIVATE_TOOLS)).toEqual({pilot:[],default:["voice","desktop"]});
    expect(JSON.parse(vars.ADPILOT_EXPORT_ORIGINS)).toEqual({default:[base.ADPILOT_OWNER_EXPORT_ORIGIN]});
    for (const k of ["ADPILOT_CODE_MAP_ACL","ADPILOT_PLACES_KEY","ADPILOT_BROWSER_KEYS","ADPILOT_OWNER_TOOLS"]) {
      expect(vars[k]).toBeUndefined();
    }
  });
  test("requires explicit production opt-in and exact origin", () => {
    for (const override of [{ADPILOT_OWNER_TOOLS:""}, {ADPILOT_STAGE:"test"},
      {ADPILOT_PUBLIC_ORIGIN:"https://other.example"}, {ADPILOT_ENV:"dev"}]) {
      expect(containerEnv({...base,...override}).ADPILOT_INTELLIGENCE).toBeUndefined();
    }
    expect(containerEnv({...base,ADPILOT_OWNER_EXPORT_ORIGIN:"https://other.example"}).ADPILOT_EXPORT_ORIGINS).toBeUndefined();
  });
  test("respects disabled and malformed entries", () => {
    for (const value of ['{"default":[]}', 'null', '[]', 'invalid']) {
      expect(containerEnv({...base, ADPILOT_PRIVATE_TOOLS:value}).ADPILOT_PRIVATE_TOOLS).toBe(value);
    }
  });
});

describe("owner Browser Run",()=>{
 const origin="https://adpilot.daniel-dobos.workers.dev";
 const env={ADPILOT_PUBLIC_ORIGIN:origin,ADPILOT_OWNER_TOOLS:"1",ADPILOT_CRON_SECRET:"internal-test",
   LAYOUT_BROWSER:{script:vi.fn()},ADPILOT_CONTAINER:{}};
 test("requires owner, production, binding and scheduler auth",()=>{
   expect(containerEnv(env).ADPILOT_CF_LAYOUT_PILOT).toBe("1");
   for(const prop of ["ADPILOT_OWNER_TOOLS","ADPILOT_CRON_SECRET","LAYOUT_BROWSER","ADPILOT_PUBLIC_ORIGIN"])
     expect(containerEnv({...env,[prop]:null,ADPILOT_CF_LAYOUT_PILOT:"1"}).ADPILOT_CF_LAYOUT_PILOT).toBeUndefined();
   expect(containerEnv({...env,ADPILOT_CF_LAYOUT_PILOT:"0"}).ADPILOT_CF_LAYOUT_PILOT).toBeUndefined();
 });
 test.each(["ok","error","repeat","invalid","denied"])("private claim and completion %s",async mode=>{
   const id="br"+"a".repeat(32), lease={id,token:"b".repeat(64)};
   const metrics=[{width:390},{width:1440}];
   const script=vi.fn(async()=>{if(mode==="error")throw Error("timeout");
     return Response.json({success:true,result:mode==="invalid"?[]:metrics})});
   const fetch=vi.fn(async(r:Request)=>{
     const path=new URL(r.url).pathname;
     if(path==="/browser-runs")return Response.json({id,status:"queued",dispatch_layout:mode!=="repeat"},{status:202});
     expect(r.headers.get("X-Cron-Secret")).toBe("internal-test");
     expect(r.headers.get("Cookie")).toBe("admin=test");
     if(path.endsWith("internal-claim"))return mode==="denied"?new Response("",{status:403}):Response.json({lease,code:"private script"});
     expect(path).toBe("/browser-runs/"+id+"/internal-finish");
     expect(await r.json()).toEqual({...lease,checks:mode==="ok"?metrics:null});
     return Response.json({status:"done"});
   });
   vi.mocked(getContainer).mockReturnValue({fetch} as any);
   const res=await worker.fetch(new Request(origin+"/api/adpilot/browser-runs",{method:"POST",headers:{Cookie:"admin=test"},body:"{}"}),{...env,LAYOUT_BROWSER:{script}});
   expect(res.status).toBe(202);
   expect(await res.text()).not.toMatch(/private script|internal-test|token/);
   expect(fetch).toHaveBeenCalledTimes(mode==="repeat"?1:mode==="denied"?2:3);
   expect(script).toHaveBeenCalledTimes(["repeat","denied"].includes(mode)?0:1);
   if(mode==="ok")expect(script).toHaveBeenCalledWith("private script",{library:"playwright",timeout:15000,keepAlive:10000});
 });
});
