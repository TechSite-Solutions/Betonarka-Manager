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
I-03B-read corrected automated gate verified at de0666aba6723a51b47fe75fdf47ea7368565d33: [run 46963815886](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46963815886), all jobs/steps success; backend 133/133 in 24.060s (job 143758996822), isolated 133/133 in 34.991s (job 143758997530), both cost-review tests passed twice, check/migrate/drift, both frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46963800498 reports success. Windows helper and browser/concurrency acceptance remain open.

I-03C.1-preview implemented in source only: nonpersistent hypothetical allocation of a user-supplied positive net CZK amount across planned concrete order volumes within a selected plant-local 1–31-day interval, capped at 1000 orders. Scheduled date and planned quantities are not actual production; already fulfilled planned orders may be included. Draft/cancelled, outside-period and other-plant orders excluded. Nonconcrete orders excluded; unclassified historical m³ lines reject the scenario. Exact integer cents and thousandths of m³, largest-remainder rounding with stable order-ID tie break; conserve input cents, no eligible volume leaves entire amount unallocated. Existing production.direct_cost.view and jobs access, POST with CSRF and explicit preview confirmation; no persistence, audit mutation, inventory, accounting or actual cost/margin effects. Czech form and scenario table. Two regression methods; expected 135 tests, not observed. No migration or new permission.

This is an engineering scenario proposal, not approved allocation methodology. Actual shared expense evidence, actual period/time attribution, denominator and nonoverlap verification, immutable approved allocations, revisions, explicit zero coverage and complete-cost signoff remain open. I-01/I-02 settlement/posting remain policy-blocked. No real data, merge/deploy. Preserve main and gh-pages.

Read [I-03 design](I-03-DESIGN.md). Inspect actual HEAD and run exact current-code validation before further implementation. Expected 135 tests, not observed. Do not begin unapproved allocation posting or publish full cost/profit. Windows helper issue #3 and browser/concurrency acceptance remain open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
