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
I-01B.1 full CI verified: [run 46951516179](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46951516179), exact SHA ba32e32e06dc19927f1c94484b23d7366e47a18c, 117/117 backend in 32.877s and isolated 117/117 in 22.319s. Both new waste tests passed twice, migrations/drift, both frontend builds, both Compose checks and cleanup successful. Independent local Python mock check of transcribed observe() and simplified validators: 25/25 scenarios (22 rejection, 3 accepted and replay); not imported Django code, actual authorization or database transaction evidence.

I-01B.2a implemented in source only: append-only measured raw material loss evidence per plant and existing material storage place (kg/t/m3), explicit production.raw_waste.record with scoped production/inventory read prerequisites. Decimal quantity, matching unit, unique normalized measurement reference and request ID per plant, actor/time/reason, exact same-actor replay, atomic audit and DB uniqueness/check/immutability constraints. Czech source picker and paginated history. Always pending reconciliation; ledger_posted_by_observation=false means this operation did not post, NOT proof the loss was not already recorded elsewhere. No stock, valuation, reservation, cost, batch or order changes; no validation against book balance because actual loss evidence may disagree with book stock. No automatic posting, correction, disposal, source linkage or cross-type deduplication claimed. Two new Django regression methods not executed. Operational accounting and duplicate-source reconciliation require approved policy.

Read [I-01B.2a implementation](I-01B2-IMPLEMENTATION.md) and [proposed reconciliation design](I-01B2-RECONCILIATION-DESIGN.md). Exact-code run 46953542091 was in progress at last review; recheck all jobs and logs. After success implement only I-01B.2b-read; no automatic posting. Inspect HEAD and validate exact new code before further implementation. Expected 119 tests; do not claim passed until logs observed. Raw loss posting/reconciliation and concrete correction/returns still require policy. Windows helper issue #3 and browser/concurrency acceptance pending. Preserve main, gh-pages, no merge/deploy.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
