# Convex function tests

These test the **real** Convex functions (`convex/*.ts`) with Convex's official
[`convex-test`](https://docs.convex.dev/testing/convex-test) harness. The Python suite
(`pytest`) mocks the store, so it cannot catch bugs inside the Convex functions — this
suite can.

## Run

```bash
bash tests/convex/run.sh
```

It builds a throwaway harness in a temp dir (so the repo's `convex/` stays untouched and
nothing here affects `convex deploy`), installs `convex` + `convex-test` + `vitest`, and
runs the functions. No Convex deployment, login, or network beyond npm is required.

## What `backend_auth.test.ts` guards

The backend-key guard (`convex/lib.ts :: assertBackend`, and `checkBackendKey` used by
the HTTP actions in `convex/http.ts`). The store **fails closed**:

- no `ADPILOT_BACKEND_KEY` → every gateway refuses (`server misconfigured`), whatever
  `NODE_ENV` says; the HTTP actions answer 503;
- a configured key → enforced in constant time (matching auth ok; wrong, prefix-only or
  missing auth rejected);
- `ADPILOT_ALLOW_OPEN_STORE=1` with no key → open store, for local development only.

> `convex deploy` ignores `*.test.ts` and the harness lives under `tests/`, so none of
> this is bundled or shipped to Convex.
