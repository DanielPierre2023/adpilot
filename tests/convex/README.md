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

The backend-key guard (`convex/lib.ts :: assertBackend`). Convex injects
`NODE_ENV=production` into every production deployment; an earlier version treated that
as an enforcement trigger, so with no `ADPILOT_BACKEND_KEY` set **every** public gateway
threw `server misconfigured` and signup/login/admin 500'd platform-wide. The suite proves:

- production env + no key + no explicit enforce flag → **fails open** (signup path works);
- a configured key → enforced (matching auth ok; wrong/missing auth rejected);
- `ADPILOT_ENFORCE_BACKEND_KEY=1` with no key → fails closed loudly (deliberate lockdown).

> `convex deploy` ignores `*.test.ts` and the harness lives under `tests/`, so none of
> this is bundled or shipped to Convex.
