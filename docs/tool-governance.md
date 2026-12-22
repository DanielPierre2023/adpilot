# AdPilot tool governance and structured exports

These opt-in capabilities extend the existing agency service. The six contracts describe the existing REST operations. The three write operations share their enforcement point with MCP. Studio-native publishing, billing, client approval and paid-ad launch retain their existing checks. This feature does not grant ad-spend authority.

## Roll out to a staging tenant

1. Deploy the Convex functions first, including `records:commitControl`. It uses the existing indexed records table and backend key. No table migration is needed. Use the existing tenant purge procedure. The JSON backend is for small development installations. Its ledger is a single atomic file per tenant. Use Convex for multiple replicas and production. Do not mix storage backends for a tenant.
2. Deploy the API, extensions and Cloudflare Worker together. Replace the sample account ID below with a staging tenant. Each rollout flag accepts comma-separated account IDs. Unset means off. A star enables all accounts, so avoid it for a pilot. Keep the existing backend key configured. Restart containers after changing settings.
3. Enable the catalog first. Drain prior automation jobs and enable the freeze flag before enabling enforcement. Establish a policy and verify permissions before unfreezing. A governed tenant with no policy can read but cannot submit automation writes. Enabling governance blocks legacy direct write calls from REST and MCP. Migrate automation clients to the approval flow first.
4. Verify the approved site origin and the operator's right to export its products separately. Only list explicit authorized HTTPS origins. The origin map is a JSON object keyed by account ID. An optional "*" entry is a shared fallback. Omit it for tenant-specific access.

Example environment for a tenant named acme01

```dotenv
ADPILOT_TOOL_CATALOG=acme01
ADPILOT_TOOL_CONTROL=acme01
ADPILOT_TOOL_FREEZE=acme01
ADPILOT_INTEL_EXPORT=acme01
ADPILOT_EXPORT_ORIGINS={"acme01":["https://shop.example"]}
```

## Owner workflow

Sign in as the tenant owner. Open Settings → API keys → Tool governance. Note the reviewer ID. Save a versioned policy like the example below, replacing shop with an existing brand slug. Keep an independent member as the automation key creator with the appropriate brand access and permissions. Grant only the scopes required by that workflow. Test with two synthetic tenants and verify the second cannot access the first tenant's ledger.

```json
{
  "brands": ["shop"],
  "roles": ["member"],
  "tools": ["create_campaign_kit", "request_approval", "schedule_post"],
  "data_classes": ["brand", "creative", "public"],
  "max_units": 4,
  "daily_units": 20,
  "separate_reviewer": true,
  "ttl_seconds": 300
}
```

The first save uses expected_version 0. Concurrent edits return 409. GET /actions/policy returns the current version, reviewer ID, freeze state and used units. PUT /actions/policy accepts an object with expected_version and policy. POST /actions/policy/restore accepts expected_version and from_version. Restoring always increments the revision, so old grants stay invalid. A change also prevents previously approved campaign jobs from starting under outdated policy.

Units are per tenant per UTC day. A campaign consumes variants multiplied by platforms. A review consumes one unit per item. One organic post consumes one unit. This is a throughput budget. Existing quotas, metering and spend controls still apply. A successful submission consumes its units even when a downstream job later fails. The freeze flag prevents new governed submissions and stops queued campaign generation. It cannot recall posts already sent to the scheduler or undo an external operation.

## Automation client

Remove the staging tenant from the freeze flag only after saving the policy. Start with a synthetic brand. In a trusted terminal set ADPILOT_ORIGIN to your staging HTTPS origin and ADPILOT_REVIEWER to the owner ID. The following Python example prompts privately for an API key with read and generate access. It only requests a preview. Run in the project's Python environment.

```python
import getpass, json, os, uuid
import httpx

origin = os.environ["ADPILOT_ORIGIN"].rstrip("/")
if not origin.startswith("https://"):
    raise ValueError("Use your trusted staging HTTPS origin")
headers = {"Authorization": "Bearer " + getpass.getpass("Agency test key: ")}
with httpx.Client(base_url=origin, headers=headers, follow_redirects=False, timeout=15) as client:
    catalog = client.get("/api/v1/tool-catalog", params={"version": 1})
    catalog.raise_for_status()
    kit = next(t for t in catalog.json()["tools"] if t["id"] == "create_campaign_kit")
    assert "shop" in kit["brands"] and kit["requires_preview"]
    request = {
        "tool": kit["id"], "version": kit["version"], "reviewer": os.environ["ADPILOT_REVIEWER"],
        "idempotency_key": uuid.uuid4().hex,
        "arguments": {"brand": "shop", "platforms": ["meta"], "n_variants": 1}
    }
    preview = client.post("/actions/preview", json=request)
    preview.raise_for_status()
    print(json.dumps(preview.json()["confirmation"], indent=2))
```

