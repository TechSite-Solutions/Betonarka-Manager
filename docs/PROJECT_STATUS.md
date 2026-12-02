# Current project checkpoint

As of 2026-12-02 (Europe/Prague). ERP source baseline `751b3702a6232c261f451d36684e75fcb750d99e`, draft [PR #2](https://github.com/TechSite-Solutions/Betonarka-Manager/pull/2). Documentation commits after this SHA do not prove application tests. Recheck actual HEAD before continuing.

| Area | Source implementation | Verification |
|---|---|---|
| 0–1E: scaffold, accounts, permissions, invitations, audit, MFA | Present | Included in last green suite; production security incomplete |
| 2A–2D: CRM, commercial terms, product catalog, price snapshots | Present | Included in last green suite; full portal/credit/advanced pricing pending |
| 3A–3E: orders, weekly dispatch, transport reservations/execution, optional Mapy preview | Present | Included in last green suite; browser/concurrency and full logistics pending |
| 4A–4G: inventory, recipes, reservations, measured batches, one warehouse, purchases, planned costs | Present | Last confirmed green 4G |
| 4H–4J: moving average valuation, actual material costs, conservative void | Present | Current-head checks not confirmed |
| 4K/4K.2: isolated validation and input/Decimal fixes | Present | Current-head checks not confirmed |
| Financial documents, complete cost, portal, analytics, external imports, production deployment | Planned/partial prerequisites | Not accepted |

Historical successful 4G workflow: [46916663844](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46916663844), SHA 080d6da66a17768b9523778df39085916b453814, 2026-12-02 16:36 CET, backend/frontend/compose success. Queries for baseline 751b370 push/PR workflow runs and combined statuses returned empty. No cause established; no local Docker suite executed in this documentation session. Do not merge or deploy.

**Updated evidence (2026-12-02):** [run 46933039070](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46933039070) at `efdbcc801eb6d14926ada367b07c4925ea0be623` (18:22 CET) completed backend, frontend and Compose config successfully. It is an intermediate 4J commit, before final batch void integration and validation hardening. The compared documentation HEAD `53694e55b9b626da54a93a71a637e193662100b1` was 28 commits ahead; no exact-head push/PR runs or combined status were returned. Phase 4K.3 adds shared JSON validation for NUL, lone surrogates, nonfinite numbers and decoder recursion errors, regression tests, and CI execution of the isolated Compose suite. These changes are not yet runtime-verified. Local environment lacks Docker/PostgreSQL/Django and cannot resolve github.com via git. GitHub Actions settings endpoint is unavailable to this connector. V-4K remains BLOCKED.

**Next task: V-4K**, complete [TESTING.md](TESTING.md) exact-head validation; resolve failures and record evidence. Then I-01 in [ROADMAP.md](ROADMAP.md), only after validation. No real data.

Branch boundaries: main cc38d2541826c3cf2447080feca357a0e3b69f6b = static planner; gh-pages 35a6cca44bcb3688e8dcb9ef8a61c7a129be212c = public demo; feature/erp-foundation = ERP; feature/czech-interface = legacy Czech localization. Demo URL https://techsite-solutions.github.io/Betonarka-Manager/. Repository is public.

Open inputs: see REQUIREMENTS and DECISIONS. No production authorization. No confirmed live ZEMAN/FLOWii credentials, recipes, stock, prices, tax/legal configuration or employee evaluation policy. Preserve unknown as unknown.

Update this file after every task: date, checked SHA, current task, scope, observed evidence, limitations, next task and branch invariants.

4K.3 follow-up: an independent parser check exposed that recursion-error handling alone accepted a deeply nested input. Added explicit maximum decoded depth 32 (root=0), with API regression coverage at depth boundaries. Standalone check with transcribed parser and mocked ValidationError: 15/15 passed (11 rejection, 4 acceptance cases). This is not a Django/PostgreSQL test. V-4K remains blocked.

Latest observed CI evidence at end of this review: [run 46933198972](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46933198972) on a61e9f2b0099958e0fd55e4f1ff6872c05a239d0 (2026-12-02 18:24 CET, intermediate 4J), all backend/migrations/tests, frontend and development Compose config jobs successful. Compare to code HEAD a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f: 17 commits ahead. Later runs 46934062333 and 46934475847 were cancelled; cause not verified. Exact code-head push/PR runs and combined status empty. V-4K remains BLOCKED. This evidence-only update does not alter application code.

## V-4K evidence update — 2026-12-02
- Blocking tracker: [issue #3](https://github.com/TechSite-Solutions/Betonarka-Manager/issues/3).
- Latest observed fully green intermediate run [46933202626](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46933202626) at c87789533822016e063135c1b49a8627765113db (backend, frontend, Compose config).
- Later [run 46934475847](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46934475847) at cc2e79c3f6deb14f9911fa452517f080a8dda15a: frontend and Compose config success; backend marked cancelled, but its [raw log](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46934475847/job/143652203084) records successful migrations, 109 tests in 29.721s and OK, including Decimal/Unicode and batch void regressions. Not a fully green workflow. Two earlier frontend build failures contained TS2322 (canCorrect prop mismatch), resolved by subsequent green run. Cancellation cause not confirmed.
- Checked source at 746e7b745d79fb77e6b48e17ff88488416373dd1: transcribed shared body parser executed on Python 3.13.5 with mocked ValidationError, 20/20 passed (14 rejected, 6 accepted, including max payload/depth, Unicode and nonfinite numbers). This is limited isolated logic evidence, not Django integration.
- Local Windows validation script now requires a clean Git working tree and prints exact SHA before running; cleanup is attempted only after isolated execution starts. PowerShell/Docker execution not available here. No new business module. Current full gate still BLOCKED; exact-head results required. Close issue #3 only after evidence and review.
