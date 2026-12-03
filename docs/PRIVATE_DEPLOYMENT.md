# Private deployment boundary (updated 2026-12-02)

Repository is PUBLIC. Do not commit real plant/customer/employee data or secrets. Public gh-pages demo is separate; no actual ERP deployment is authorized. This replaces the outdated private-repository assumptions. The static planner is browser-local and cannot synchronize users; a private access gateway alone does not provide shared storage.

ERP development uses localhost-only Docker Compose, Django/PostgreSQL and React. Follow [ERP-DEVELOPMENT](ERP-DEVELOPMENT.md) and [TESTING](TESTING.md). Do not expose Vite/Django development servers. No production credentials or configuration are supplied here.

Production candidate only after roadmap S-01/S-02 and owner approval: private authenticated HTTPS service with production application server, restricted database network, least-privilege DB roles, secret management, validated tenant/plant permissions, MFA/recovery, CSRF/cookie/proxy settings, backups encrypted and restore tested, monitoring and incident procedures, protected audit export, retention policy, verified migrations and rollback. Validate all ingress paths including previews and direct host access. Cloudflare Access or equivalent may add an edge control but is not a substitute for application authorization. Choose hosting and security policy with owner; no deployment performed.

See [ROADMAP](ROADMAP.md) and [PROJECT_STATUS](PROJECT_STATUS.md) for gates; public demo instructions in [GITHUB_PAGES_DEMO](GITHUB_PAGES_DEMO.md).
