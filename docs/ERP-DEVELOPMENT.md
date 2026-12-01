# Vývoj ERP — Phase 0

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
docker compose --env-file .env.erp -f docker-compose.erp.yml exec backend python manage.py test config -v 2
docker compose --env-file .env.erp -f docker-compose.erp.yml exec frontend npm run build
docker compose --env-file .env.erp -f docker-compose.erp.yml down
```
Příkaz down bez -v zachovává databázový svazek. Neodstraňujte data příkazem down -v bez zálohy.

## Stav
Minimální scaffold: Django settings, PostgreSQL, health endpoint and tests, React TypeScript Czech status page, Compose, CI. Not yet implemented: business data models, authentication endpoints, tenant authorization, audit, module registry, data migration, production deployment. Dependency ranges are not a lockfile; pin verified versions before a release. Review CI before merge. No real data.

## Phase 1
Implement custom user model before importing real data, organization and plant models, invitation and membership, scoped roles and delegation, audit, module registry, and negative permission tests. If the empty Phase 0 DB has default Django users, recreate only the disposable development DB before initial custom-user migration; never discard real data. Then connect the Czech planner through authorized API, preserving legacy JSON compatibility with a reviewed migration preview.
