# Four-phase release review

Reviewed on 19 December 2026 against Phase 4 commit 3878609388ec9d3ec9a30a5e40eae5d40874a0e8. The corrective commit contains this report and regression coverage. Keep the rollout switches off outside staging. Hold the merge until the release checks below are recorded for the candidate SHA.

## Local results

589 distinct checks passed across targeted runs. The 529 Python and Chromium cases in 55 files include the cross-phase rehearsal and 14 Studio loopback tests. The Worker harness passed 39 cases and the Convex harness passed 21. Repeated tests are counted once. Ruff's selected rules, 58-package lock consistency, JavaScript syntax checks and Convex type checking passed.

The first offline storage run blocked its own loopback server and failed three assertions. All six storage cases passed with local HTTP enabled. The browser expiry regression initially patched an unused store instance. The corrected test exercises the store obtained by the commit helper. The combined count reflects the final passing reruns. Complete repository CI remains a release gate.

## What was exercised

The campaign rehearsal in tests/test_four_phase_integration.py runs the real FastAPI routers, sessions, API keys, tenant ledger, brand lookup and device protocol together. One account promotes a design, reads a product, prepares a site, queues a browser check, drafts a social post and inspects a governed publication. It pairs two devices, verifies the draft in a signed pad task and withdraws a completed voice result while the pad and browser remain active. Changing the policy then invalidates the pending publication without consuming units. It never schedules a real post. Simulated inputs cover public pages, Places, speech and the engineering artifact. Separate tests exercise real Chromium and Convex functions in local harnesses.

| Phase | Tool | Checks and boundaries |
| --- | --- | --- |
| 1 | 01 Registry | REST contracts, scope filtering, key revocation, direct and MCP write controls |
| 1 | 04 Agent rules | Role and brand checks, policy restore, revision conflicts, stale approval rejection |
| 1 | 10 Structured extraction | Approved origin, robots, path limits, duplicate records, provenance, withdrawal mid-read |
| 1 | 13 Controlled autonomy | Owner confirmation, daily budget races, freeze, idempotency, uncertain dispatch reconciliation |
| 2 | 03 Official documentation | Fixed source URLs, local query, anchored results, freshness, shared fallback deadline |
| 2 | 05 Design system | Contrast, overflow, version promotion, restore, tenant-specific rendering and site theme |
| 2 | 06 Code explanation | Admin and repository ACL, generated Python symbol graph, line links, freshness and missing artifact |
| 2 | 07 Marketing library | 32 draft types over two tenants, approved product facts, disclaimers, review binding |
| 2 | 11 Assistant | Read steps, last-step action preview, policy and memory invalidation, no implicit publication |
| 3 | 02 Browser automation | Static layout checks at 390 and 1440 px, worker lease, cancellation, redaction and origin revocation |
| 3 | 09 Website rebuild | Authorized public text, sanitization, version checks, reset, owner review and export |
| 3 | 12 Places | Mocked search and lookup, field masks, attribution, provider errors, quota and no persistence of results |
| 4 | 08 Private speech | Verified Twin fixture, encrypted reference, signed delivery, simulated WAV, withdrawal, expiry, no hosted fallback |
| 4 | 14 Desktop companion | Private pad only, foreground approval, blur, emergency stop, undo, expiry, revocation and role loss |

## Corrections in this review

- Product export checks account activity, authorized origin between reads, rollout state and current brand URL before returning results.
- Workspace responses request private, no-store handling. Documentation aliases share one six-second budget.
- Browser workers recheck actor and origin after page retrieval and during polling. An explicit active boolean is required. Lease deadlines are checked at the ledger write. Cancellation can still win while the worker is reading.
- Rebuilds re-evaluate owner eligibility and current two-person policy before showing approval or allowing download. Updates cannot commit past expiry.
- Places discards late results and checks entitlement and rollout again after reading the provider response.
- A device check revalidates the task requester independently of the pairing owner, then checks the session revision and expiry atomically. Retention advances a bounded cursor so later tenants receive cleanup. Revocation after the last remote check cannot recall a local action already performed.

## Reproduce on a clean checkout

Use the repository CI Python dependencies, FFmpeg and Playwright Chromium. Run the following in Bash from the repository root with synthetic accounts and no production credentials. The review ran these targeted groups separately with outbound provider access blocked. The Studio server and image storage tests need loopback. npm runners build throwaway test harnesses.

