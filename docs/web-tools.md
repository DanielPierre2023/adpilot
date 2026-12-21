# Phase 3 · Web tools

Open **Studio → Web tools** as an editor or owner. Select a brand for browser checks and rebuilds. Places research belongs to the account. The tools start disabled. No changes to the slim API image or Convex schema are required. The Phase 1 control record mutation must already be deployed.

## Pilot setup

1. Verify ownership of the exact HTTPS origin outside AdPilot. Record the evidence, reviewer and permitted paths in your change ticket. The server uses the configured operator allowlist as proof of verification. It does not automate DNS challenges. Grant access only for public sites where reading all public pages is authorized.
2. Keep the existing account entries when adding new settings. Use a secret manager for dedicated worker credentials and the separate server-side Places key. The following JSON uses example identifiers.
3. Start with one staging tenant. Enable each service only after checking its dependencies. The optional two-person rule requires a distinct eligible owner on the account.
4. For Cloudflare use the existing Worker configuration and restart the API containers after changing settings. Use the same configuration for each replica. Never put secrets in frontend variables.

| API setting | Example or meaning |
| --- | --- |
| ADPILOT_WEB_TOOLS | `{"acct1":["browser","rebuild","places"]}` |
| ADPILOT_EXPORT_ORIGINS | `{"acct1":["https://shop.example"]}` matching the registered brand origin |
| ADPILOT_BROWSER_KEYS | Object keyed by account ID. Give each account its own random, printable token of at least 32 characters. Generate one with `python -c 'import secrets; print(secrets.token_urlsafe(48))'` in a private terminal |
| ADPILOT_SITE_TWO_PERSON | Set to `1` to prevent approval by the original author or last editor. Default owner review allows self-review |
| ADPILOT_PLACES_KEY | Isolated staging only. Production ignores this setting for all accounts. |

An editor can check readiness with GET /web-tools?brand=shop. An explicit tenant origin is required even if product export allows wildcards. Browser and rebuild requests require the rights checkbox, a single plain path, current brand access and robots permission. The API uses the product export reader with its DNS pinning, response limits and no automatic redirects.

## Isolated browser runner

Use a dedicated Linux worker with rootless Docker, working user namespaces, Python 3.11+ and the repository's locked dependencies. The supervisor needs access to its own container runtime. Never give the web API or a page container a Docker socket. Use a reviewed Chromium-compatible seccomp profile on hosts that restrict user namespaces. [Playwright container guidance](https://playwright.dev/python/docs/docker) describes the host requirements. Keep the Chromium sandbox enabled.

From the repository root on the worker host, prepare the image and run the offline smoke check first.

```sh
python3 -m venv .venv-browser
. .venv-browser/bin/activate
python -m pip install --require-hashes -r requirements.lock
docker build -f deploy/browser/Dockerfile -t adpilot-browser:v1 .
# Review this profile for the dedicated host. Preparation verifies the upstream hash.
PROFILE_DIR="$(mktemp -d)"
curl -fsSL https://raw.githubusercontent.com/microsoft/playwright/v1.66.1/utils/docker/seccomp_profile.json -o "$PROFILE_DIR/upstream.json"
export ADPILOT_BROWSER_SECCOMP="$PROFILE_DIR/adpilot.json"
python deploy/browser/profile.py "$PROFILE_DIR/upstream.json" "$ADPILOT_BROWSER_SECCOMP"
python deploy/browser/smoke.py
```

Inject ADPILOT_WORKER_TOKEN with the same account-specific secret used in the API's ADPILOT_BROWSER_KEYS. Run one supervised polling process per configured account. Only the supervisor needs HTTPS access to the API.

```sh
export ADPILOT_URL='https://staging.example'
export ADPILOT_WORKER_ACCOUNT='acct1'
python deploy/browser/runner.py
```

POST /browser-runs with a session and this sample body. Retain the returned ID. Retrying the same request ID returns the existing job while it is in the account's last 50 runs.

```json
{"brand":"shop","origin":"https://shop.example","path":"/catalog","rights_confirmed":true,"request_id":"catalog-qa-001","recipe":"layout-v1"}
```

Read GET /browser-runs/{id} or POST /browser-runs/{id}/cancel. Up to eight pending jobs share one account queue. Queued runs expire after five minutes. Workers use a 75-second lease. The API checks access again when a worker claims a run. The private worker protocol uses POST /web-worker/claim, /check and /finish with X-Web-Account and X-Web-Token. Redact these headers and disable request and response body logging. Do not cache worker traffic.

