# Autonomous continuation / Start here

Repository TechSite-Solutions/Betonarka-Manager, branch feature/erp-foundation, draft PR #2. Public synthetic-only repository; main and gh-pages frozen. Product Betonarka-Manager, ZEMAN external read-only integration target. Current checkpoint 2026-12-02.

## Read order
1. [Agent rules](../AGENTS.md)
2. [Project status](PROJECT_STATUS.md)
3. [Requirements](REQUIREMENTS.md) and [Decisions](DECISIONS.md)
4. [Roadmap](ROADMAP.md), [I-01 design](I-01-DESIGN.md), [implementation checkpoint](I-01A-IMPLEMENTATION.md)
5. [Testing](TESTING.md), [architecture](ERP-ARCHITECTURE.md), [development log](ERP-DEVELOPMENT.md)
6. [Database](DATABASE.md), [API](API.md), [deployment boundaries](PRIVATE_DEPLOYMENT.md), [demo](GITHUB_PAGES_DEMO.md)

## First unfinished task
O-01C.2-print automated gate verified at 47537675431ea7fe4841f2187dca85445c653d0a: [run 46973667394](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46973667394), all three jobs/steps success; backend 147/147 in 46.318s (job 143795068552), isolated 147/147 in 42.374s (job 143795068230), both print-plan tests passed twice, Django check/migrate/drift, both frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46973681032 was in progress when queried; backend/frontend success. Manual print/PDF pagination, Windows helper and browser/concurrency acceptance remain open.

O-01D.1-preferences implemented in source only: authenticated own-user, organization-scoped server persistence of calendar mode, status filter and optional last selected accessible plant. Strict allowlist of exactly four input fields (including version), no caller-selected user or organization in body, orders.view + enabled orders/dispatch, plant access on save and revalidation on read; revoked plant returned as null, never grants access. Missing preference returns week/active/null/version 0 without creation. Explicit save, optimistic version check under organization lock, unique organization/user and DB enum/version constraints; no-op save preserves version. Czech save/load controls, restored defaults on opening, current date not historic date, fallback to available plant, reload on stale error by explicit user action. No order content, prices, quantity, approval, contacts, note text, or permission mutation; no critical audit events for private UI defaults. Additive orders migration 0004_planner_preference, two regression methods. Expected 149 tests, not observed.

This first slice saves display settings only, not product/customer-specific order or pricing prefill. Explicit reviewed prefill with current catalog/terms and order validation remains O-01D.2; safe legacy import remains pending. Browser session switching, actual simultaneous edits, preferences after permission changes and print pagination require acceptance. I-01/I-02 settlement/posting and I-03 actual allocation/full cost or profit remain policy-blocked. No real data, merge/deploy. Preserve main and gh-pages.

Read [O-01D.1 implementation](O-01D1-IMPLEMENTATION.md). Inspect actual HEAD and run exact current-code validation before further implementation. Expected 149 tests, not observed. After green gate, continue O-01D.2 explicit safe prefill or safe legacy import design. Windows helper issue #3 remains open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
