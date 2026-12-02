# Autonomous continuation / Start here

Repository TechSite-Solutions/Betonarka-Manager, branch feature/erp-foundation, draft PR #2. Public synthetic-only repository; main and gh-pages frozen. Product Betonarka-Manager, ZEMAN external read-only integration target. Current checkpoint 2026-12-02.

## Read order
1. [Agent rules](../AGENTS.md)
2. [Project status](PROJECT_STATUS.md)
3. [Requirements](REQUIREMENTS.md) and [Decisions](DECISIONS.md)
4. [Roadmap](ROADMAP.md), [I-01 design](I-01-DESIGN.md), [implementation checkpoint](I-01A-IMPLEMENTATION.md)
5. [Testing](TESTING.md), [architecture](ERP-ARCHITECTURE.md), [development log](ERP-DEVELOPMENT.md)
6. [Database](DATABASE.md), [API](API.md), [deployment boundaries](PRIVATE_DEPLOYMENT.md), [demo](GITHUB_PAGES_DEMO.md)

## First unfinished task
O-01E.1-legacy-preview automated gate verified at 4152e2579a888556643c1632f545bb05785a5134: [run 46978918965](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46978918965), all three jobs/steps success; backend 151/151 in 35.850s (job 143814150641), isolated 151/151 in 45.710s (job 143814151143), both frontend builds with six of six parser tests (native job 143814150246), check/migrate/drift, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46978903157 reports success. Corrected repeat-order gate previously verified at 7499a7fd4bc76856ac16c3cd20410263166dbfff. Windows helper and browser/concurrency acceptance remain open.

O-01E.2-mapping-review implemented in source only: from a structurally valid legacy row, explicitly choose accessible plant and search/select current customer and active concrete product in m³ using existing directory/catalog search. Read-only CSRF-protected POST with strict six-field allowlist (selected IDs, date/time, decimal quantity string, confirm_review_only=true); orders.view/write and existing calculation access, plant scope, organization lock, current customer/product/price/quantity and local time/DST validation. Existing default-price calculation in memory only, current net price for concrete alone, not full order cost. Compare existing same-plant, same-customer, exact scheduled-time ERP orders (all statuses including cancelled), flag exact same product/quantity line; cap 100 candidates, reject overflow. Not proof of duplicate identity; no automatic matching, import, saved calculation or mutations. Czech per-row UI with explicit searches and review confirmation; whole backup remains browser-local; chosen identifiers/date/time/quantity and manually entered search terms sent to authorized ERP server, not legacy raw ID/address/contacts/notes/status or whole file. Existing six parser tests retained; two added backend regression methods, expected 153 backend tests plus six parser tests per build, not observed. No new migration or permission.

No actual import or durable identity ledger, cross-file deduplication, source namespace, transactional draft-only staging or rollback implemented. Exact-time comparison misses changed dates, customers, plants and other semantic duplicates; even an exact line match does not prove identity. The review does not certify price for pump/transport/fraction/services, delivery, historical quantities or state, or authorize import. Legacy JSON number precision remains bounded by parsed JS representation and pricing service accepts max six integer digits/three fractional. Manual browser review and actual concurrent-session acceptance remain open. I-01/I-02 settlement/posting and I-03 actual allocation/full cost/profit remain policy-blocked. No real data, merge/deploy. Preserve main and gh-pages.

Read [O-01E.2 implementation](O-01E2-IMPLEMENTATION.md). Inspect actual HEAD and run exact current-code validation before further implementation. Expected 153 backend tests and six parser tests per frontend build, not observed. After green gate, continue O-01E.3 stable identity and draft-only staging design. No unreviewed import posting. Windows helper issue #3 remains open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
