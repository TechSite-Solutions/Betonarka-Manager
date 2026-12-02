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
First unfinished task: full CI on the O-01E.3b source commit, expected 161 backend tests and six parser tests per build. Local Django check, model/migration drift comparison (database unavailable), Python compilation and frontend build passed. Full backend and new PostgreSQL concurrency tests are not yet observed. After green CI, next is O-01E.3c synthetic browser acceptance for registration/adoption, transfer, retry and cancellation, plus explicit design of source correction/reconciliation; no bulk import until accepted.

O-01E.3a automated gate observed at `20d82d3f15c042f6915618f3c5a1ae35b972a323`: [run 46981392890](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46981392890), all three jobs/steps successful. Native backend 155/155 in 47.927s (job 143823130100), isolated backend 155/155 in 43.934s (job 143823130674), six parser tests in each frontend build (native frontend job 143823130615); check, migrate, drift, both Compose configurations and isolated cleanup passed; isolated exits 0/0. PR run 46981407895 also reports success.

O-01E.3b adds an immutable organization-wide source registry, separate `orders.legacy_sources.manage` grant (all-plant membership), normalized unique label, server-issued namespace for new sources and explicit adoption of namespaces already present in immutable origins. Registration is atomic with a redacted audit and same-author exact request replay. New draft previews/saves require a registered source; an exact replay of an already saved older request remains available. Czech source selection replaces free UUID entry. Order detail exposes scoped provenance and preserves it through normal authorized cancellation; cancellation never releases source identity.

Read [O-01E.3b implementation](O-01E3B-IMPLEMENTATION.md).

Registration is a human identity attestation, not proof of authenticity. Different labels/registered namespaces, changed row IDs and semantic aliases can still evade deduplication. No source rename/delete/merge/deactivation, automatic batch undo, historical fulfillment, full service import, inventory or financial posting. Prior origins are never rewritten or auto-certified. Browser acceptance and Windows helper issue #3 remain pending; general concurrency/load and production acceptance are separate from the two new PostgreSQL concurrency regressions. Main/gh-pages remain frozen; no merge or deployment.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
