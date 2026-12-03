# Development change history

2026-12-02 — Phase 4K.3 validation hardening (including explicit depth 32 and standalone parser 15/15): reject malformed/nonrepresentable JSON before shared mutation handlers, synthetic regression cases; CI checks both Compose configurations and executes isolated backend/frontend jobs. Newer intermediate 4J CI evidence recorded. V-4K still blocked pending exact-head execution.

2026-12-02 — autonomous documentation baseline: independent requirements, decisions, status, roadmap, handover, test evidence, database/API source indices and updated legacy/deployment entry points. No application behavior change. Source baseline 751b3702a6232c261f451d36684e75fcb750d99e; exact-head CI still unconfirmed.

2026-12-02 — Phase 4K.2: single-rounding Decimal receipt fix, normalized Unicode length and malformed storage-kind rejection, regression tests, independent local backend/frontend validation attempts. See ERP-DEVELOPMENT for detailed history and gates.
2026-12-02 — Phase 4K: isolated Compose and Windows validation fallback; stricter batch void eligibility.
2026-12-02 — Phase 4H–4J: valuation, actual material cost report, conservative batch void; not confirmed by current CI.
2026-12-02 — Phase 4G: last observed green run 46916663844.
Earlier Phase 0–4G: see [ERP-DEVELOPMENT.md](ERP-DEVELOPMENT.md) and Git history. Do not invent version releases; no production release.

2026-12-02 — V-4K validation recovery: reviewed raw CI logs, confirmed 109 older backend tests OK, ran 20 isolated parser scenarios, opened issue #3 and hardened Windows validation provenance (clean checkout/SHA). No gate promotion or new business feature.

2026-12-02 — confirmed green 4K.2 run 46934534147 (109 backend tests), repeated 20/20 standalone parser scenarios, reconciled current status and prepared proposed I-01 design. Documentation only; V-4K remains blocked, no business code added.

2026-12-02 — confirmed green 4K.3 CI run 46940674828 (110 tests twice, both frontend builds and isolated Compose cleanup). Verified canCorrect prop contract in current code. Documentation-only evidence update; strict exact-head gate still pending.

2026-12-02 — I-01A backend and Czech UI source implementation; conservative pre-confirmation scope, explicit grant, reservation release, no stock/cost rewrite, regression tests. Full new-code CI pending; no merge/deployment.

2026-12-02 — I-01A static review: guard closure-form navigation, display order/job identifiers, clear form on permission loss; add three synthetic closure regression methods. Latest prior full CI 46941587859 confirmed. New code unverified; no scope expansion.

2026-12-02 — I-01A validation audit: 10006/10006 isolated reservation arithmetic cases passed; opened issue #4, no application changes and no promotion pending full CI.

2026-12-02 — I-01A verified 115 tests twice (run 46949859559); I-01B.1 evidence-only concrete waste observation and Czech form added, exact new-code validation pending.

2026-12-02 — I-01B.1 verified 117 tests twice, run 46951516179; I-01B.2a evidence-only raw material loss registry and Czech UI, exact new-code validation pending.

2026-12-02 — I-01B.2a workflow 46953542091 observed in progress, frontend job successful; read-only raw loss reconciliation design prepared. No new executable code or gate promotion.

2026-12-02 — I-01B.2a green 119 tests twice; implemented read-only raw loss ledger review, two regression methods, no stock posting. Exact new-code CI pending.

2026-12-02 — 121/121 twice verified for raw-loss ledger review; I-01C.1 measured return observation added with Czech UI, permission, additive migration and two new tests pending.

2026-12-02 — I-01C.1 full CI 123/123 twice; added read-only plant-wide return reconciliation queue and duplicate-source regression coverage. New-code CI pending.

2026-12-02 — I-01C.2-read full CI 125/125 twice; I-02A-read purchase receipt review with scoped pooled valuation and later movement timelines, two tests pending.

2026-12-02 — I-02A-read full CI 127/127 twice; added immutable pending purchase correction evidence, dedicated permission, Czech UI, migration and two regression methods. Exact new-code CI pending.

