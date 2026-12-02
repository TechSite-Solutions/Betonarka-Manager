# O-01E.3b — registered sources and visible provenance

O-01E.3b adds an immutable organization-wide source registry, separate `orders.legacy_sources.manage` grant (all-plant membership), normalized unique label, server-issued namespace for new sources and explicit adoption of namespaces already present in immutable origins. Registration is atomic with a redacted audit and same-author exact request replay. New draft previews/saves require a registered source; an exact replay of an already saved older request remains available. Czech source selection replaces free UUID entry. Order detail exposes scoped provenance and preserves it through normal authorized cancellation; cancellation never releases source identity.

O-01E.3a automated gate observed at `20d82d3f15c042f6915618f3c5a1ae35b972a323`: [run 46981392890](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46981392890), all three jobs/steps successful. Native backend 155/155 in 47.927s (job 143823130100), isolated backend 155/155 in 43.934s (job 143823130674), six parser tests in each frontend build (native frontend job 143823130615); check, migrate, drift, both Compose configurations and isolated cleanup passed; isolated exits 0/0. PR run 46981407895 also reports success.

## Operator flow
1. Open a synthetic v3 backup, review one valid concrete-only row and manually map current records as before.
2. Select a registered planner source. Only an authorized source manager can register another planner. Check all registry pages first; never register a new source for each backup.
3. For an older namespace shown as awaiting registration, adopt that exact namespace after review. The previous immutable origins are retained unchanged.
4. Review delivery/current price and explicitly save a draft. The order card shows source, importer/time and optional identity details.
5. To cancel an unconfirmed eligible draft, use existing explicit status editing with a reason. Existing order/reservation/production restrictions apply. Origin remains; a retry returns current order status, never a new order.

## Implementation and boundaries
Backend: orders/legacy_sources.py, LegacySource model and migration 0006, legacy_draft registration guard, order detail provenance; core permission and URL registration. Frontend: LegacySourcePicker, permission propagation through LegacyPreview/LegacyMappingReview/LegacyDraftTransfer, order provenance and Czech grant label.

Sources have immutable organization/namespace, normalized unique label and unique request identity. Registration and transfer share the existing organization row lock, audited transaction and request replay design. Old origins are found by organization+namespace and are not rewritten. No file contents, raw row IDs, contact/address data or prices are sent during source registration. Label/reason must be nonpersonal operator metadata. Source hash remains pseudonymous, not anonymized.

No destructive rollback endpoint. Migration adds only the registry; prior evidence stays valid but cannot authorize a new transfer before explicit registration. Do not reverse a populated registry migration or return to an application version that accepts arbitrary namespaces. Preserve source, origin, order and audit backups together; disaster recovery remains a separate release gate.

Registration is a human identity attestation, not proof of authenticity. Different labels/registered namespaces, changed row IDs and semantic aliases can still evade deduplication. No source rename/delete/merge/deactivation, automatic batch undo, historical fulfillment, full service import, inventory or financial posting. Prior origins are never rewritten or auto-certified. Browser acceptance and Windows helper issue #3 remain pending; general concurrency/load and production acceptance are separate from the two new PostgreSQL concurrency regressions. Main/gh-pages remain frozen; no merge or deployment.

## Validation
O-01E.3b automated gate VERIFIED at `d290b538dc11a8ce1e451f0473e6220d4f66dfb4`: [run 46983655911](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46983655911), all jobs/steps successful. Native backend 161/161 in 51.452s (job 143831345618), isolated backend 161/161 in 34.472s (job 143831345053); all four new registry/provenance regression methods and both real PostgreSQL concurrency tests passed in both environments. Six of six parser tests per build, TypeScript/Vite (native frontend job 143831345477), Django check/migrate/drift, both Compose checks and isolated cleanup passed; isolated exits 0/0.

First unfinished task: O-01E.3c synthetic browser acceptance for registration/adoption, source selection, transfer, interrupted-response retry and cancellation, plus explicit design of source correction/reconciliation. Browser acceptance is not yet observed. No bulk import, source correction or deployment is authorized by the automated gate.
