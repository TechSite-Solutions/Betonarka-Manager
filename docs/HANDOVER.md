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
O-01D.2-repeat corrected automated gate verified at 7499a7fd4bc76856ac16c3cd20410263166dbfff: [run 46977229982](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46977229982), all three jobs/steps success; backend 151/151 in 44.341s (job 143808015292), isolated 151/151 in 43.523s (job 143808015724), both repeat tests passed twice, Django check/migrate/drift, both frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46977215334 reports success. Windows helper and browser/concurrency acceptance remain open.

O-01E.1-legacy-preview implemented in source only: inspected actual root index.html baseData/validate/exportData/submitOrder legacy version 3 shape; preserve root planner and public demo. New explicit ERP browser-local backup inspection for order editors with normal calculation/order creation access; no file upload, request, storage, import endpoint or automatic writes. Require full v3 envelope (orders/tasks/goals/notes arrays, dailyNotes/weeklyNotes/weeklyChecklist objects); 2 MiB file and 2000 order limits; retain invalid rows, validate ID/customer/concrete/local date/time/positive legacy JSON numeric quantity within 9 integer and 3 fractional digits, historical status, pump type/large boom >=36, fraction and delivery field shape. Duplicate exact IDs flagged on all rows, normalized same customer/concrete/date/time/quantity warns of possible duplicates within file; never merges. Historical state, pumps, fractions, delivery and notes require review; contact/address/note values not returned in preview, unsupported sections counted, not converted. Czech UI, 50 rows/page, problems filter, clear and close, async stale read guard. Six synthetic Node built-in test cases via npm run test:legacy (now part of npm run build), no new dependency or migration. Expected 151 backend tests unchanged plus six frontend parser tests per build, not observed yet.

This is structural preview, not import, validation of actual business facts or approved mapping. JavaScript legacy quantities are JSON numbers, not original exact decimal tokens; parser checks their parsed numeric representation only and rejects unsupported precision/magnitude. No cross-file or existing ERP duplicate checks, customer/product mapping, current calculation, timezone DST check, authorization for actual writes, migration staging or rollback implemented. No real data in public repo/demo; local preview holds customer and product labels in React state until cleared/unmounted; do not use confidential data in public demo. O-01E.2 requires explicit scoped mapping, stable source identity, collision handling and transactional draft-only design before import. I-01/I-02 settlement/posting and I-03 actual allocation/full cost/profit remain policy-blocked. Windows helper #3, manual browser and concurrent-session acceptance remain open. No merge/deploy. Preserve main and gh-pages.

Read [O-01E.1 implementation](O-01E1-IMPLEMENTATION.md). Inspect actual HEAD and run exact current-code validation before further implementation. Expected 151 backend tests and six frontend parser tests per build, not observed. After green gate, continue O-01E.2 explicit mapping and duplicate comparison design. Windows helper issue #3 remains open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
