# ERP dependency audit and lock baseline

## 2026-12-21 — Dependency maintenance (separate from product roadmap)

Dependabot activated through PRs #5 and #6; default-branch config is live.
Five update ecosystems/targets ran successfully; eight automated PRs #7–14
were observed. #7–13 had green individual CI, #14 failed frontend and
isolated Compose with TS2882 CSS side-effect import errors. No dependency
upgrade accepted; keep Django 5.2 LTS / Node 22 / PostgreSQL 17 boundaries
and review major upgrades separately. ERP baseline
`e3b19bfac8eecb766c4f4761dac866774720b8a0` passed CI
[50802749610](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/50802749610).
New read-only dependency-audit workflow resolves clean Python 3.12 and
Node 22 environments, audits all resolved packages, exports JSON results
and candidate locks as artifacts; no automatic fix, install-policy change,
or deployment. Exact new-head audit and application CI pending. Lock
candidates are NOT committed runtime locks; review Linux/Windows
compatibility, audit findings, and reproduce full CI using reviewed locks
before enforcement. See [DEPENDENCY_AUDIT.md](DEPENDENCY_AUDIT.md).
The product roadmap/gate remains unchanged. No demo modifications.


## Workflow contract

`.github/workflows/dependency-audit.yml` runs on PRs into the ERP branch
or main (when the ERP workflow exists in the PR), on pushes to the ERP
branch, and supports manual dispatch once present on the default branch.
It has contents-read permission, no persisted checkout credentials,
no production secrets and no auto-fixes. It audits runtime Python packages
and the complete npm dependency graph, including development packages.

Python: install declared dependencies in a clean Python 3.12 venv, check
consistency and export pip freeze. Run pip-audit 2.9.0 in a separate venv
against the pinned candidate without re-resolving dependencies.
The freeze is a platform-specific candidate, not a hash-verified lock.

npm: use npm ci with an existing lock, otherwise resolve a candidate lock
from package.json and install it without lifecycle scripts. Audit it at
the low severity threshold; capture full JSON. The existing ERP build and
Chromium jobs independently verify application compatibility.

Both jobs upload candidate locks, audit JSON and runtime versions for
14 days even if an audit fails. Missing reports, scanner errors, skipped
packages and vulnerabilities must be investigated; no forced upgrade or
suppression to obtain a green check. These reports are not an SBOM or a
complete security assessment.

## Acceptance sequence

1. Observe exact-head application CI and both audit jobs; inspect JSON and
   skipped entries. Review unresolved vulnerability IDs and fixes.
2. Adopt reviewed package-lock.json and Python pins in a separate PR;
   preserve supported runtime versions and original direct requirements.
3. Enforce npm ci and reviewed Python constraints in native CI, Docker,
   browser acceptance and local development. Validate Windows and Linux
   independently and verify migrations, tenant isolation, MFA and pricing.
4. Only then mark lock enforcement complete. No production migration or
   modification of main/gh-pages for this maintenance step.

References: https://github.com/pypa/pip-audit and
https://docs.npmjs.com/cli/commands/npm-audit.
