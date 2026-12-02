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
I-01B.2b-read automated gate verified at 28396758bed0371180e5a756f21b03dd7266a9da: [run 46954302821](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46954302821) reports success for all jobs. Backend raw log 143724121021: 121 tests in 25.759s, OK; isolated raw log 143724120376: 121 tests in 31.547s, OK, exit codes 0/0. Both ledger review regression tests passed twice, frontend build and both Compose config checks succeeded. A second run 46954288466 reports overall success. Some job step metadata was incomplete at query time; cleanup step completion not independently confirmed for these runs.

I-01C.1 evidence-only return observation implemented: after a recorded vehicle return, show loaded minus delivered as unallocated delivery discrepancy (unknown stays null); record one explicit measured return per trip with a positive discrepancy, including measured zero, not exceeding that discrepancy. Dedicated plant-scoped transport.return.record, orders.view and transport.view, Decimal m³, version, normalized source reference/request ID, actor/reason, exact replay, plant-wide duplicate reference/request guard under organization lock, append-only DB trigger and atomic audit. Trip version advances; loaded/delivered quantities, delivery progress, stock, valuation, production and costs are unchanged. Display measured return and unexplained remainder; even a zero unexplained remainder stays pending disposition/settlement. No grade/batch allocation, recovery or raw stock restoration, automatic financial posting or correction. Czech form/history. Two new Django methods added, unexecuted; additive transport migration 0003_return_observation. Proposed conservative limit: observations exceeding discrepancy require separate reconciliation, not silent adjustment. No owner/accountant approval inferred.

Read [I-01C.1 implementation](I-01C1-IMPLEMENTATION.md). Inspect actual HEAD and run exact current-code validation. Do not start further implementation until verified. Next: review evidence-only returns, then explicitly resolve policy-gated disposal/recovery/correction and raw-loss reconciliation; no automatic stock or accounting posting. Windows fallback scripts/validate-erp.ps1 uses clean separate checkout. Preserve main and gh-pages; no merge/deploy.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