2026-12-02 — I-02B.1 full CI 129/129 twice; added separate direct non-material order cost evidence registry, permissions, Czech UI and two regression methods. Exact new-code CI pending.

2026-12-02 — I-03A full CI 131/131 twice; added coherent order cost coverage review, Czech overview and two regression methods. Exact new-code CI pending.

## I-03B-read regression correction — 2026-12-02
I-03B-read CI failure observed at 61dc7b597dbeb8d74e32638cdd243f9ea7fa0e4b: [run 46963447811](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46963447811), backend job 143757635671, 133 tests in 25.090s, 1 failure, exit 1. Frontend, Django check/migrate/drift succeeded; isolated job and second run were still in progress at query time. Failure in test_cost_review_requires_both_grants_and_withholds_total_even_with_all_categories: counts (6,8,5,46) vs (6,8,5,43); all other assertions in that test reached the final check. Source review confirms add_member emits membership.created; three test readers were created after the audit baseline. Fixed test setup to create all three readers before taking baseline; retain final no-mutation assertion and assert counts after each authorized/denied GET. No application, schema or UI change, no weakened audit check. Corrected test not executed here; exact new SHA full CI required.
Next: verify corrected I-03B-read full backend 133 tests, migration checks, frontend and isolated Compose/cleanup on exact HEAD. I-03C remains planned; no new allocation or posting while CI is red. Shared-cost policy, nonoverlap and completeness approval, I-01/I-02 settlement, Windows helper #3, browser/concurrency acceptance remain open. No real data, merge/deploy. Preserve main and gh-pages.

2026-12-02 — I-03B corrected full CI 133/133 twice; added hypothetical planned-volume allocation preview, exact-cent conservation, Czech UI and two regression methods. Exact new-code CI pending.

2026-12-02 — I-03C.1 full CI 135/135 twice; added pending shared expense evidence by plant/period, bidirectional direct/shared duplicate guard, Czech UI, migration and two regression methods. Exact new-code CI pending.

2026-12-02 — I-03C.2 full CI 137/137 twice; began independent O-01 planner parity with versioned weekly notes/tasks, three priorities, scoped permissions and history; migration and two tests pending exact new-code CI.

2026-12-02 — O-01A full CI 139/139 twice; O-01B-delivery adds order-local address/contact correction, dedicated grant, CRM source fingerprint, guarded audit and four regression methods. Exact new-code CI pending.

2026-12-02 — O-01B full CI 143/143 in both environments; O-01C.1 adds day/week/month calendar navigation, daily detail and compact monthly summary, legacy compatibility and two regression methods. Exact new-code CI pending.

2026-12-02 — O-01C.1 full CI 145/145 in both environments; O-01C.2 adds authenticated isolated HTML print view for day/week/month, redacted projection, escaped text, A4 styles and two regression methods. Exact new-code CI pending.

2026-12-02 — O-01C.2 CI 147/147 in both environments; O-01D.1 adds private server-side calendar preferences, current access revalidation, version check, migration and two regression methods. Exact new-code CI pending.

2026-12-02 — O-01D.1 CI 149/149 in both environments; O-01D.2 adds current customer/product suggestions and fresh calculation workflow with explicit quantities, Czech UI and two regression methods. Exact new-code CI pending.

## O-01D.2 repeat regression correction — 2026-12-02
O-01D.2-repeat CI failure observed at 85b200a0c717ca43b147f87a049498d2457f3a25: [run 46976323435](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46976323435), backend job 143804702444: 151 tests in 34.881s, one error; isolated job 143804701989: 151 tests in 31.733s, one error, exits 1/0. Frontend succeeded, both full workflows failed. The sole error is test_repeat_suggestions_scope_permissions_and_read_only at add_member: organization-wide CRM/catalog/pricing grants cannot be assigned to a plant-restricted membership (validate_plant_scope). Corrected fixture to explicitly assert rejection of this invalid combination, then create a legitimate all-plant pricing/order editor. Plant-restricted staff lacking calculation access is denied both sources, legitimate editor can access both authorized plants, nonexistent order and foreign organization are denied, existing read-only counts, POST denial, module and authentication checks retained. No permission registry or production code change; no authorization relaxation. Corrected suite not executed here; exact new SHA full CI required.
Next: exact latest executable SHA full CI, expected 151 tests, no new feature until green. O-01E safe legacy import preview/deduplication next; no unreviewed migration or import posting. Browser repeat flow and session concurrency acceptance, Windows helper issue #3, print acceptance and policy-blocked cost/settlement remain open. No real data, merge/deploy. Preserve main and gh-pages.