~~~bash
python -m pytest -q tests/test_{tool_control,intelligence_workspace,webtools,private_tools,agency_api,route_authorization,ops_gdpr,auth,gallery,tts_house,twin_studio,studio_assets,studio_extensions,integration_agency_publish,extractor_heuristics,extractor_langs,extractor_spa,phase2}.py tests/e2e/test_{private_tools_ui,tool_control_ui,webtools_browser,workspace_ui}.py tests/test_intel_export.py tests/test_intelligence_routes.py tests/test_intelligence_studio_ext.py tests/test_intel_api.py tests/test_twin_studio_ext.py tests/test_agency_team.py tests/test_agency_review.py tests/test_image_storage.py tests/test_{brand_memory,crypto,jobs,p0_store_fail_closed,records_store,tenant_records_migration,ops_ratelimit,ops_csp,netguard,netguard_pinning,csp_pages,director_design}.py tests/test_{isolation,media_isolation,security_cross_tenant,entitlements,entitlements_trial,no_env_names_for_tenants,p0_billing_gates,p0_tenant_publishing}.py tests/test_four_phase_integration.py
python -m pytest -q tests/e2e/test_{studio_flow,studio_boot,smoke_390,csp_console}.py
bash tests/worker/run.sh
bash tests/convex/run.sh
bash scripts/convex_typecheck.sh
ruff check --select F,E9 --ignore F401,F841 adpilot tests scripts deploy/private deploy/browser
python scripts/check_lock.py
python scripts/check_js.py
~~~

## Release checks still required

1. Run the complete repository CI workflow for the final commit, including the approved index generation step. Verify the resulting deployed index points to the exact candidate revision. A local symbol graph uses a fixture revision.
2. Stage the Convex mutation first, then the matching API, Studio and Cloudflare Worker. Use two synthetic tenants and independent reviewers. Verify environment propagation, live role removal, concurrent reservations, a freeze during queued work, audit events and deletion. Check maintenance actually runs after disabling a tenant. Keep an empty private-tools tenant entry until cleanup finishes. Maintenance rotates bounded batches using a platform offset. Allow a full cycle over all configured tenants and check for cursor or cleanup warnings.
3. Exercise official documentation retrieval, Places attribution and quota errors, and robots handling against a controlled authorized site. Validate an approved export without publishing. Test the dedicated Docker browser on the target host with the sandbox enabled.
4. Build the private image with a reviewed model revision. Run the synthetic smoke check and verify pronunciation, disclosure, latency, memory, offline operation and interruption. Repeat with a consented staging Twin. Enrollment may use hosted transcription. Verify withdrawal during generation, denied replay and removal of stored output.
5. On each supported desktop OS verify real foreground behavior, window switching, closing, undo and stop. Record OS, browser and worker versions. Exercise a dropped connection and confirm no duplicate local insertion.
6. Measure queue latency, error rate and cost at expected tenant concurrency. Rehearse rollback and verify data retention against the deployment's requirements. No live infrastructure, performance certification or independent compliance assessment is implied by these tests.

## Rollback

Freeze governed writes first. Revoke active devices and consent, cancel worker leases, remove web-tool access and disable the workspace services. Drain expired data and reconcile uncertain dispatches before removing configuration. Keep existing encryption keys available. Never reverse an external action by retrying it.

See [governance](tool-governance.md), [workspace](intelligence.md), [web tools](web-tools.md) and [private tools](private-tools.md) for staging settings and smoke commands.

## Candidate verification after the original audit

Use the tests and Phase 4 runtime checks workflows for the exact proposed commit. The latter runs on Phase 4 branch pushes with read-only repository permissions and no application secrets. It tests headed Chromium on Windows and macOS, the isolated browser container with the pinned Playwright profile, public documentation lookup, and CPU voice synthesis with a pinned model and synthetic Flite recording. The speech test checks waveform duration, format and signal. Listening for intelligibility and disclosure remains a separate staging check.

Run python -m pytest -q -s tests/test_studio_concurrency.py for the local concurrency rehearsal. It reports response times for six reads across 1, 8 and 16 concurrent clients, then races 32 confirmations for one budgeted operation. Exactly one downstream invocation and one debit are required. The dispatch is simulated. Never extrapolate this timing to deployed infrastructure.

The staging Worker now requires isolated settings as described in deploy/cloudflare/README.md. Use a disposable tenant and a separate Convex deployment. Never use live billing, ad accounts, customer media or production backups for this rehearsal. Verify the approved API and worker revisions, consent withdrawal, actual cleanup, quota behavior and rollback before enabling a pilot.
