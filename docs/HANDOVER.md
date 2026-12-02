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
I-01B.2a verified: [run 46953542091](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46953542091) at e0bad175216eaeba1909c7aa1e7a78b24a724e1b. Backend 119/119 in 32.492s, isolated 119/119 in 31.040s, both frontend builds, migration/drift and Compose validation successful. Both new raw loss observation tests passed twice. Git comparison to 6ccc0ccfdaf6c3e62798078b439ab79c7583cb3b shows only eight documentation files; identical executable application and validation inputs.

I-01B.2b-read implemented in source only: authenticated plant-scoped GET review of the loss observation's own storage movement history, stable paginated sequence, book balance (unknown remains null), unit compatibility, exact Decimal equal issue quantity indicator, reversal/batch/purchase links. Scoped production/inventory read permissions, organization lock for coherent snapshot; no cost fields, no automatic match, no settlement, no ledger, valuation or audit writes. Czech UI in measurement history, explicit no-match/no-posting warnings, refresh and paging. Two new Django regression methods cover equal but reversed/unrelated issue, count and receipt, scope, read-only permission, no mutation, batch link and uninitialized balance. Expected 121 tests, actual execution pending. No new migration.

Read [reconciliation design](I-01B2-RECONCILIATION-DESIGN.md) and [implementation checkpoint](I-01B2-IMPLEMENTATION.md). Verify exact latest executable code with Django check/migrate/drift, full suite, both frontend builds and isolated Compose/cleanup. Do not start further implementation until gate passes. After verification, do not invent posting/reversal rules: settlement/posting needs approved policy; evaluate next evidence-only return slice while blockers remain. Windows helper issue #3, manual/browser/concurrency acceptance pending. Preserve main and gh-pages; no merge/deploy.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