2026-12-02 — O-01D.2 corrected full CI 151/151 twice; O-01E.1 adds browser-local v3 backup inspection and six Node parser tests to frontend build, no import writes. Exact new-code CI pending.

2026-12-02 — O-01E.1 CI 151/151 backend and six parser tests per build in both environments; O-01E.2 adds manual scoped row mapping/current concrete price and exact-time candidate comparison, Czech UI and two backend regression methods. Exact new-code CI pending.

## O-01E.2 regression correction — 2026-12-02
O-01E.2-mapping-review exact-head CI failed at b9c77ee500ea3354cc1a2072dddbd2f719819973: [run 46979742153](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46979742153), backend job 143817138791: 153 tests, 1 error, 36.367s; isolated job 143817138814: 153 tests, 1 error, 43.292s, backend exit 1 / frontend exit 0. Native frontend job 143817138526 success. Both backend logs identify test_legacy_mapping_review_validates_scope_and_rejects_writes failing in add_member/validate_plant_scope before exercising the reviewed endpoint; the fixture combined organization-wide CRM/catalog/pricing grants with a restricted plant scope. Second run 46979752951 also reports failure. The first mapping test passed; this is a fixture error, not evidence that every endpoint assertion passes. Corrected test explicitly rejects invalid grant combination, uses a legitimate all-plant editor, checks both authorized plants, foreign/nonexistent plant rejection, denied reader/plant-only staff, foreign organization, anonymous and disabled pricing. Retained no-write assertion and other validation checks. No change to production authorization, application, frontend, or schema. Corrected test not yet executed.
Next: exact corrected HEAD full CI, expected 153 backend tests and six parser tests per build. Do not start O-01E.3 until green. Last fully verified executable checkpoint 4152e2579a888556643c1632f545bb05785a5134 (151 backend tests and 6 parser tests per build). No actual import; durable source identity and draft-only staging remain planned. Windows helper issue #3, manual browser and concurrent-session acceptance open. Preserve main and gh-pages; no merge/deploy.

2026-12-02 — corrected O-01E.2 CI 153/153 and six parser tests per build in both environments; O-01E.3a adds explicit single concrete-only draft transfer, immutable origin, atomic save and deduplication, dedicated grant, Czech UI, migration and two backend regression methods. Exact new-code CI pending.

## 2026-12-02 — O-01E.3b (automated verified)
O-01E.3b adds an immutable organization-wide source registry, separate `orders.legacy_sources.manage` grant (all-plant membership), normalized unique label, server-issued namespace for new sources and explicit adoption of namespaces already present in immutable origins. Registration is atomic with a redacted audit and same-author exact request replay. New draft previews/saves require a registered source; an exact replay of an already saved older request remains available. Czech source selection replaces free UUID entry. Order detail exposes scoped provenance and preserves it through normal authorized cancellation; cancellation never releases source identity.

O-01E.3b automated gate VERIFIED at `d290b538dc11a8ce1e451f0473e6220d4f66dfb4`: [run 46983655911](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46983655911), all jobs/steps successful. Native backend 161/161 in 51.452s (job 143831345618), isolated backend 161/161 in 34.472s (job 143831345053); all four new registry/provenance regression methods and both real PostgreSQL concurrency tests passed in both environments. Six of six parser tests per build, TypeScript/Vite (native frontend job 143831345477), Django check/migrate/drift, both Compose checks and isolated cleanup passed; isolated exits 0/0.

