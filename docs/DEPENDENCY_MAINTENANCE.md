# Dependency maintenance — Betonarka-Manager

## Branch-aware activation

The public repository currently keeps the static Czech planner on `main`, the ERP application on `feature/erp-foundation`, and the synthetic public demo on `gh-pages`. The latter must not be changed or deployed as part of dependency maintenance.

GitHub reads `.github/dependabot.yml` from the default branch. The configuration PR must therefore be reviewed and merged into main separately from the ERP CI PR. Merge the reviewed ERP CI changes first so Dependabot PRs targeting the ERP branch run the four existing validation jobs. Do not merge the ERP feature into main just to enable Dependabot.

| Ecosystem | Directory | Target branch | Schedule | Version PR limit |
|---|---|---|---|---|
| GitHub Actions | / | main | Wednesday 07:00 Europe/Prague | 1 |
| Python | /backend | feature/erp-foundation | Monday 07:00 | 3 |
| npm | /frontend | feature/erp-foundation | Tuesday 07:00 | 3 |
| GitHub Actions | / | feature/erp-foundation | Wednesday 07:00 | 2 |
| Docker Compose | / | feature/erp-foundation | Monthly | 1 |

React, React DOM and their typings are grouped. Minor/patch Vite and TypeScript updates are grouped separately. Django, DRF, psycopg and cryptography are independently reviewable. Docker runtime major upgrades are excluded from routine version proposals and require a planned migration. No automatic merging, production deployment or database migration is authorized.

## Review and validation

- Require exact-head successful checks and human review. For ERP: backend Django system checks, migrations and migration drift, authorization/tenant isolation and business tests; React TypeScript build and legacy parser tests; isolated Compose backend/frontend; authenticated synthetic Chromium acceptance.
- Check Python dependency consistency with pip check and npm dependency consistency with npm ls --all. Review security advisories, including a pip-audit scan in a disposable environment and npm audit against the resolved dependency tree. Investigate audit findings rather than using automatic forced fixes.
- Review Django/DRF changes for authorization, CSRF, tenant isolation, serialization, monetary Decimal values and audit integrity. Review cryptography/pyotp changes for MFA and key compatibility. Review PostgreSQL/psycopg changes for transactions, constraints, concurrency and backup/restore. Review React changes for Czech UI, planner and browser acceptance.
- Retain Python 3.12, Node 22 and PostgreSQL 17 compatibility unless a separate upgrade plan is approved. For Compose updates check both manifests and align the native CI service image/runtime when relevant. Never run validation against real customer data or production credentials.
- No npm lockfile is currently tracked; Python requirements are bounded ranges. Create reviewed locks in a separate task, then use reproducible npm ci / Python installs across CI and local development. Until then an unchanged manifest does not prove an unchanged resolved dependency tree.
- GitHub Actions version updates cover action references, not all embedded tool versions or service images. Playwright and native CI runtime versions require separate review. Verify both custom-named Compose files appear in the first Dependabot job; do not assume detection before observing it.
- Revert the dependency PR if necessary and rebuild the previous tested environment. Database major upgrades require a separately rehearsed backup/restore and migration plan.

## Settings and transition

In Settings > Security and quality > Advanced Security verify Dependency graph, Dependabot alerts and Dependabot security updates; check the initial update jobs and actual PR targets. Do not enable a paid feature without approval. The repository is public; use only synthetic data and keep real customer/employee data, exports, keys and credentials out of GitHub.

Security updates/alerts are based on the default branch; the ERP target-branch entries provide **version updates only**, not full automatic ERP security coverage. Until ERP is promoted, use the manual audit procedure above. Once ERP is merged, remove the ERP target-branch fields and consolidate the duplicate GitHub Actions entries in a reviewed change; verify alerts and security PRs cover both manifests on main.

Recommended branch protection: require pull requests and exact-head passing checks for main and feature/erp-foundation, no automatic merge. This is a separate repository-settings change; the existing main and gh-pages freeze remains in force. Do not make workflow path-filtered checks mandatory globally without adjusting their triggers.

References:
- https://docs.github.com/en/code-security/concepts/supply-chain-security/about-the-dependabot-yml-file
- https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference
- https://docs.github.com/en/code-security/tutorials/secure-your-dependencies/customizing-dependabot-prs
