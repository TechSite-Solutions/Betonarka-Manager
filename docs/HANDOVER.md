# Autonomous continuation / Start here

Repository TechSite-Solutions/Betonarka-Manager, branch feature/erp-foundation, draft PR #2. Public synthetic-only repository; main and gh-pages frozen. Product Betonarka-Manager, ZEMAN external read-only integration target. Current checkpoint 2026-12-03.

## Read order
1. [Agent rules](../AGENTS.md)
2. [Project status](PROJECT_STATUS.md)
3. [Requirements](REQUIREMENTS.md) and [Decisions](DECISIONS.md)
4. [Roadmap](ROADMAP.md), [I-01 design](I-01-DESIGN.md), [implementation checkpoint](I-01A-IMPLEMENTATION.md)
5. [Testing](TESTING.md), [architecture](ERP-ARCHITECTURE.md), [development log](ERP-DEVELOPMENT.md)
6. [Database](DATABASE.md), [API](API.md), [deployment boundaries](PRIVATE_DEPLOYMENT.md), [demo](GITHUB_PAGES_DEMO.md)

## First unfinished task


## 2026-12-03 — O-01E.3c browser locator correction; acceptance pending
At `ed930537384ed108abc885f1f44cc75dc2879b6b`, [run 47107061161](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47107061161), browser job 144255563881 executed login, JSON local preview, the no-raw-ID/unrelated-row outgoing-request assertion and the initial eight-table zero-count PostgreSQL assertion successfully, then timed out selecting the plant using get_by_label("Betonárna", exact=True). Native backend and frontend jobs reported success; Compose and companion run were still executing at observation. The actual React label contains nested select/options; exact label matching is a suspected locator issue, not a confirmed application defect. Changed the test to use explicit parent XPath and scoped, unique comboboxes inside the inspected mapping/source/cancellation sections, with explicit visibility and selected-value assertions. Added synthetic stage markers for diagnosis. No application/UI logic change, no bypass of authorization/CSRF or DB checks. Exact new-code CI and remaining matrix coverage required; O-01E.3c remains blocked. No merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — O-01E.3c browser/ORM isolation correction; acceptance pending
At `dd4769d00250f4d0dc4ce0f9b79e822bda884dae`, [run 47106534790](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47106534790) and [run 47106528852](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47106528852) passed backend, frontend and isolated Compose; run 47106534790 logs native 161/161 (37.780s), isolated 161/161 (33.975s), six parser tests per build and isolated exits 0/0. Previous esbuild ETXTBSY did not recur. Browser jobs 144253731255 and 144253709791 started the live server and executed the test through real login and local JSON preview; both failed at the first DB count with Django SynchronousOnlyOperation because Playwright sync API uses an event loop in its thread. Moved all in-browser ORM reads into a separate synchronous worker thread with explicit connection cleanup, returning only scalar/tuple results. No async-safety bypass, no weakened DB assertions, no changes to application settings/business logic. Exact new-code CI and remaining matrix coverage required; O-01E.3c not accepted. No merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — O-01E.3c live-server startup correction; browser gate pending
At `a636c9a7134a1fd5f51d6df58ac8ef557f16294a`, Playwright installation and Chromium setup succeeded. Both [run 47104805677](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47104805677) (browser job 144247649689) and [run 47104795696](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47104795696) (browser job 144247613513) failed before the test body: Django LiveServerTestCase static/media WSGI handler called str.startswith with a bytes prefix because the URL setting was unset. Vite started, but proxied health requests returned server errors; zero browser tests executed. Added explicit distinct test-only STATIC_URL and MEDIA_URL overrides, not global runtime configuration. This addresses the observed startup error; exact new-code execution remains required. Native backend/frontend jobs passed both runs. Isolated Compose passed companion run 47104795696 (161 backend tests in 24.524s, six parser tests, exits 0/0); run 47104805677 isolated backend succeeded but npm esbuild binary validation failed with ETXTBSY (job 144247649767), frontend exit 1, cleanup succeeded. Treat as a separate observed intermittent failure, not a proven application defect or guaranteed transient; no speculative retries or weakened checks. Recheck both isolated and browser jobs at new SHA; investigate if ETXTBSY recurs. No business logic changes, no gate promotion, no merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — O-01E.3c dependency correction; browser gate pending
At `4afdea87222832905815105fde6ed2dc0e6a8f4f`, [run 47095995214](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47095995214) failed only in the browser job: pip reported no distribution for the incorrectly pinned Python package playwright==1.51.1 (job 144216978305). The browser test did not execute. Backend 161/161 (38.331s), isolated backend 161/161 (24.708s), frontend 6/6 in both environments, migrations and Compose jobs successful; isolated exits 0/0. Companion run 47095988867 also failed. Corrected the CI-only pin to playwright==1.65.3, a version explicitly listed as available by the failing pip log. This is a dependency-selection decision, not evidence that installation or browser execution succeeded. No application changes or new scenario coverage. Run the exact new SHA and inspect the browser job; O-01E.3c stays blocked until actual acceptance evidence, and additional matrix scenarios remain pending. No merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — O-01E.3c browser harness implemented, evidence pending
Baseline `f3d54aa2f1eaf7dc05cf55d84d4ff2d5e759c4fb`: [run 47092532098](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47092532098) and 47092521904 both report success. Added a separate GitHub Actions Chromium job, explicit Django LiveServerTestCase with real PostgreSQL, Vite loopback-only test configuration, actual login/CSRF, synthetic backup, source registration, reviewed preview, lost response after server commit, identical retry, normal cancellation and duplicate rejection. DB counts assert no stock movement, production job, material reservation or trip. The test is a first bounded slice covering parts of B01/B02/B07/B09/B10/B12/B14; it does not cover all matrix rows. No observed browser execution at this checkpoint, no gate promotion. Run exact new-code CI and inspect browser log; fix failures before adding more scenarios. No application behavior changes, no production data, no merge/deploy. Playwright is a CI-only pinned dependency; ordinary frontend/backend dependencies and runtime remain unchanged.



