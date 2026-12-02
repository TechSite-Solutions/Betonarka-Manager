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
I-02A-read automated gate verified at a782c6960d57391aa4561370dba992ed2f943d8f: [run 46960580755](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46960580755), all jobs success; Django check/migrate/drift, 127/127 backend in 27.420s (job 143747131888), isolated 127/127 in 33.072s (job 143747131493), frontend builds, both Compose config checks and cleanup successful, isolated exits 0/0. Both purchase-review tests passed twice. Second run 46960565665 also reports success. Browser/concurrency acceptance and Windows helper remain pending.

I-02B.1-evidence implemented in source only: one immutable pending evidence record per original purchase receipt, explicitly distinguished physical_return (positive documented quantity within original receipt, unit integrity), price_only (nonzero signed documented net CZK difference, no quantity), erroneous_receipt (whole-receipt error evidence, neither quantity nor value). Document and line, reason, request identity, actor/time, unit snapshot; exact same-author replay, conflict rejection, normalized reference uniqueness within supplier across evidence and ordinary purchase receipts guarded by organization lock, no duplicate source line, scoped purchase view and separate inventory.purchase.correct write grant, CSRF, atomic audit, PostgreSQL shape constraint and append-only trigger. GET nullable evidence; POST 201 new or 200 replay. Czech form/history. No changes to stock, valuation, historical receipt, actual issue costs, approved credit notes or accounting. One evidence per receipt is a conservative development limit, not approved policy; repeated or amended evidence requires future reconciliation. Two regression methods and additive inventory migration 0004_purchase_correction_evidence, not executed here. Expected 129 tests, actual count pending.

Remaining I-01 settlement/posting, disposition, raw-loss linkage and evidence correction remain policy-blocked. I-02C must distinguish physical movement from price-only adjustment and erroneous receipt, preserve historical costs, define valuation treatment after subsequent consumption, and obtain owner/accountant approval for real operational posting. Evidence registration does not authorize or calculate a settlement, available return stock, or a new cost basis. No inferred lot ownership, no tax/accounting claims.

Read [I-02 design](I-02-DESIGN.md) and [I-02B.1 implementation](I-02B1-IMPLEMENTATION.md). Inspect actual HEAD and run exact current-code validation before further implementation. Windows helper issue #3 and browser/concurrency acceptance remain open. Preserve main and gh-pages; no merge/deploy.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
