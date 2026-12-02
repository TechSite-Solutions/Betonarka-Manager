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
O-01B-delivery automated gate verified at 08090b0c22636bc3f4d01d4c5303cc673156a2a1: [run 46970848669](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46970848669), all three jobs/steps success; backend 143/143 in 34.242s (job 143784747214), isolated 143/143 in 22.751s (job 143784747269), all four delivery tests passed in both environments, Django check/migrate/drift, both frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46970867044 was still in progress at query time (native backend and frontend succeeded). Windows helper and browser/concurrency acceptance remain open.

O-01C.1-calendar implemented in source only: new scoped read-only dispatch/calendar endpoint for day/week/month, plant-local half-open date intervals using existing schedule conversion, strict first day of month/Monday boundaries and supported date range. Day/week detailed order and fulfillment projection, existing recognized concrete totals and unknown-classification flag, stable time/id ordering; month summary only (daily counts by draft/planned/cancelled, planned/draft recognized concrete volume, unknown-classification counts; no order IDs, customer details or trip payload). Explicit limits 1000 detailed orders and 10000 monthly orders, reject rather than silently truncate. Legacy dispatch/week response shape preserved. Czech UI mode switches, previous/next/today navigation, clickable month/date headings, daily 06–21 hourly slots plus out-of-hours, existing weekly layout, filtered order counts and clearly unfiltered volume totals. Existing create/open/move pathways retain server guards. Weekly notes/tasks remain available in day/week context; month directs users to day/week. Two regression methods for month/day boundaries including DST and leap February, status/volume, legacy compatibility, permissions, privacy and read-only behavior. No migration or new permission. Expected 145 tests, not observed.

This slice is calendar navigation and read-only monthly aggregation, not printing or actual production/capacity analytics. Monthly totals are recognized scheduled concrete volumes, not delivered/produced volumes, and unknown-classification counts must remain visible. Month uses a bounded scan of saved order snapshots; performance at real workload and browser layout still require testing. Day mode shows weekly notes context, not day-only notes; monthly notes overview remains future scope. O-01C.2 print view, preference prefill and safe legacy import remain open. I-01/I-02 settlement/posting and I-03 actual allocation/full cost or profit remain policy-blocked. No real data, merge/deploy. Preserve main and gh-pages.

Read [O-01C.1 implementation](O-01C1-IMPLEMENTATION.md). Inspect actual HEAD and run exact current-code validation before further implementation. Expected 145 tests, not observed. After green gate, continue O-01C.2 print-safe calendar plan. Windows helper issue #3 remains open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
