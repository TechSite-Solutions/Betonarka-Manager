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
I-01A verified: [run 46949859559](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46949859559) exact SHA 83963298fe4ed25e26374d11e9188aed3aa47187, 115/115 backend in 24.403s and isolated 115/115 in 15.651s; migrations/drift, both frontend builds, Compose checks/cleanup success. All five closure tests passed twice. Second full run 46949705731 success. Compare from 4b2dc64c2d6c1fb30cee274e4138e5538165a61b shows only docs. Browser/concurrency acceptance and Windows helper remain pending.

I-01B.1 implemented in source only: one immutable measured concrete waste observation per nonvoid batch before order confirmation/departure; explicit plant-scoped production.waste.record, positive Decimal m³ <= batch volume, evidence reference, reason, request identity, version, atomic audit and same-payload replay. Plant-wide duplicate reference/request guarded under organization lock. No raw material movement, valuation, change to produced quantity, reservation or cost; no inferred usable/delivered amount. Void and order confirmation blocked pending separate reconciliation. No correction/reopen workflow, raw waste posting, disposal or financial allocation. Czech form and history; two new Django tests not executed. This is a conservative synthetic development proposal, not approved operational policy. Full exact new-code CI required before further executable changes.

Inspect actual HEAD and run exact current-code validation. Do not start I-01B.2 or I-01C until latest implementation passes. Read [I-01B.1 implementation](I-01B1-IMPLEMENTATION.md). Keep owner/manager and accountant decisions pending; no operational posting. Windows fallback scripts/validate-erp.ps1 uses clean separate checkout; issue #3 remains open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
