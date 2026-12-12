# AdPilot — Setup (no terminal needed)

Everything here is done by **clicking in websites** — GitHub, Convex and Cloudflare
dashboards. You never open a terminal. Do it once; after that, every change I push
deploys itself.

---

## What you get

- A web **admin page** to add your projects (with or without a website) and generate
  ads — all by filling forms.
- **Convex** stores your projects, campaigns and ads.
- **Cloudflare** runs the engine (copy + images + video).
- **GitHub Actions** deploy Convex and Cloudflare automatically whenever the code
  changes — so you don't run anything.

---

## Step 1 — Convex deploy key (2 min)

1. Open your Convex project: https://dashboard.convex.dev/t/daniel-dobos/adpilot
2. Left sidebar → **Settings** → **Deploy Keys** (or "Production Deploy Key").
3. Click **Generate** and **Copy** the key.

## Step 2 — Cloudflare API token + account ID (3 min)

1. Go to https://dash.cloudflare.com → top-right profile → **My Profile** →
   **API Tokens** → **Create Token** → use the **"Edit Cloudflare Workers"** template →
   **Continue** → **Create Token** → **Copy** it.
2. Back on the Cloudflare dashboard home, copy your **Account ID** (right-hand side).

## Step 3 — Paste those into GitHub (3 min)

1. Open your repo: https://github.com/DanielPierre2023/adpilot
2. **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
3. Add these three (name on the left, paste value on the right):

   | Name | Value |
   |---|---|
   | `CONVEX_DEPLOY_KEY` | the key from Step 1 |
   | `CLOUDFLARE_API_TOKEN` | the token from Step 2 |
   | `CLOUDFLARE_ACCOUNT_ID` | the account ID from Step 2 |

## Step 4 — Turn on deploys (1 min)

1. In the repo → **Actions** tab. If it asks to enable workflows, click **Enable**.
2. Click **deploy-convex** → **Run workflow** → **Run**. Wait for the green check.
3. Click **deploy-cloudflare** → **Run workflow** → **Run**. Wait for the green check.

(After this, they run automatically on every change — no clicking needed.)

## Step 5 — Add your LLM keys (so copy is top quality) (3 min)

In the **Cloudflare dashboard** → **Workers & Pages** → open **adpilot** →
**Settings** → **Variables and Secrets** → add:

- Secrets (Type **Secret**): `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`,
  `OPENROUTER_API_KEY` (add whichever you have — the engine uses them in order and
  switches automatically when one runs out). This is the **only** place keys live: the
  admin console does not accept them. Every other key (WaveSpeed video, the Meta app,
  the Meta Ad Library token, Stripe) is listed step by step in
  [`docs/OPERATOR_KEYS.md`](docs/OPERATOR_KEYS.md).
- Plain variables: `ADPILOT_LLM_CHAIN` = `anthropic,openai,gemini,openrouter`,
  `CONVEX_URL` = your Convex URL (Convex dashboard → Settings; looks like
  `https://valuable-mallard-288.convex.cloud`), and `ADPILOT_STORE` = `convex`.

Click **Deploy** / **Save** on the Worker to apply.

---

## Step 6 — Use it

Open your Worker's admin page:

```
https://adpilot.<your-subdomain>.workers.dev/admin
```

(The exact URL is shown at the end of the **deploy-cloudflare** run, and on the
Worker's page in Cloudflare.)

There you can:
- **Add a project** — type a name; paste a website URL and click **Auto-fill**, or
  leave the URL blank and fill the fields yourself for projects with no site yet.
- **Edit / Delete** any project.
- **Generate copy** — pick a project + platforms, click Generate.

That's it — no terminal, ever. If anything errors, send me a screenshot of the
failing step and I'll fix it in the repo; it redeploys itself.
