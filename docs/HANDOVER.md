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
I-01C.2-read automated gate verified at d6ef6f58dafb1d79d7e08b7007e0994d20f70fcc: [run 46956732382](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46956732382) all three jobs success, Django check/migrate/drift, 125/125 backend in 35.244s (job 143733008412), isolated 125/125 in 17.943s (job 143733008731), both frontend builds, both Compose configuration checks and cleanup successful, isolated exits 0/0. Both new return-review tests passed twice. Second run 46956717470 reports success. Browser/concurrency acceptance and Windows helper remain pending.

I-02A-read implemented in source only: authenticated GET review for a selected purchase receipt, requiring inventory.view, inventory.purchase.view, inventory.valuation.view and plant scope. Immutable original receipt and movement, current location balance/sequence and plant-wide SKU pool valuation, original valuation anchor if present, later movements of original location ordered by sequence, later valuation events for same plant/SKU ordered by sequence including other internal places and checkpoints. Shared page number, up to 50 entries per timeline, has_next if either timeline continues. Organization lock provides coherent snapshot. Missing historical anchor remains unknown, no inferred timeline; unknown pool value remains null. Czech UI, exact decimal strings in new review, explicit read-only/non-eligibility warning. Two regression methods for same-plant cross-location events, unknown cost, permissions, no mutations, invalid page and module gating. No migrations or new permissions. Expected 127 tests, not yet observed. No return posting or historical repricing.

Remaining I-01 is NOT complete: raw loss linkage/posting/reversal, disposal/recovery, evidence correction and partial-order reconciliation still require manager/accountant policies. I-02A-read is a bounded preparatory task while these are blocked, not a bypass of I-01 for physical/financial posting. I-02B/C proposal requires approval: physical supplier return versus price-only correction versus erroneous receipt, exact source document/line and unique request, approved valuation basis and treatment after later consumption, explicit reversal/correction constraints, immutable compensating events and audit; no inferred lot identity or negative stock, no retroactive rewrite of material issue costs. Unknown costs stay unknown.

Read [I-02 purchase correction design](I-02-DESIGN.md). Inspect actual HEAD and run exact current-code validation before further implementation. Windows helper issue #3 and browser/concurrency acceptance remain open. Preserve main and gh-pages; no merge/deploy.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