First unfinished task: O-01E.3c synthetic browser acceptance for registration/adoption, source selection, transfer, interrupted-response retry and cancellation, plus explicit design of source correction/reconciliation. Browser acceptance is not yet observed. No bulk import, source correction or deployment is authorized by the automated gate.


## 2026-12-03 — O-01E.3c continuation checkpoint
Exact inspected HEAD `e617bdf4abb95c61fa19400a8034626eb0ed468f`: [run 46984226189](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46984226189) completed successfully, all backend/frontend/Compose steps successful. Native backend 161/161 in 41.615s (job 143833406429); isolated backend 161/161 in 45.822s (job 143833406362), six parser tests per build, TypeScript/Vite, migrations/drift, Compose checks and cleanup; isolated exits 0/0. Companion run 46984214670 reports success. This is actual log evidence at the inspected SHA, not browser acceptance.
[O-01E.3c browser matrix and correction proposal](O-01E3C-ACCEPTANCE-DESIGN.md) prepared from inspected source. All B01–B14 PENDING; browser runtime not available in this session, no browser execution, no application changes, no new business phase. Correction/reconciliation policy proposed only, not approved. First unfinished gate remains O-01E.3c. No merge/deploy; preserve main and gh-pages.


## 2026-12-03 — O-01E.3c browser harness implemented, evidence pending
Baseline `f3d54aa2f1eaf7dc05cf55d84d4ff2d5e759c4fb`: [run 47092532098](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47092532098) and 47092521904 both report success. Added a separate GitHub Actions Chromium job, explicit Django LiveServerTestCase with real PostgreSQL, Vite loopback-only test configuration, actual login/CSRF, synthetic backup, source registration, reviewed preview, lost response after server commit, identical retry, normal cancellation and duplicate rejection. DB counts assert no stock movement, production job, material reservation or trip. The test is a first bounded slice covering parts of B01/B02/B07/B09/B10/B12/B14; it does not cover all matrix rows. No observed browser execution at this checkpoint, no gate promotion. Run exact new-code CI and inspect browser log; fix failures before adding more scenarios. No application behavior changes, no production data, no merge/deploy. Playwright is a CI-only pinned dependency; ordinary frontend/backend dependencies and runtime remain unchanged.


## 2026-12-03 — O-01E.3c dependency correction; browser gate pending
At `4afdea87222832905815105fde6ed2dc0e6a8f4f`, [run 47095995214](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47095995214) failed only in the browser job: pip reported no distribution for the incorrectly pinned Python package playwright==1.51.1 (job 144216978305). The browser test did not execute. Backend 161/161 (38.331s), isolated backend 161/161 (24.708s), frontend 6/6 in both environments, migrations and Compose jobs successful; isolated exits 0/0. Companion run 47095988867 also failed. Corrected the CI-only pin to playwright==1.65.3, a version explicitly listed as available by the failing pip log. This is a dependency-selection decision, not evidence that installation or browser execution succeeded. No application changes or new scenario coverage. Run the exact new SHA and inspect the browser job; O-01E.3c stays blocked until actual acceptance evidence, and additional matrix scenarios remain pending. No merge/deploy. Preserve main and gh-pages.


## 2026-12-03 — O-01E.3c live-server startup correction; browser gate pending
At `a636c9a7134a1fd5f51d6df58ac8ef557f16294a`, Playwright installation and Chromium setup succeeded. Both [run 47104805677](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47104805677) (browser job 144247649689) and [run 47104795696](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47104795696) (browser job 144247613513) failed before the test body: Django LiveServerTestCase static/media WSGI handler called str.startswith with a bytes prefix because the URL setting was unset. Vite started, but proxied health requests returned server errors; zero browser tests executed. Added explicit distinct test-only STATIC_URL and MEDIA_URL overrides, not global runtime configuration. This addresses the observed startup error; exact new-code execution remains required. Native backend/frontend jobs passed both runs. Isolated Compose passed companion run 47104795696 (161 backend tests in 24.524s, six parser tests, exits 0/0); run 47104805677 isolated backend succeeded but npm esbuild binary validation failed with ETXTBSY (job 144247649767), frontend exit 1, cleanup succeeded. Treat as a separate observed intermittent failure, not a proven application defect or guaranteed transient; no speculative retries or weakened checks. Recheck both isolated and browser jobs at new SHA; investigate if ETXTBSY recurs. No business logic changes, no gate promotion, no merge/deploy. Preserve main and gh-pages.


