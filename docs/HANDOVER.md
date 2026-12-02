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
I-03C.1-preview automated gate verified at 74903691bcb83435f785ba83ac6ea5bb218b0bf3: [run 46966184118](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46966184118), all three jobs/steps success; backend 135/135 in 39.996s (job 143767642554), isolated 135/135 in 28.235s (job 143767641857), both allocation-preview tests passed twice, Django check/migrate/drift, frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46966167668 reports success. Windows helper and browser/concurrency acceptance remain open.

I-03C.2-evidence implemented in source only: immutable pending shared expense evidence for a single plant, categories energy, labor, fuel, external transport, services, depreciation, overhead; positive net CZK Decimal, local date interval [start,end), 1–366 days, source/document/line, request ID, author/time/reason. Separate production.shared_cost.view/record and existing jobs access. Same-author exact replay, plant-wide duplicate source and request rejection in both directions between direct and shared expense registries under organization lock; DB constraints within each registry, append-only trigger and atomic audit. GET 50/page with optional interval-overlap filter, displays entire document amounts, no proration or misleading period total. Czech UI, no personal payroll data in fixtures. No allocation, accounting, stock, cost review total or margin changes. Two regression methods and additive production migration 0009_shared_cost_evidence; expected 137 tests, not observed.

No approved allocation policy inferred. Cross-registry duplicate checks use exact normalized source/document/line or request ID within a plant; they do not prove semantic nonoverlap across plants, aliases, purchases or external accounting. Shared evidence is not a verified accounting expense or completeness sign-off. Actual production-period denominator, expense attribution, allocation approval, correction/reversal, explicit zero coverage and revenue/margin remain open. I-01/I-02 settlement/posting remain policy-blocked. No real data, merge/deploy. Preserve main and gh-pages.

Read [I-03 design](I-03-DESIGN.md). Inspect actual HEAD and run exact current-code validation before further implementation. Expected 137 tests, not observed. No unapproved allocation posting or full cost/profit. If policy blocked, continue independent O-01 planner parity after green gate. Windows helper issue #3 and browser/concurrency acceptance remain open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
