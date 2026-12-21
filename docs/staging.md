# AdPilot isolated staging

The [staging workflow](../.github/workflows/staging.yml) runs only on pushes to feature/phase4-private-tools in this repository. An empty selection registers the staging environment and skips deployment. A green prepare job alone proves no live checks. No workflow here merges, publishes ads or configures production.

Staging runs only nightly maintenance at 03:17 UTC. Scheduled publishing and queue polling stay off in staging. Production schedules are independent. Readiness checks the packaged code index against the deployed revision. The two synthetic sessions report median and maximum times for eight reads each at concurrency levels 1, 4 and 8. This sample measures session access only.

## 1. Lock down GitHub

Open [Settings → Environments](https://github.com/DanielPierre2023/adpilot/settings/environments) and select staging. If absent, create it. Under Deployment branches and tags select Selected branches and tags, add a **branch** rule for feature/phase4-private-tools only, and restrict writes to the branch to trusted maintainers. Add a required reviewer where supported. Use only environment secrets and variables below. Remove any repository or organization fallback with the same names. Do not copy production keys or customer records.

## 2. Select infrastructure

For the existing Workers Paid account, set STAGING_ACCOUNT_ID to the same account ID as the repository CLOUDFLARE_ACCOUNT_ID. The workflow then uses the existing repository CLOUDFLARE_API_TOKEN and ignores STAGING_CF_TOKEN. This shares account-level access and billing with production. The workflow verifies the daniel-dobos subdomain and generates a temporary staging-only configuration targeting adpilot-staging and adpilot-api-staging. No custom domain or DNS change is required. Skip to item 3 for the independent Convex project.

For a separate Cloudflare account use steps 1 and 2 as well.

1. In [Cloudflare](https://dash.cloudflare.com/) use a staging-only account with Workers Paid, Containers available and a workers.dev subdomain enabled. A new paid subscription and usage may incur charges. Use an unused adpilot-staging Worker name. Copy the 32-character account ID to the GitHub environment **variable** STAGING_ACCOUNT_ID. The workflow discovers this account's subdomain and uses only its adpilot-staging Worker. A separate account avoids giving the CI token rights to production.
2. In [API tokens](https://dash.cloudflare.com/profile/api-tokens) create a custom token scoped to that single account with Workers Scripts Edit and Workers Containers Edit (write), and access to read its Workers subdomain. Set an expiry. Save the token as the GitHub environment **secret** STAGING_CF_TOKEN. No production zone routes or DNS rights are needed.
3. In [Convex](https://dashboard.convex.dev/) create a separate staging project. Select a new empty **Development** deployment. Copy its HTTPS cloud URL, without a trailing slash, to **variable** STAGING_CONVEX_URL. In that deployment's Settings → Deploy Keys generate a deployment key with deploy and environment variable read/write access. Store the complete dev:NAME|... value as **secret** STAGING_CONVEX_DEPLOY_KEY. Never select Production or a team-wide key. The deployment name must match the URL. The workflow sets the shared backend key before uploading functions and refuses to replace a different key.

## 3. Generate staging secrets

On a trusted local machine run this command three times. On Windows use py instead of python if necessary.

```sh
python -c "import secrets; print(secrets.token_hex(32))"
```

Save each result separately in a password manager and in GitHub as an environment secret. Never put these in chat, issues, committed files or Actions variables.

| Name | Purpose |
| --- | --- |
| STAGING_SEED | Stable source for independent backend, session, scheduler and encryption keys. Losing it can make staging records unreadable. Keep it unchanged across deployments. |
| STAGING_PASSWORD | Browser access with username staging. This is separate from application login. |
| STAGING_SETUP_TOKEN | First synthetic platform administrator signup only. Keep with the operator. |

## 4. Deploy the reviewed revision

1. Check both the tests and Phase 4 runtime checks runs for the same branch head. Review the diff, especially workflow changes. Keep STAGING_TENANTS unset.
2. Set the environment **variable** STAGING_SHA to the complete 40-character commit. Open [Actions](https://github.com/DanielPierre2023/adpilot/actions), select AdPilot isolated staging for that SHA, and choose Re-run all jobs. The workflow rechecks the branch tip. A second approval may be needed on protected environments. Clear STAGING_SHA after use.
3. Confirm deploy actually ran. The final log line identifies the private URL. The probes require edge denial without credentials, denial of operator access with just the edge password, successful Convex checks and the exact container revision. A redirect, stale revision, or missing secret does not pass.
4. Sign in at the edge with staging and STAGING_PASSWORD. Create the first admin using STAGING_SETUP_TOKEN. Create two disposable owner accounts behind the gate. Use test-only addresses, brands and plans. Record the admin user ID and the two account IDs. Never grant the staging password to untrusted users.

## 5. Enable only the approved test accounts

Add the following to the same environment. Set the SHA again and re-run all jobs on the reviewed commit.

| Kind | Name | Value |
| --- | --- | --- |
| Variable | STAGING_TENANTS | Two distinct 16-character lowercase hexadecimal account IDs separated by one comma, no spaces |
| Variable | STAGING_ADMIN_ID | The synthetic engineering administrator's 16-character user ID |
| Variable | STAGING_EXPORT_ORIGIN | A public HTTPS origin you control, no path or trailing slash, with an authorized catalog and robots rules |
| Secret | STAGING_BROWSER_TOKEN | A fourth independent random hex value from step 3 |
| Secret | STAGING_PLACES_KEY | [Google Cloud](https://console.cloud.google.com/apis/credentials) test project key restricted to Places API (New) and approved server egress, with low quotas. Confirm billing and egress before use. |

Only the first tenant gets an export origin and browser token. Use the second for denial tests. For supervised agents set ADPILOT_STAGING_ORIGIN to the exact deployed HTTPS origin and inject ADPILOT_STAGING_ACCESS from STAGING_PASSWORD on the trusted supervisor only. Use python -m deploy.browser.runner from the repository root with ADPILOT_WORKER_TOKEN from STAGING_BROWSER_TOKEN. Keep these out of the page and speech containers. Follow [governance](tool-governance.md), [workspace](intelligence.md), [browser](web-tools.md) and [private tools](private-tools.md) for role, policy, entitlement, pairing and consent setup.

## 6. Record acceptance and remove access

Follow [the release audit](phase4-release-audit.md). Record the SHA, test identities by opaque ID, timings, quota outcomes, isolation, expiry, consent withdrawal, supervised desktop and listening results, scheduled cleanup and recovery. No sensitive media or credentials in logs. The infrastructure probe does not establish these results.

If deployment stops after Convex, keep traffic gated and inspect both services. Check the key prefix, deployment match, environment permissions and existing backend key before retrying. Never force a key overwrite. If the origin gives 404 check the account and workers.dev setting. A 401 without edge credentials is expected. For rollback freeze writes, revoke devices and leases, and restore the reviewed previous version in the isolated account with its compatible database. Verify the old revision before restoring the candidate. Keep main blocked until both are verified. Clear STAGING_SHA, remove tenant access, revoke unneeded tokens and stop staging resources when testing finishes.

## Synthetic staging rehearsal

Keep STAGING_TENANTS empty and explicitly select the exact candidate by setting STAGING_SHA to qa- followed by the full commit hash. Run the staging workflow for that commit and disable the selection afterwards. This mode is restricted to the configured AdPilot staging Worker and development store. It creates or reuses two synthetic owners with test plan entitlements in that store. The runner uses separate derived passwords, never the administrator session. It retains the synthetic workspaces for repeat testing. No billing provider is contacted.

The rehearsal checks the deployed API, tenant isolation, conditional writes and revocation. Test devices and API keys are revoked after use. A configured STAGING_PLACES_KEY permits a runner search and details request plus one deployed search. Set STAGING_EXPORT_ORIGIN to https://add-individual-solutions.com only with site authorization. QA checks the homepage with the runner and again through the deployed service. A zero-record result does not verify a populated export. Otherwise only the unavailable-key behavior is tested. Rights and consent rejection checks do not establish authorized export, approved media generation or interactive desktop acceptance. No release approval follows automatically. A regular deployment with empty STAGING_TENANTS returns the tool flags to disabled.

### Operator access for fresh QA stores

QA mode uses the existing setup token only on the pinned development deployment when bootstrap is open and there are no users. It never resets an existing administrator or recovers a sealed database. If the run reports a freshly initialized operator, the staging login is adpilot-qa-admin@example.invalid. To recover its initial password, use the following on a trusted local terminal with the original staging setup token from your password manager. Never run this in CI. Change the password in staging after login.

```sh
python -c "import getpass,hmac; print(hmac.digest(bytes.fromhex(getpass.getpass('Setup token ')), b'adpilot/staging/admin/v1', 'sha256').hex())"
```
