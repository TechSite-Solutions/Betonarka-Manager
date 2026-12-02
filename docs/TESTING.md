# Validation and evidence

## Immediate gate V-4K
Latest fully green [run 46934534147](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46934534147), SHA 751b3702a6232c261f451d36684e75fcb750d99e, 2026-12-02 18:46 CET (4K.2): backend 109/109, migrations/drift, frontend and development Compose config success. The current 4K.3 baseline 75231305f7c1a9372bcc291cb51c60ee79869b5e has no observed exact-head runs. Isolated Compose execution remains unverified. Gate NOT passed; issue #3. Documentation-only changes are not a new successful test. Historical entries below are dated observations; use this summary and the latest evidence section for decisions.

Use clean separate clone/worktree on Windows; Docker Desktop Linux containers running. From root:
```powershell
git rev-parse HEAD
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\validate-erp.ps1
```
Script uses docker-compose.ci.yml, random disposable Compose project, synthetic data/test credentials, no host ports, source copied from read-only mounts, no .env.erp or external volumes. Do not use docker system prune or remove live DB volumes. Exit 0 = checks and cleanup successful; exit 1 inspect errors. Review script before executing. Internet may be needed. CI workflow .github/workflows/validate-erp.yml uses Python 3.12/PostgreSQL 17/Node 22. Inspect Settings > Actions > General and org policy if no runs; rerunning old run does not test new SHA.

Development start (not production): see ERP-DEVELOPMENT first section. Manual test commands in that file. Check exact-head results for backend (config core crm catalog orders transport inventory production), migrate, makemigrations --check --dry-run, frontend npm run build and Compose configuration; verify isolated cleanup.

## Regression checklist
- 4H pooled valuation, unknown values, checkpoints, priced receipt and rounding; 4I unknown costs and historical allocation; 4J atomic void, stale version, intervening movements, new uninitialized location; 4K.2 Decimal boundary and Unicode references, invalid storage kind.
- Tenant/plant negative authorization; roles and MFA; price override audit and snapshots; idempotency, invalid input, concurrency and CSRF; stock conservation, units and no duplicate movement; resource conflicts and DST.
- Still required before applicable release: browser E2E (Czech UI, separate users), concurrent sessions and transaction failures, real backup/restore with synthetic data, security review, load, operational staging and business acceptance. Do not report these as completed.

## Evidence log template
Date UTC/CET | full SHA | environment | command/workflow URL | exit/conclusion | scope | failure/limitation | next action.
2026-12-02 | 080d6da66a17768b9523778df39085916b453814 | GitHub Actions | run 46916663844 | success | backend/frontend/Compose config | older phase only | exact-head gate.
2026-12-02 | 751b3702a6232c261f451d36684e75fcb750d99e | GitHub read-only | workflow/status queries | no runs/statuses | current-head CI | no local Docker execution observed | run isolated checks.

## 4K.3 follow-up evidence (2026-12-02)
- Later observed green run [46933039070](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46933039070) on efdbcc801eb6d14926ada367b07c4925ea0be623 (18:22 CET): backend (including check/migrate/drift/tests), frontend build and development Compose config passed. Intermediate 4J, not the current gate. Compared 53694e55b9b626da54a93a71a637e193662100b1: 28 commits ahead; no exact-head runs/statuses. Old successful runs cannot validate later code.
- Independently reproduced Python JSON accepting escaped NUL, lone surrogate (UTF-8 encoding fails), and NaN. Shared core.admin_views.body now rejects nonrepresentable strings/keys, nonfinite floats and decoder recursion failures before domain writes. Added synthetic receipt endpoint regressions for atomic rejection and valid supplementary Unicode. Full Django/PostgreSQL tests remain unexecuted here.
- CI Compose job now validates both configurations, runs the isolated backend/frontend containers with separate exit statuses and always cleans only the run-specific project. No local or current-head workflow execution confirmed. Recheck exact SHA and all jobs; no gate promotion until observed. GitHub settings endpoint unavailable, no Docker/PostgreSQL/Django installed and git DNS failed locally.

