# Current project checkpoint

Updated 2026-12-02 (Europe/Prague). Reviewed ERP source and validation-script baseline `8d6c90eee948ae02723b6aef6ecdc22b16dcf6bb`; subsequent documentation-only commits do not change that implementation. Draft [PR #2](https://github.com/TechSite-Solutions/Betonarka-Manager/pull/2). Always check current branch HEAD and compare source before continuing.

| Area | Source implementation | Verification |
|---|---|---|
| 0–1E: scaffold, accounts, permissions, invitations, audit, MFA | Present | Included in green 4K.2 suite; production security incomplete |
| 2A–2D: CRM, commercial terms, product catalog, price snapshots | Present | Included in green 4K.2 suite; full portal/credit/advanced pricing pending |
| 3A–3E: orders, weekly dispatch, transport reservations/execution, optional Mapy preview | Present | Included in green 4K.2 suite; browser/concurrency and full logistics pending |
| 4A–4G: inventory, recipes, reservations, measured batches, one warehouse, purchases, planned costs | Present | Included in green 4K.2 suite |
| 4H–4J: moving average valuation, actual material costs, conservative void | Present | Included in green 4K.2 suite |
| 4K/4K.2: isolated validation and input/Decimal fixes | Present | GitHub backend, frontend and development Compose config green; isolated Compose execution not evidenced |
| 4K.3: shared JSON validation, new regression and CI/PowerShell changes | Present | Full backend/frontend and isolated Compose green at 4K.3 SHA; identical application at reviewed HEAD |
| Financial documents, complete cost, portal, analytics, external imports, production deployment | Planned/partial prerequisites | Not accepted |

## Current gate: V-4K — PENDING exact-head evidence (4K.3 application verified)

- **Latest fully green CI:** [run 46934534147](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46934534147), SHA `751b3702a6232c261f451d36684e75fcb750d99e`, started 2026-12-02 18:46 CET. All three jobs successful. Backend raw [log](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46934534147/job/143652415345): 109 tests in 28.371s, OK; migrations and drift check passed. Includes 4K.2 regression tests. This supersedes earlier reports that only 4G/intermediate 4J had fully green CI. The older Compose job checked development configuration, not isolated execution.
- Compared green SHA to reviewed baseline `75231305f7c1a9372bcc291cb51c60ee79869b5e`: application changes limited to backend/core/admin_views.py (shared JSON parser) and backend/inventory/tests.py (regression); validation tooling changes .github/workflows/validate-erp.yml and scripts/validate-erp.ps1; remaining changes documentation. No frontend or database migration changes in that comparison.
- Repeated standalone Python 3.13.5 check using transcribed current body() and mocked Django ValidationError: 20/20 (14 rejects, 6 accepts), including 31/32 nesting, exact/over 16000 bytes, valid Czech and supplementary characters, invalid Unicode and nonfinite numbers. Not an imported Django function or endpoint/database test.
- Exact reviewed HEAD push/PR workflow runs were not returned. Local shell has no Docker, PostgreSQL, Django or PowerShell, and git cannot resolve github.com. No available connector action dispatches a new workflow. Cause of absent runs not verified. Do not retry older jobs as a substitute for current-head validation.
- [Issue #3](https://github.com/TechSite-Solutions/Betonarka-Manager/issues/3) is open. Execute current-head clean-checkout Windows validation or observe equivalent full exact-head CI, record SHA, counts, exit statuses and cleanup. No new business module until V-4K passes; no merge or deployment. See [TESTING.md](TESTING.md).


## Latest verified evidence — 2026-12-02 19:50 CET review
[Run 46940674828](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46940674828) on `a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f` (started 19:29 CET) completed SUCCESS for all three jobs. [Backend](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46940674828/job/143674395052): 110 tests in 29.052s, OK, Django check, migrate and migration drift passed; new malformed JSON regression passed. [Frontend](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46940674828/job/143674395638): TypeScript/Vite build passed. [Compose](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46940674828/job/143674395575): both configuration checks, isolated backend 110 tests in 19.291s OK, isolated frontend build, exit codes 0/0 and cleanup passed. Compared `a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f` to reviewed HEAD `8d6c90eee948ae02723b6aef6ecdc22b16dcf6bb`: ONLY docs and scripts/validate-erp.ps1 differ; application source, migrations, tests, CI workflow and Compose files are identical. Therefore Phase 4K.3 application and isolated Linux CI suite are verified at the tested SHA and unchanged at reviewed HEAD. The Windows-specific clean-checkout/SHA script change remains unexecuted, and no exact reviewed-head run was returned; strict V-4K exact-head gate stays pending, not a known code failure. No new application changes. Do not equate historical failure notifications with the current source.

Reported screenshot TS2322 Production.tsx:86, missing canCorrect prop: current Production.tsx passes a boolean to ProductionJobs.tsx (declares canCorrect:boolean) and forwards it to ProductionBatches.tsx (declares canCorrect:boolean). Both frontend builds above passed; screenshot has no SHA, so exact historical run cannot be identified. No redundant code fix required. Main/gh-pages remain untouched.

## Next work after gate
I-01 remains PLANNED. [I-01-DESIGN.md](I-01-DESIGN.md) contains a proposed implementation sequence and acceptance scenarios; no production code or migration has been added and business policies are not assumed approved. First task after validation is I-01A partial job closure; physical waste and returned material are separate follow-ups. See [ROADMAP.md](ROADMAP.md).

Branch boundaries: main cc38d2541826c3cf2447080feca357a0e3b69f6b = static planner; gh-pages 35a6cca44bcb3688e8dcb9ef8a61c7a129be212c = public demo; feature/erp-foundation = ERP; feature/czech-interface = legacy Czech localization. Demo URL https://techsite-solutions.github.io/Betonarka-Manager/. Repository is public, synthetic data only.

Open inputs: REQUIREMENTS, DECISIONS and I-01-DESIGN. No production authorization. No confirmed live ZEMAN/FLOWii credentials, recipes, stock, prices, tax/legal configuration or employee evaluation policy. Preserve unknown as unknown.

Update this current checkpoint after each task: date, checked SHA, current task, scope, observed evidence, limitations, next task and branch invariants. Append historical evidence to TESTING/CHANGELOG, not contradictory current checkpoints.
