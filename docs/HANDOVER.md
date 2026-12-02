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
[I-01A validation tracker #4](https://github.com/TechSite-Solutions/Betonarka-Manager/issues/4): executable SHA `4b2dc64c2d6c1fb30cee274e4138e5538165a61b` has no observed exact-code runs. Standalone reservation arithmetic 10006/10006; not integration evidence. Current task remains validation, not adding I-01B. Do not modify executable files just to trigger CI.

I-01A validation follow-up: the original executable checkpoint c10152e4cf7f71612ee566c30fcc91b537920607 had no observed CI; subsequent review hardened the closure form and added three regression methods. Inspect current HEAD for new-code evidence; do not treat the original checkpoint as the latest source. Latest observed green pre-I-01A source 75231305f7c1a9372bcc291cb51c60ee79869b5e, run 46941587859 (110 tests twice). That evidence was accepted for the unchanged pre-I-01A application after Git comparison, NOT for I-01A. Windows helper remains separately pending issue #3. No new business slice, merge or deployment until I-01A full CI and review.

Fetch remote and inspect actual HEAD, clean working tree, draft PR and workflow jobs/logs. Do not overwrite others' changes. Run exact new-code Django check/migrate/migration drift/tests, frontend TypeScript/Vite, both Compose config checks and isolated Linux suite/cleanup. Windows fallback scripts/validate-erp.ps1 requires a separate clean checkout, prints SHA and uses disposable data. Verify CI against executable source; document any docs-only equivalence via exact Git comparison per AGENTS. No old green result is evidence for modified application code. If blocked, record command, reason and next action.

Review I-01A closure cases: partial/unconfirmed/undeparted only, reason/permission/version, idempotency, append-only event, reservation release, no movement/valuation/cost changes, no new batch/void, no later order confirmation until reconciliation. Browser and concurrency checks remain pending. Fix defects before I-01B/C; waste/return policies must be agreed before real posting.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
