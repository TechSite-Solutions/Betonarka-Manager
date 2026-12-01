# Vývoj ERP — Phase 0 / Phase 1A / Phase 1B / Phase 1C / Phase 1D

## Lokální spuštění (pouze vývoj)
Původní plánovač spustíte beze změny podle README.md. ERP je samostatný experimentální projekt na větvi feature/erp-foundation.

1. Nainstalujte Docker Desktop nebo Docker Engine s Compose.
2. Zkopírujte .env.erp.example do .env.erp a nahraďte obě hodnoty náhodnými tajnými řetězci. Soubor .env.erp nikdy necommitujte.
3. V kořeni repozitáře spusťte:

```sh
docker compose --env-file .env.erp -f docker-compose.erp.yml up
```

Otevřete http://localhost:5173. Stav databáze ověříte také na http://localhost:8000/api/v1/health/.
První spuštění vyžaduje internet pro stažení obrazů a balíčků. Backend automaticky aplikuje základní migrace Django. PostgreSQL není publikován na hostiteli. Webové porty jsou svázané s localhost. Vývojový server není určen pro veřejný provoz.

Testy:
```sh
docker compose --env-file .env.erp -f docker-compose.erp.yml exec backend python manage.py test config core -v 2
docker compose --env-file .env.erp -f docker-compose.erp.yml exec frontend npm run build
docker compose --env-file .env.erp -f docker-compose.erp.yml down
```
Příkaz down bez -v zachovává databázový svazek. Neodstraňujte data příkazem down -v bez zálohy.

## Stav Phase 1A
- Custom Django user, organization, plant, organization-wide membership and explicit grants; owner-protected mutations, audit records, and module state storage.
- Login/logout/session and organization detail API, CSRF, Czech login and organization overview.
- Initial migrations and tests. The business modules, plant-level permission scopes, invitations, employee administration UI, dependency-aware module activation, audit browser/export, login rate limiting, MFA and production deployment are NOT yet implemented. Module flags are stored but no business modules exist to enforce them. Audit is service-generated, not yet tamper-resistant at the database level.
- PostgreSQL 17 in development. Existing Phase 0 databases used the default Django user model. Do NOT migrate such a database in place without a reviewed migration plan. Use a new disposable development database/volume for Phase 1A, preserving any existing volume. No real data.

## První majitel (pouze lokální důvěryhodný správce)
After starting a fresh development database:
```sh
docker compose --env-file .env.erp -f docker-compose.erp.yml exec backend python manage.py bootstrap_organization --username demo-owner --organization "Demo betonárna"
```
Enter a unique strong password interactively. Sign in at http://localhost:5173. Do not share credentials. Organization owner is not a Django superuser. No public registration is exposed yet.

## Phase 1B — Správa systému (development only)
Organization-scoped administration API and Czech UI: list up to 200 employees, create a NEW local user account, owner-only membership change with reason, create plants, toggle future module configuration with prerequisite validation, browse audit events by actor/action with pagination. Deputies with members.manage can create ordinary employees without grants, not deputies or privileged accounts. Existing accounts cannot be attached by username. Blocking membership revokes organization access, not global identity. The owner cannot be disabled or demoted via this interface. Passwords are hashed and excluded from responses/audit. This local onboarding is superseded by invitations in Phase 1C; email verification and reset are still required. Use only synthetic data. Do not expose the development server.

## Phase 1C — Pozvánky a audit
- In Správa systému > Zaměstnanci > Pozvat zaměstnance, the owner (or authorized deputy for ordinary unprivileged staff) sets a username and permitted role/grants. The UI shows a single-use random code once, valid 24 hours. Deliver it privately to a verified employee; there is no email service yet.
- Employee opens the logged-out app, selects Mám pozvánku, pastes the code, chooses and confirms a private password, then signs in. Codes travel only in POST bodies, are hashed in storage, are omitted from subsequent listing and audit, and are redeemable only while the issuer still holds the necessary authorization. The owner can revoke pending invitations.
- Direct administrator-entered passwords via the old API are disabled by default; only explicitly enabled DEBUG test environments may use that path. No public registration or production password recovery yet.
- PostgreSQL migration 0002 adds a row-level trigger that rejects UPDATE/DELETE of audit events. This is a safeguard against ordinary application mutations, not protection against a privileged database administrator, TRUNCATE, or a compromised infrastructure. Independent protected archival and separate least-privilege DB roles remain required.
- Existing Phase 1A/B development databases can migrate forward to 0002. Preserve backups; do not drop volumes.

## Phase 1D — Rozsah betonáren a ochrana přihlášení
- The owner can assign all plants or a selected subset to each employee, including at invitation issuance. A newly invited employee without a selected plant sees none by default. Deputies may invite ordinary employees to selected plants but cannot grant all-plant access. Organization-level management grants require all-plant access; remove them before restricting the scope. The organization owner cannot be restricted. All scope changes are audited.
- Migration 0003 preserves existing membership visibility (all plants). Review and narrow old memberships manually. Pre-0003 pending invitations receive no plant access; pending invitations carrying organization-wide grants must be revoked and reissued with explicit all-plant access. No real data should exist in the development database.
- Organization detail now filters plants server-side. Future plant-specific business APIs must call require_plant_access and enforce the corresponding operation permission; the helper alone is not a full business authorization policy.
- Persistent PostgreSQL login throttling: 5 attempts per IP/username pair, 30 accepted attempts per IP per 10-minute fixed window; invitation acceptance has a separate IP bucket. Successful attempts also count. No raw IP or username stored in the counters. The application uses REMOTE_ADDR, not untrusted forwarding headers. Behind Vite or a reverse proxy, this may group users together; configure trusted edge rate limiting, client IP handling, and counter cleanup before production.
- Run tests after applying migration 0003. Use synthetic data only.

## Remaining Phase 1 gates
- Verified email invitations/delivery, password reset and MFA, production-grade edge rate limiting and counter cleanup, secure production hosting and recovery.
- Plant-scoped business-operation roles and delegation after domain modules are introduced; current plant scoping restricts visibility, with administrative grants organization-wide only.
- Separate restricted database runtime role, independent audit archive and retention policy; row UPDATE/DELETE guard is installed, not absolute tamper protection.
- Safe module dependency evolution and enforcement by actual business modules; flags are configuration only.
- Browser end-to-end testing and concurrency coverage, backup/restore, production security review.
- Preserve the original planner; integrate only after authorization and migration review.