## 2026-12-03 — O-01E.3c browser/ORM isolation correction; acceptance pending
At `dd4769d00250f4d0dc4ce0f9b79e822bda884dae`, [run 47106534790](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47106534790) and [run 47106528852](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47106528852) passed backend, frontend and isolated Compose; run 47106534790 logs native 161/161 (37.780s), isolated 161/161 (33.975s), six parser tests per build and isolated exits 0/0. Previous esbuild ETXTBSY did not recur. Browser jobs 144253731255 and 144253709791 started the live server and executed the test through real login and local JSON preview; both failed at the first DB count with Django SynchronousOnlyOperation because Playwright sync API uses an event loop in its thread. Moved all in-browser ORM reads into a separate synchronous worker thread with explicit connection cleanup, returning only scalar/tuple results. No async-safety bypass, no weakened DB assertions, no changes to application settings/business logic. Exact new-code CI and remaining matrix coverage required; O-01E.3c not accepted. No merge/deploy. Preserve main and gh-pages.


## 2026-12-03 — O-01E.3c browser locator correction; acceptance pending
At `ed930537384ed108abc885f1f44cc75dc2879b6b`, [run 47107061161](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47107061161), browser job 144255563881 executed login, JSON local preview, the no-raw-ID/unrelated-row outgoing-request assertion and the initial eight-table zero-count PostgreSQL assertion successfully, then timed out selecting the plant using get_by_label("Betonárna", exact=True). Native backend and frontend jobs reported success; Compose and companion run were still executing at observation. The actual React label contains nested select/options; exact label matching is a suspected locator issue, not a confirmed application defect. Changed the test to use explicit parent XPath and scoped, unique comboboxes inside the inspected mapping/source/cancellation sections, with explicit visibility and selected-value assertions. Added synthetic stage markers for diagnosis. No application/UI logic change, no bypass of authorization/CSRF or DB checks. Exact new-code CI and remaining matrix coverage required; O-01E.3c remains blocked. No merge/deploy. Preserve main and gh-pages.


## 2026-12-03 — first browser acceptance slice VERIFIED; next slice implemented
Exact SHA `6949321c5865098a5fd100dbe6fecde824da530a`: [run 47107444294](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47107444294) and [run 47107455630](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47107455630) both completed SUCCESS in all four jobs. Native 161/161 backend in 40.216s (job 144256889325), isolated 161/161 in 34.443s (job 144256889196), six parser tests per build, migrations/drift, TypeScript/Vite, Compose and cleanup; isolated exits 0/0. Chromium LiveServerTestCase on PostgreSQL 1/1 in 5.333s (job 144256889020) and 1/1 in 7.017s (job 144256927761), with observed stage markers B01, B02, B07, B09/B10 and B12/B14. Verified actual login, local JSON preview and outgoing-request privacy checks, initial DB counts, mapping, source registration and audit, preview/hash and no-write counts, committed draft with deliberately lost response, same-request 200 replay, normal cancellation, retained origin and duplicate rejection, operational counts unchanged. These markers establish the assertions in the first test only, not every requirement of the 14-row matrix (e.g. double-click, distinct backup, pagination, role denial, adoption, stale price and recovery across reload remain pending in browser). Added a second browser test for B03 registration lost-response/replay, altered payload and normalized label rejection, and B05 source switch/refresh invalidation (pagination still pending). This new test is implemented, not yet executed. First unfinished gate remains O-01E.3c; run exact new SHA and extend remaining matrix only after green. No application changes, no merge/deploy. Preserve main and gh-pages.
