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
O-01A automated gate verified at ed389306896e278881f2e56e957d6545251a2d3e: [run 46969356105](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46969356105), all three jobs/steps success; backend 139/139 in 31.708s (job 143779318713), isolated 139/139 in 20.787s (job 143779318693), both planner-item tests passed twice, Django check/migrate/drift, both frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46969342306 reports success. Windows helper and browser/concurrency acceptance remain open.

O-01B-delivery implemented in source only: dedicated GET/POST order-local delivery editing, plant-scoped orders.delivery.write plus orders.view/write and orders.plan for planned orders. Read-only saved order until explicit edit; separate address modes keep/site/manual and contact modes keep/contact/main/manual. Only order customer's CRM choices (up to 200 sites and 200 contacts) exposed via authorized order-specific options, no wider directory grant; current saved snapshot kept unless explicitly replaced. CRM source fingerprint guards changed choices, optimistic order version guards concurrent changes, explicit confirmation/reason, manual contact email validation, reject no-op, atomic order version and redacted audit under organization lock. Block cancelled/confirmed orders, any noncancelled or departed trip, noncancelled production job or unavailable customer. Does not mutate CRM, customer identity, price/calculation, schedule, status, fulfillment, inventory or production. Czech editor and history label. Four regression methods in orders, transport and production; no new model/migration. Expected 143 tests, not observed.

I-01/I-02 settlement/posting and I-03 actual allocation/full cost or profit remain policy-blocked, not complete. Delivery editor intentionally does not permit changes on confirmed orders or existing reservations; resolve operational dependencies explicitly first. Old address/contact values are not copied into audit, only changed field names, modes, actor/version/reason; no historical delivery-text revision archive. Source fingerprint detects changed directory choices; manual input is not geocoded or independently verified. Browser/concurrent-session acceptance, day/month calendar, printing, settings prefill and safe legacy import remain open. No real data, merge/deploy. Preserve main and gh-pages.

Read [O-01B implementation](O-01B-IMPLEMENTATION.md). Inspect actual HEAD and run exact current-code validation before further implementation. Expected 143 tests, not observed. After green gate, continue O-01C day/week/month calendar navigation and print. Windows helper issue #3 remains open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
