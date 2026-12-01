# Vývoj ERP — Phase 0 / Phase 1A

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

## Next: Phase 1B
Secure account invitations and owner/deputy administration API/UI; plant-scoped roles and delegation, audit browsing and export restrictions, module dependencies, security tests (including CSRF, concurrency and cross-tenant access), password reset, rate limiting, MFA and recovery review. Then integrate the existing planner through authorized APIs and reviewed migration preview. No deployment until production readiness review.
