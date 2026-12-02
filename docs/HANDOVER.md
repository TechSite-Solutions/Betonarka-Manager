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
I-01C.1 automated gate verified at 2727279a45f0ffab302c127024d5cb8d394a415b: [run 46955227916](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46955227916) all three jobs success, Django check/migrate/drift, 123/123 backend tests in 20.943s (job 143727521336), isolated 123/123 in 23.752s (job 143727521446), both frontend builds, both Compose config checks and cleanup successful, isolated exits 0/0. Both return-observation tests passed twice. Browser/concurrency acceptance and Windows helper remain pending.

I-01C.2-read implemented in source only: authenticated plant-wide GET return-review with all/missing/measured filters, positive loaded-delivered discrepancies of returned noncancelled trips only, no calendar-week restriction, stable returned-time/id ordering, 50 rows per page, scoped transport.view and orders.view. Unknown measurement remains null, explicit measured zero stays measured, even fully explained discrepancy remains pending settlement. Coherent selected-row snapshot under organization lock, no mutation or automatic stock/disposition/accounting action. Czech collapsible review list with refresh, filter, pagination, trip/order IDs and measurement evidence; record measurements in existing trip schedule, not this read-only list. Two additional test methods cover scoped read-only query, zero vs missing, duplicate source across trips, invalid filters/pages, full-delivery exclusion and disabled module. No migration. Expected 125 tests; not executed here.

Read [I-01C.2 review checkpoint](I-01C2-REVIEW.md). Inspect actual HEAD and run exact current-code validation before further implementation. Remaining I-01 settlement, disposal/recovery, correction and raw-loss reconciliation require approved operational/accounting policies; do not silently implement posting or mark I-01 complete. Windows helper issue #3 and browser/concurrency acceptance remain open. Preserve main and gh-pages; no merge/deploy.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