- Standalone parser experiment: initial check failed on deep nesting; added explicit decoded depth bound (32, root=0). Rechecked transcribed function using Python and a mock ValidationError: 11 invalid cases rejected and 4 valid cases accepted, 15/15. Cases included NUL, lone surrogates, nested key, NaN, Infinity, exponent overflow, deep nesting, non-object, invalid UTF-8, oversized input and depth boundary; valid Czech/supplementary Unicode, normal nested data, empty object and allowed depth. Django/database endpoint suite and CI remain pending.

Latest observed CI evidence at end of this review: [run 46933198972](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46933198972) on a61e9f2b0099958e0fd55e4f1ff6872c05a239d0 (2026-12-02 18:24 CET, intermediate 4J), all backend/migrations/tests, frontend and development Compose config jobs successful. Compare to code HEAD a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f: 17 commits ahead. Later runs 46934062333 and 46934475847 were cancelled; cause not verified. Exact code-head push/PR runs and combined status empty. V-4K remains BLOCKED. This evidence-only update does not alter application code.

## V-4K evidence update — 2026-12-02
- Blocking tracker: [issue #3](https://github.com/TechSite-Solutions/Betonarka-Manager/issues/3).
- Latest observed fully green intermediate run [46933202626](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46933202626) at c87789533822016e063135c1b49a8627765113db (backend, frontend, Compose config).
- Later [run 46934475847](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46934475847) at cc2e79c3f6deb14f9911fa452517f080a8dda15a: frontend and Compose config success; backend marked cancelled, but its [raw log](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46934475847/job/143652203084) records successful migrations, 109 tests in 29.721s and OK, including Decimal/Unicode and batch void regressions. Not a fully green workflow. Two earlier frontend build failures contained TS2322 (canCorrect prop mismatch), resolved by subsequent green run. Cancellation cause not confirmed.
- Checked source at 746e7b745d79fb77e6b48e17ff88488416373dd1: transcribed shared body parser executed on Python 3.13.5 with mocked ValidationError, 20/20 passed (14 rejected, 6 accepted, including max payload/depth, Unicode and nonfinite numbers). This is limited isolated logic evidence, not Django integration.
- Local Windows validation script now requires a clean Git working tree and prints exact SHA before running; cleanup is attempted only after isolated execution starts. PowerShell/Docker execution not available here. No new business module. Current full gate still BLOCKED; exact-head results required. Close issue #3 only after evidence and review.

## Latest evidence — supersedes older gate summaries (2026-12-02)
- [Run 46934534147](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46934534147) on 751b3702a6232c261f451d36684e75fcb750d99e completed successfully: backend, frontend and development Compose config. [Backend log](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46934534147/job/143652415345): 109 tests in 28.371s, OK. Django check, migrate and migration drift all passed. Earlier missing-run queries were observations at those times, not current facts. No isolated Compose execution in this run.
- Git compare 751b3702a6232c261f451d36684e75fcb750d99e...75231305f7c1a9372bcc291cb51c60ee79869b5e: application diff only shared admin JSON parser and receipt test; workflow/PowerShell and documentation changed. Exact reviewed HEAD push/PR runs absent. V-4K remains BLOCKED.
- Repeated locally on Python 3.13.5: transcribed current body() with mock ValidationError and SimpleNamespace request; 20/20. Rejected NUL, lone high/low surrogate (including nested key), NaN, both infinities, exponent overflow, nesting 32/1200, array/scalar roots, invalid UTF-8, oversized input and malformed JSON; accepted Czech, valid surrogate pair, nested data, empty object, nesting 31 and exact 16000 bytes. This is limited logic evidence; no Django imports, database, Docker or PowerShell execution.
- Local command checks: docker, psql, pg_ctl, pwsh absent; Django/psycopg absent; git ls-remote failed DNS. Connector has no workflow dispatch operation. Do not close issue #3 until current-head validation is observed; no need to change application code just to seek a new run.