The recipe examines server-delivered HTML and inline styles at 390 and 1440 pixels. It reports H1 count, missing alt attributes, main landmark, title and overflow. JavaScript and external resources are disabled. Pages relying on external CSS or client rendering can differ from live browser output. This recipe never logs in, clicks, submits forms or stores screenshots. A cancellation invalidates the lease immediately. The supervisor polls while rendering and removes the container on cancellation or timeout. An in-progress bounded page read may finish before the API observes cancellation. Check that the job is cancelled and no job container remains on the host.

## Owned-site rebuild

POST /site-rebuilds with the same brand, origin, path and rights fields, omitting request_id and recipe. Save the returned ID to reopen the proof. Only clean public headings and paragraphs enter the structured model. The output uses a fixed component set, local CSS and the Phase 2 palette when enabled. The proof uses a sandboxed iframe with an opaque origin. Source scripts, forms, images, tracking code and external links are never copied. Review all visible text for personal data and confidential material. Automated filters cannot identify every sensitive phrase.

| Method and path | Behavior |
| --- | --- |
| GET /site-rebuilds/{id} | Read proof, model, fingerprint and version |
| PUT /site-rebuilds/{id} | Submit version and complete model with title, intro, language, layout and up to six heading/text sections |
| POST /site-rebuilds/{id}/reset | Submit version to restore the initial model |
| POST /site-rebuilds/{id}/approve | Owner sends version, fingerprint and rights_confirmed set to true |
| GET /site-rebuilds/{id}/export | Download reviewed index.html for offline use |

Each edit or reset invalidates approval. A 409 indicates stale state or missing approval. The review controls the export endpoint. Reviewers with preview access can already read the proof. The account limit is 40 attempts per UTC day. Proof access expires in 24 hours. An expired record is reduced to a tombstone on next read. Unopened expired data persists until storage cleanup. Apply your retention policy to control records and backups before rollout.

## Places research

Production uses a separate customer credential per opted-in workspace. No customer is enrolled by a plan upgrade alone. Add only the intended tenant ID to the places rollout. In Web tools, the workspace owner opens the Google Places key panel and supplies a dedicated standard API key restricted to Places API (New). Enable billing on the customer's Google Cloud project, apply quotas and restrict key use to service egress IPs where stable addresses exist. Google bills the project that owns the key. A daily AdPilot request allowance does not guarantee free usage. The administrator can test search and lookup without a provider key using the built-in fictional museum sample. The sample never makes a Google request. Connecting a key switches that workspace to live mode.

The owner must acknowledge billing before connecting or rotating the key. Editors may run live requests with that key. Disconnect stops new calls and discards results from any requests still in flight, which Google may already have charged. Disconnect remains available following downgrade or removal from rollout. Revoke the old credential in Google Cloud as well. The server stores authenticated ciphertext bound to the workspace using the existing encryption keyring. Preserve keyring backups during rotation. No key is returned by the API. Exclude request bodies and provider headers from logs. A revision conflict requires refreshing the panel. Setup uses POST /places/key with revision, key and accept_billing set to true. Removal uses revision and remove set to true. Use POST /places/sample only in the internal workspace for offline fixtures.

 Review the [provider policies](https://developers.google.com/maps/documentation/places/web-service/policies), regional terms, attribution, privacy notice and applicable user terms before activating the key. Test a known place in staging and confirm usage in provider monitoring.

POST /places/search with `{"query":"coffee in Nicosia","limit":5}`. POST /places/lookup with `{"place_id":"ID_FROM_SEARCH"}`. The Places field mask selects ID, display name, formatted address, Maps URI and provider attribution. The UI presents source attribution and a separately labeled ID. It clears results on close or Clear. Queries and returned details are transient, with no campaign export or saved lead list. The store records the daily count and the encrypted workspace key. Keep request bodies out of observability sinks.

The UTC daily allowances are Business 25, Agency 100, Agency Pro 200 and Enterprise 400. The platform house workspace has 400 when connected. Other plans are denied. Failed provider calls consume a reservation. The account rate limit is 20 per minute. A 429 indicates a local or provider limit, 503 a missing configuration, 504 a timeout and 502 an upstream failure. Avoid blind retries.

## Regression and rollback

```sh
python -m pytest -q tests/test_webtools.py tests/test_intel_export.py tests/test_route_authorization.py tests/test_security_cross_tenant.py
python -m playwright install chromium
python -m pytest -q tests/e2e/test_webtools_browser.py
python scripts/check_js.py
bash tests/worker/run.sh
```

In staging run the worker smoke check and a complete browser job with cancellation, open a reviewed export offline, then test a restricted Places key. Verify no transient payloads reach logs or campaign exports. Disable an individual tool by removing its name from ADPILOT_WEB_TOOLS. For worker shutdown cancel pending jobs, stop polling and confirm container removal. Revoke the worker token or provider key as appropriate. Revoke origin grants separately if the tenant loses website rights. No branch merge or production rollout is part of these steps.
