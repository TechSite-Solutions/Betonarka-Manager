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
I-03C.2-evidence automated gate verified at abc4ae454a165a86d2e799a5ebe370e21a8ad7aa: [run 46968113940](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46968113940), all three jobs/steps success; backend 137/137 in 41.077s (job 143774740962), isolated 137/137 in 29.374s (job 143774740880), both shared-cost regression methods passed twice, Django check/migrate/migration drift, both frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46968104086 reports success. Windows helper and browser/concurrency acceptance remain open.

O-01A planner items implemented in source only: internal plant-local notes/tasks attached to calendar dates, priorities Běžné/NEZAPOMEŇ/VELMI DŮLEŽITÉ; weekly list paginated 50 rows, explicit detail, create, edit open item (date/priority/text), close (task done/note closed), reopen; kind immutable, no deletion endpoint. Separate plant-scoped orders.planner_notes.view/write, orders.view and enabled orders/dispatch modules. Same-author creation replay with normalized creation fingerprint and plant/request unique constraint, optimistic version check for edits/state changes under organization lock, atomic audit of actor/reason/date/priority/state/version and text_changed flag without copying note text into audit. Detail includes latest 100 scoped history events. Czech UI in ERP weekly calendar, keyed by plant/week; saved detail read-only until explicit action. Additive orders migration 0003_planner_item and two regression methods. Expected 139 tests, not observed. No order/production/stock/cost mutations, no public demo changes.

I-01/I-02 settlement/posting and I-03C actual allocation/I-03D full cost or profit remain policy-blocked, not complete. Shared-cost evidence is now verified but does not authorize allocation or establish semantic nonoverlap. O-01A is an independent bounded R-03 slice; day/month calendar, printing, delivery address/contact corrections, settings prefill and safe legacy import remain pending. The first notes implementation intentionally omits original text revisions (only metadata and text-change flag in audit), hard deletion, assignment, recurrence and reminders/notifications; priority is a label, not a notification. Browser and concurrent-session acceptance remain open. No real data, merge/deploy. Preserve main and gh-pages.

Read [O-01A implementation](O-01A-IMPLEMENTATION.md). Inspect actual HEAD and run exact current-code validation before further implementation. Expected 139 tests, not observed. Do not start unapproved cost allocation or settlement posting. Windows helper issue #3 and browser/concurrency acceptance remain open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
