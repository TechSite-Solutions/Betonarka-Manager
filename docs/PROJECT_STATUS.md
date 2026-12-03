# Current project checkpoint


## 2026-12-03 — O-01E.3c continuation checkpoint
Exact inspected HEAD `e617bdf4abb95c61fa19400a8034626eb0ed468f`: [run 46984226189](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46984226189) completed successfully, all backend/frontend/Compose steps successful. Native backend 161/161 in 41.615s (job 143833406429); isolated backend 161/161 in 45.822s (job 143833406362), six parser tests per build, TypeScript/Vite, migrations/drift, Compose checks and cleanup; isolated exits 0/0. Companion run 46984214670 reports success. This is actual log evidence at the inspected SHA, not browser acceptance.
[O-01E.3c browser matrix and correction proposal](O-01E3C-ACCEPTANCE-DESIGN.md) prepared from inspected source. All B01–B14 PENDING; browser runtime not available in this session, no browser execution, no application changes, no new business phase. Correction/reconciliation policy proposed only, not approved. First unfinished gate remains O-01E.3c. No merge/deploy; preserve main and gh-pages.

### Prior checkpoint

2026-12-02 — O-01E.3a and O-01E.3b automated VERIFIED; browser acceptance pending. Draft PR #2.

O-01E.3a automated gate observed at `20d82d3f15c042f6915618f3c5a1ae35b972a323`: [run 46981392890](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46981392890), all three jobs/steps successful. Native backend 155/155 in 47.927s (job 143823130100), isolated backend 155/155 in 43.934s (job 143823130674), six parser tests in each frontend build (native frontend job 143823130615); check, migrate, drift, both Compose configurations and isolated cleanup passed; isolated exits 0/0. PR run 46981407895 also reports success.

O-01E.3b adds an immutable organization-wide source registry, separate `orders.legacy_sources.manage` grant (all-plant membership), normalized unique label, server-issued namespace for new sources and explicit adoption of namespaces already present in immutable origins. Registration is atomic with a redacted audit and same-author exact request replay. New draft previews/saves require a registered source; an exact replay of an already saved older request remains available. Czech source selection replaces free UUID entry. Order detail exposes scoped provenance and preserves it through normal authorized cancellation; cancellation never releases source identity.

O-01E.3b automated gate VERIFIED at `d290b538dc11a8ce1e451f0473e6220d4f66dfb4`: [run 46983655911](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46983655911), all jobs/steps successful. Native backend 161/161 in 51.452s (job 143831345618), isolated backend 161/161 in 34.472s (job 143831345053); all four new registry/provenance regression methods and both real PostgreSQL concurrency tests passed in both environments. Six of six parser tests per build, TypeScript/Vite (native frontend job 143831345477), Django check/migrate/drift, both Compose checks and isolated cleanup passed; isolated exits 0/0.

First unfinished task: O-01E.3c synthetic browser acceptance for registration/adoption, source selection, transfer, interrupted-response retry and cancellation, plus explicit design of source correction/reconciliation. Browser acceptance is not yet observed. No bulk import, source correction or deployment is authorized by the automated gate.

Registration is a human identity attestation, not proof of authenticity. Different labels/registered namespaces, changed row IDs and semantic aliases can still evade deduplication. No source rename/delete/merge/deactivation, automatic batch undo, historical fulfillment, full service import, inventory or financial posting. Prior origins are never rewritten or auto-certified. Browser acceptance and Windows helper issue #3 remain pending; general concurrency/load and production acceptance are separate from the two new PostgreSQL concurrency regressions. Main/gh-pages remain frozen; no merge or deployment.
