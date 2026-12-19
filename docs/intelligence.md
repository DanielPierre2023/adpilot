# Phase 2 · Tool workspace

Open **Studio → Tool workspace** after selecting a brand. The services are off by default. This change uses existing Phase 1 control records, account roles, client assignments, brand memory, renderers and approval policies. It requires the Phase 1 store implementation, including the Convex commitControl mutation when using Convex. It adds no provider credentials.

## Roll out to a pilot account

Set the following in the backend environment or Worker configuration and restart the service. Substitute actual account and user IDs.

```sh
export ADPILOT_INTELLIGENCE='account-id'
export ADPILOT_INTELLIGENCE_TOOLS='docs,design,skills,assistant'
export ADPILOT_TOOL_CONTROL='account-id'
export ADPILOT_CODE_MAP_ACL='{"DanielPierre2023/adpilot":["engineering-platform-admin-id"]}'
```

Preserve existing account lists when changing the comma-separated flags. An asterisk enables every account. Enabling tool control affects other API and MCP writes for the selected accounts. Configure the Phase 1 owner policy, permitted tools, brands, roles, data classes, daily budget and independent reviewer before enabling assisted actions. Verify the signed-in session with GET /intelligence/capabilities. The engineering ACL is independent of tenant rollout. Leave it empty unless required.

### Official sources

POST /docs/search takes `{"provider":"python","query":"parser"}`. The catalog covers one selected documentation topic per provider. The search terms stay local. The service fetches fixed public pages through the existing network guard and follows only configured aliases. Results include section links, excerpts, retrieval time, version and freshness. A missing date means unknown freshness. Dates older than 90 days trigger a warning. A source match reports a text match and requires human verification. Treat excerpts as untrusted text. An outage, incompatible page or missing match returns unverified. Use existing Help for internal guidance.

### Brand design

Open Brand design, edit the palette, licensed family and margin, then preview real square and portrait renders. Check the headline, CTA and warning list. An owner can activate a passing proof. Text needs a contrast ratio of 4.5 and accents need 3. New generated placement sets use active tokens. Existing assets keep their appearance. Use Sizes & edit to proof their copy against the current palette. The sample checks flat backgrounds. Check photography and other placements separately.

GET /brands/acme/design-tokens reads the current version. POST to its /preview suffix with the following body.

```json
{"tokens":{"family":"Inter","margin_percent":7,"background":"#102d3a","foreground":"#ffffff","accent":"#a7efce"},"headline":"Open Studio","cta":"See details"}
```

PUT to the original path with the same body plus expected_version. POST to /restore with `{"expected_version":2,"from_version":1}` to create revision 3. A 409 means refresh before another edit. Promotions validate the proof again and atomically save an immutable snapshot.

### Marketing drafts

GET /marketing-skills?brand=acme returns 32 versioned tasks plus allowed selections. POST /marketing-skills/social-post/draft with a signed-in editor session and the following example.

```json
{"brand":"acme","reviewer":"owner-user-id","request_id":"launch-draft-0001","locale":"en","product":"Studio guide","version":1}
```

Use a configured product or omit it for brand-level work. Supply market when configured. Reuse the same request ID on a retry. The author and assigned owner can retrieve the saved result at GET /marketing-skills/drafts/{id}. Provide source_text for claim-audit only. That task retains the submitted text. Other tasks keep a source digest. Treat drafts, evidence and snapshots as tenant data when configuring retention and deletion.

These are deterministic editorial templates. The specialist roster gives review assignments. Core copy fragments support en, ro, el, de and fr. Analysis notes and some longer examples are English. Review word targets, factual context, product matches, translation, consent and local disclosures before use. Brand memory supplies approved claims that have evidence, banned terms and mandatory disclosures. Only social-post supports direct handoff to an assisted publication preview. A draft by itself cannot schedule anything.

### Action planner

The Studio session endpoint POST /assistant/preview runs permitted reads and estimates actions. The bearer API below also creates a pending Phase 1 review for a final action. API keys stay outside Studio. Use a scoped key and a unique request ID per plan.

```sh
curl --fail-with-body "$ADPILOT_URL/api/v1/assistant/preview" \
  -H "Authorization: Bearer $ADPILOT_KEY" -H "Content-Type: application/json" \
  --data '{"brand":"acme","request_id":"launch-plan-0001","reviewer":"owner-user-id","steps":[{"intent":"find"},{"intent":"campaign","arguments":{"n_variants":2,"platforms":["meta"]}}]}'
```

Choose up to three steps. Reads are find, creatives and job (supply job_id in arguments). Only the final step can be campaign, review or publish. Costs are governance units and cost classes. Currency billing is separate. A failed read stops the plan. To review a saved draft, use `{"intent":"publish","draft_id":"draft…","arguments":{"platform":"meta"}}` with its exact ID, assigned reviewer and a key belonging to an authorized participant. Do not supply caption with draft_id.

Send the returned review.confirmation object through Phase 1 inspection and owner confirmation. Only an explicit confirmation can dispatch. Keep downstream client approvals in place. A changed policy, expired action, changed draft memory or consumed ID requires a fresh review. For uncertain dispatch, reconcile the original action before retrying. Never auto-confirm in a client.

### Engineering code map

The GitHub workflow builds the Python AST index in CI for approved directories only. Deployment generates the index from the checked-out revision before building the container. Every result links to that revision. GET /internal/code-map?q=preview&revision=FULL_SHA requires a platform administrator on the repository ACL. Supply the expected 40-character commit for freshness comparison. Without it, freshness is unknown. A local checkout without the artifact returns 503. Static call edges omit runtime dispatch and dynamically imported targets.

## Verification and rollback

```sh
python -m pytest -q tests/test_intelligence_workspace.py tests/test_tool_control.py tests/test_security_cross_tenant.py
python -m playwright install chromium
python -m pytest -q tests/e2e/test_workspace_ui.py tests/e2e/test_tool_control_ui.py
python scripts/check_js.py
python scripts/check_lock.py
bash tests/worker/run.sh
```

Before enabling live accounts, verify the CI index against the deployed SHA, check provider reachability, exercise a staging approval with a test identity and inspect stored records in the configured backend. Remove a service from ADPILOT_INTELLIGENCE_TOOLS to pause it. Removing the account from ADPILOT_INTELLIGENCE stops all four tenant tools. This also stops token application on new renders. Pending assisted actions recheck rollout at confirmation. Existing manual jobs remain available. Clear the engineering ACL to revoke access, remove the generated symbols.json from affected images and retire old images and caches when purging a repository index.
