# AdPilot × Convex

The Python `ConvexStore` (adpilot/store/convex_store.py) calls the functions here.

## Setup
```bash
cd convex
npm install
npx convex dev          # creates the deployment, prints your CONVEX_URL
```
Then point AdPilot at it:
```bash
export ADPILOT_STORE=convex
export CONVEX_URL="https://<your-deployment>.convex.cloud"
# optional, for authenticated writes:
export CONVEX_AUTH_TOKEN="..."
pip install convex
```

## Tables
- `adCampaigns` — one row per campaign (`campaignId`, `brand`, full `data`), indexed by both.
- `adSets` — generated copy+creative sets, indexed by `brand`.

## Functions (called by the Python store)
`ads:saveCampaign`, `ads:getCampaign`, `ads:listCampaigns`, `ads:saveAdset`, `ads:listAdsets`.

Functions are public by default. For production, add Convex auth and verify the
caller in each handler, then set `CONVEX_AUTH_TOKEN` on the backend.
