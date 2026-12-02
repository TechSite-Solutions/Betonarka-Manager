# Validation and evidence

## Immediate gate V-4K
Last confirmed [run 46916663844](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46916663844), SHA 080d6da66a17768b9523778df39085916b453814, 2026-12-02 16:36 CET: backend, frontend and compose jobs success. Backend job includes Django check, migrate, migration drift and suite; compose job checks configuration (not full application runtime).
Baseline 751b3702a6232c261f451d36684e75fcb750d99e: no push/PR workflow runs or combined status returned. Cause unknown. Current gate NOT passed. Documentation-only changes are not a new successful test.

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
