# Database source index

Actual model class names verified at source baseline 751b3702a6232c261f451d36684e75fcb750d99e. This is a navigational index, not an exhaustive field-level schema or migration guarantee. Django models and migrations are authoritative; regenerate/check diagram on model changes. PostgreSQL 17 development; never expose or commit data.

| Domain / source | Actual models | Logical relationships |
|---|---|---|
| [core](../backend/core/models.py) | User, Organization, Plant, Membership, Grant, ModuleState, AuditEvent, Invitation, PlantAccess, AuthThrottle, MFADevice | Organization owns plants and memberships; membership scopes grants and plant access; user account separate from business owner; audit append-only guard. |
| [crm](../backend/crm/models.py) | Customer, Contact, Site, InternalNote, CommercialTerms | Customer contacts/sites/notes and commercial terms within tenant. |
| [catalog](../backend/catalog/models.py) | Product, PriceRevision, Calculation | Stable SKU/unit; base/customer price revision; saved calculation snapshots. |
| [orders](../backend/orders/models.py) | Order, PlannerItem, PlannerPreference, LegacyDraftOrigin, LegacySource | Saved calculation linked one-to-one; organization/plant delivery and confirmation metadata. |
| [transport](../backend/transport/models.py) | Resource, Trip | Plant mixer/driver/pump; order trips and actual execution. |
| [inventory](../backend/inventory/models.py) | Storage, Movement, Supplier, PurchaseReceipt, ValuationEvent | One logical warehouse per plant, internal storage places; immutable movement, linked purchase receipt; valuation per plant/SKU. |
| [production](../backend/production/models.py) | RecipeRevision, ProductionJob, MaterialReservation, ProductionBatch, BatchInput, BatchVoid | Job links order and recipe; reservations planned; batch input links actual movements; narrow void compensates. |

Read each app migrations directory for constraints/triggers and dependencies. Current migrations through core 0004, crm 0002, catalog 0002, orders 0002, transport 0002, inventory 0003, production 0004. See ERP-DEVELOPMENT for historical migration caveats (Phase 0 user model incompatible with direct unreviewed upgrade). Always migrate a disposable database first; preserve existing volumes; no destructive reset. No current production schema or real data.

I-01A adds production.JobClosure (one-to-one job, expected version, request ID, immutable planned/produced snapshots, author/time/reason; partial quantity constraint, append-only DB trigger) via production migration 0005_job_closure. Additive only; do not roll back populated closure tables destructively. Migration execution/drift still pending.

I-01B.1 adds BatchWasteObservation via production 0006_batch_waste_observation, one-to-one protected batch, Decimal positive quantity, immutable trigger, evidence/author/reason/version/request. Service enforces batch cap and plant-wide duplicate reference/request under organization lock. Additive migration not yet executed. No destructive rollback after observations exist; backup/restore review required.

I-01B.1 migration 0006 verified in run 46951516179. I-01B.2a adds RawWasteObservation via production 0007_raw_waste_observation: protected plant/storage/author, measured quantity/unit, reference/request uniqueness per plant, append-only trigger and positive/unit constraints. No ledger FK or automatic posting. Service validates storage plant and material unit. New migration not executed yet. Never destructively roll back populated observations; backup/restore review required.

I-01C.1 adds transport.TripReturnObservation via 0003_return_observation, one-to-one protected Trip, Decimal measured quantity and discrepancy snapshot constrained 0 <= quantity <= positive discrepancy, version/request, reference/reason/author/time and append-only trigger. Plant-wide duplicate guard in service under organization lock. Migration not yet executed. No destructive rollback after observations exist; backup/restore review required.

I-02B.1: inventory.PurchaseCorrectionEvidence via 0004_purchase_correction_evidence. Protected one-to-one PurchaseReceipt, kind-dependent nullable Decimal fields with DB shape constraint, unit snapshot, source document/line, request ID, author/time/reason, append-only trigger. Supplier-wide source/reference checks under organization lock; no additional stock/valuation relationship or mutation. Additive migration not executed yet; no destructive rollback after evidence exists without backup/review.

I-03A-direct: production.DirectCostEvidence via 0008_direct_cost_evidence. Protected plant/order links, category/positive amount constraints, unique plant/source/document/line and plant/request_id, order version, author, reason/time; append-only trigger. No stock/valuation link. Additive migration not executed yet; no destructive rollback after evidence exists without backup/review.

I-03C.2: production.SharedCostEvidence via 0009_shared_cost_evidence; protected plant, category and positive Decimal amount checks, period_end > period_start, unique plant/source/document/line and plant/request_id, actor/time/reason, append-only trigger. Cross-registry checks with DirectCostEvidence in both service paths under organization lock. Additive migration not executed yet; no destructive rollback after evidence exists without backup/review.

O-01A: orders.PlannerItem via 0003_planner_item. Protected plant/author/updated_by, date/kind/priority/text, closed flag, version, unique plant/request_id, creation fingerprint, timestamps, plant/date index and kind/priority/version checks. Mutable current item only through version-checked service; append-only core audit records metadata and text_changed, not old note text. Additive migration not executed yet; back up before rollback; no delete API.

O-01D.1: orders.PlannerPreference via 0004_planner_preference; unique organization/user, nullable plant FK SET_NULL, mode/status enum constraints, positive version, updated_at. Own UI settings only, mutable via scoped version-checked service; no order relationship. Additive migration not executed yet.

O-01E.3a: orders.LegacyDraftOrigin via 0005_legacy_draft_origin, protected organization/order/author, one-to-one order, namespace UUID, source key SHA-256, request UUID, review fingerprint, created_at; unique organization/namespace/source_key and organization/request_id, append-only trigger. Transactional with standard Calculation and Order service creation. No destructive rollback after imported drafts exist; cancellation retains identity. Additive migration not executed yet.

O-01E.3b: additive orders migration `0006_legacy_source` creates LegacySource with organization/namespace, normalized label and request uniqueness, author/time and replay fingerprint. UPDATE/DELETE rejected by append-only PostgreSQL trigger. Logical origin-to-source relation uses organization+namespace; existing origins have no registry FK and remain valid unregistered evidence. No origin rewrite, backfill, automatic registration or deletion. First register known prior namespaces explicitly before new transfers. Preserve registry/origin/audit backups together; rolling back application must not re-enable arbitrary namespaces. Do not reverse populated migration or drop records as an operational undo.

O-02B.2 migration 0004_trip_planned_product: nullable protected FK Trip.planned_product, no backfill; only new bookings assign planned grade. Roll back application without dropping populated column; reverse only with explicit approved backup/recovery. No historical or production ledger mutation.