Keep each idempotency key and request together in the automation client. Retry the identical preview with the same key if its response is lost. Never regenerate keys to recover an unknown submission. The API key remains with the client. Transfer only the confirmation object to the designated owner over an approved channel. It may contain confidential creative text.

In the owner panel paste the confirmation, choose Validate and inspect, and check the server-returned tool, actor, brand, arguments, expiration and cost. Editing the input clears authorization to submit in the UI. Approval calls POST /actions/confirm and can consume credits or schedule real work. The server independently rechecks all constraints. Inspect and confirm accept the same confirmation object through an authenticated owner session. An agent's bearer token alone cannot approve. Read tools remain available via MCP. For a governed MCP write use the REST preview flow and submit once through the owner panel.

## Incident handling and rollback

- Inspect GET /actions/ledger/{action_id} as the owner. The control ledger records identifiers, state, policy version, reason, digest and units. It does not store raw API credentials or the action body. Retain the original confirmation privately. A submitted action means the underlying service accepted it, not that every downstream operation succeeded.
- On 409 recheck the ledger and revision. On a timeout, lost response or 502, stop automation. An uncertain or in-flight reservation prevents the same normalized payload from being dispatched again under another key. Confirm the outcome against the relevant job, approval, scheduler and provider records. Do not assume a timeout means failure.
- Only after verification may an owner POST /actions/ledger/{action_id}/reconcile with `{"outcome":"executed","evidence_ref":"OPS-123"}` or `{"outcome":"not_executed","evidence_ref":"OPS-124"}`. Use a ticket ID without personal data. Only a verified non-execution releases units. A stranded reserved entry must be at least one hour old. Ensure no worker is still processing it. The original key remains consumed.
- Freeze the tenant first during rollback. Restore the prior policy as a new version. Disable catalog and export independently. Removing both control and freeze restores legacy direct writes, so keep the freeze until explicitly authorized to resume. Preserve the Convex function and ledger for reconciliation.
- Review queue age, policy denials, stale reservations, tenant isolation, credit usage and repeat submissions before expanding rollout. Apply organization-specific retention and access controls to the ledger. Do not purge unresolved reservations.

## Product projection

Open Site intelligence on an approved brand, attest rights and download product JSON. Editors may also POST /brands/{slug}/intel/export with `{"rights_confirmed":true,"origin":"https://shop.example","paths":["/products","/sale"]}`. With no paths the configured brand path is used. Up to five unique same-origin paths are permitted. GET on the same route reports availability. The export never follows redirects, fetches private targets, renders JavaScript or calls a language model. Missing robots.txt (404) permits processing. Other access failures, unsupported robots path patterns and crawl constraints stop the export. Page reads use the guarded fetcher, a shared scrape rate limit and bounded bytes and time.

Version 1 returns the retrieval timestamp, source URLs, stable product IDs, fields, field provenance, counts and rejection reasons. It uses structured product data, with microdata or Open Graph fallback. The first valid SKU per brand and origin wins. Without a SKU, URL and normalized name identify a product. Repeated exports are projections and do not append records to brand storage. Upsert by ID downstream. Limits include 200 output candidates and the existing parser's input bounds. Counts refer to detected product candidates, not arbitrary HTML elements.

## Verification

Run the repository CI environment with synthetic accounts, no production secrets and the local browser installed.

```sh
python -m pytest -q tests/test_tool_control.py tests/test_intel_export.py tests/test_agency_api.py tests/test_route_authorization.py
python -m pytest -q tests/e2e/test_tool_control_ui.py
python scripts/check_js.py
bash scripts/convex_typecheck.sh
bash tests/convex/run.sh
bash tests/worker/run.sh
```

Before enabling a production tenant run staging checks against the deployed Convex function, a verified test website, isolated provider accounts and a revoked key. Confirm a simultaneous second approval cannot reserve units, a policy rollback invalidates a preview and an uncertain dispatch can be reconciled exactly once.
