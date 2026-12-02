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
I-02B.1-evidence automated gate verified at cd6bd043c2cf37483ad70eaf69b399f19b05511c: [run 46961525815](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46961525815), all three jobs success; backend log 143750607967: 129/129 tests in 29.437s, OK; isolated log 143750607457: 129/129 in 26.528s, OK, exit codes 0/0. Both correction-evidence tests passed twice, migration drift, frontend builds, both Compose checks and isolated cleanup successful. Some native backend step metadata incomplete; actual test and drift logs verified. Second run 46961507633 reports success. Browser/concurrency acceptance and Windows helper remain pending.

I-03A-direct implemented in source only: append-only documented direct non-material expense per single planned order, categories energy, labor, fuel, external transport, direct service; positive CZK net Decimal, source/document/line, reason, actor/time, order version, request identity, explicit nonoverlap attestation. Plant-scoped source line and request uniqueness at DB and service under organization lock, same-author exact replay, no duplicate audit. Separate production.direct_cost.view and production.direct_cost.record grants, existing production/orders/inventory scope, CSRF. GET paginated 50 rows, totals across all entries, absent category/subtotal null, complete=false always. Czech UI alongside historical material cost report in production jobs. No combined full cost, margin, overhead allocation, depreciation, stock or financial posting, material price changes or automatic cross-registry source matching. Nonoverlap attestation is not proof of correct attribution; no shared invoice allocation. Two regression methods and additive production migration 0008_direct_cost_evidence, not executed here. Expected 131 tests; actual count pending.

I-01 and I-02 settlement/posting remain policy-blocked, not complete. I-03A-direct is independent preparatory scope, no approval inferred. Shared energy/payroll/fuel/transport, amortization and overhead need agreed allocation and source/coverage rules; no automatic combined total or profit until coverage and nonoverlap are verified. No personal payroll data in public fixtures. Evidence correction/reversal, explicit zero coverage, reconciliation, shared source allocation and organization-wide duplicate controls remain future design.

Read [I-03 cost design](I-03-DESIGN.md). Inspect actual HEAD and run exact current-code validation before further implementation. Windows helper issue #3 and browser/concurrency acceptance remain open. Preserve main and gh-pages; no merge/deploy.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
