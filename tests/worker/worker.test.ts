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
  visitorCountry, VISITOR_COUNTRY_HEADER } from "./index";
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