## 2026-12-03 — O-01E.3c continuation checkpoint
Exact inspected HEAD `e617bdf4abb95c61fa19400a8034626eb0ed468f`: [run 46984226189](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46984226189) completed successfully, all backend/frontend/Compose steps successful. Native backend 161/161 in 41.615s (job 143833406429); isolated backend 161/161 in 45.822s (job 143833406362), six parser tests per build, TypeScript/Vite, migrations/drift, Compose checks and cleanup; isolated exits 0/0. Companion run 46984214670 reports success. This is actual log evidence at the inspected SHA, not browser acceptance.
[O-01E.3c browser matrix and correction proposal](O-01E3C-ACCEPTANCE-DESIGN.md) prepared from inspected source. All B01–B14 PENDING; browser runtime not available in this session, no browser execution, no application changes, no new business phase. Correction/reconciliation policy proposed only, not approved. First unfinished gate remains O-01E.3c. No merge/deploy; preserve main and gh-pages.

### Previous evidence (retained)
O-01E.3b automated gate VERIFIED at `d290b538dc11a8ce1e451f0473e6220d4f66dfb4`: [run 46983655911](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46983655911), all jobs/steps successful. Native backend 161/161 in 51.452s (job 143831345618), isolated backend 161/161 in 34.472s (job 143831345053); all four new registry/provenance regression methods and both real PostgreSQL concurrency tests passed in both environments. Six of six parser tests per build, TypeScript/Vite (native frontend job 143831345477), Django check/migrate/drift, both Compose checks and isolated cleanup passed; isolated exits 0/0.

First unfinished task: O-01E.3c synthetic browser acceptance for registration/adoption, source selection, transfer, interrupted-response retry and cancellation, plus explicit design of source correction/reconciliation. Browser acceptance is not yet observed. No bulk import, source correction or deployment is authorized by the automated gate.

O-01E.3a automated gate observed at `20d82d3f15c042f6915618f3c5a1ae35b972a323`: [run 46981392890](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46981392890), all three jobs/steps successful. Native backend 155/155 in 47.927s (job 143823130100), isolated backend 155/155 in 43.934s (job 143823130674), six parser tests in each frontend build (native frontend job 143823130615); check, migrate, drift, both Compose configurations and isolated cleanup passed; isolated exits 0/0. PR run 46981407895 also reports success.

O-01E.3b adds an immutable organization-wide source registry, separate `orders.legacy_sources.manage` grant (all-plant membership), normalized unique label, server-issued namespace for new sources and explicit adoption of namespaces already present in immutable origins. Registration is atomic with a redacted audit and same-author exact request replay. New draft previews/saves require a registered source; an exact replay of an already saved older request remains available. Czech source selection replaces free UUID entry. Order detail exposes scoped provenance and preserves it through normal authorized cancellation; cancellation never releases source identity.

Documentation-only evidence checkpoint after the tested source: Git comparison against d290b538dc11a8ce1e451f0473e6220d4f66dfb4 found changes only under docs/. Backend, frontend, migrations, tests, dependencies, scripts, workflows and both Compose files are identical (`git diff --exit-code d290b538dc11a8ce1e451f0473e6220d4f66dfb4 -- backend frontend scripts .github docker-compose.ci.yml docker-compose.erp.yml` returned 0). Application evidence belongs to d290b53 and applies unchanged to this documentation checkpoint; this is not a claim that a newer documentation SHA was executed.

Read [O-01E.3b implementation](O-01E3B-IMPLEMENTATION.md).

Registration is a human identity attestation, not proof of authenticity. Different labels/registered namespaces, changed row IDs and semantic aliases can still evade deduplication. No source rename/delete/merge/deactivation, automatic batch undo, historical fulfillment, full service import, inventory or financial posting. Prior origins are never rewritten or auto-certified. Browser acceptance and Windows helper issue #3 remain pending; general concurrency/load and production acceptance are separate from the two new PostgreSQL concurrency regressions. Main/gh-pages remain frozen; no merge or deployment.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
