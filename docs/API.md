# API route index

Source: [backend/config/urls.py](../backend/config/urls.py), baseline 751b3702a6232c261f451d36684e75fcb750d99e. Generated route inventory; not OpenAPI or complete request/response contract. Inspect each handler and tests for HTTP method, payload, error, permission, scope and CSRF before integration. Session-authenticated default deny; health and explicit authentication endpoints are exceptions as defined in source. No external public API implied.

| Route | Handler |
|---|---|
| `api/v1/health/` | `health` |
| `api/v1/session/` | `views.session` |
| `api/v1/session/login/` | `views.sign_in` |
| `api/v1/session/logout/` | `views.sign_out` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/` | `views.organization_detail` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/members/` | `admin_views.members` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/members/&lt;int:member_id&gt;/` | `admin_views.member_change` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/members/&lt;int:member_id&gt;/scope/` | `admin_views.member_scope` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/plants/` | `admin_views.plants` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/modules/` | `admin_views.modules` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/audit/` | `admin_views.audit` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/invitations/` | `invitation_views.manage` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/invitations/&lt;uuid:invitation_id&gt;/revoke/` | `invitation_views.revoke` |
| `api/v1/invitations/accept/` | `invitation_views.accept` |
| `api/v1/account/security/` | `account_views.status` |
| `api/v1/account/password/` | `account_views.change_password` |
| `api/v1/account/mfa/begin/` | `account_views.begin` |
| `api/v1/account/mfa/confirm/` | `account_views.confirm` |
| `api/v1/account/mfa/disable/` | `account_views.disable` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/customers/` | `crm_views.customers` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/customers/&lt;uuid:customer_id&gt;/` | `crm_views.detail` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/customers/&lt;uuid:customer_id&gt;/notes/` | `crm_views.notes` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/customers/&lt;uuid:customer_id&gt;/terms/` | `commercial.terms` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/customers/&lt;uuid:customer_id&gt;/&lt;str:kind&gt;/` | `crm_views.child` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/products/` | `catalog_views.products` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/products/&lt;uuid:product_id&gt;/` | `catalog_views.product` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/products/&lt;uuid:product_id&gt;/prices/` | `catalog_views.prices` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/products/&lt;uuid:product_id&gt;/prices/&lt;uuid:customer_id&gt;/` | `catalog_views.prices` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/calculations/` | `calculation.calculations` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/calculations/&lt;uuid:calculation_id&gt;/` | `calculation.calculation_detail` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/dispatch/week/` | `dispatch_calendar.calendar` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/orders/` | `order_views.orders` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/orders/&lt;uuid:order_id&gt;/confirmation/` | `transport_views.confirmation` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/orders/&lt;uuid:order_id&gt;/` | `order_views.order` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/transport/&lt;uuid:plant_id&gt;/route-preview/` | `routing.route_preview` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/transport/&lt;uuid:plant_id&gt;/resources/` | `transport_views.resources` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/transport/&lt;uuid:plant_id&gt;/resources/&lt;uuid:resource_id&gt;/` | `transport_views.resource` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/transport/&lt;uuid:plant_id&gt;/trips/` | `transport_views.trips` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/transport/&lt;uuid:plant_id&gt;/trips/&lt;uuid:trip_id&gt;/edit/` | `transport_views.edit_trip` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/transport/&lt;uuid:plant_id&gt;/trips/&lt;uuid:trip_id&gt;/execute/` | `transport_views.execute` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/transport/&lt;uuid:plant_id&gt;/trips/&lt;uuid:trip_id&gt;/cancel/` | `transport_views.cancel` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/inventory/&lt;uuid:plant_id&gt;/overview/` | `inventory_views.overview` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/inventory/&lt;uuid:plant_id&gt;/products/` | `inventory_views.products` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/inventory/&lt;uuid:plant_id&gt;/storages/` | `inventory_views.storages` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/inventory/&lt;uuid:plant_id&gt;/storages/&lt;uuid:storage_id&gt;/movements/` | `inventory_views.movements` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/products/` | `production_views.products` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/recipes/&lt;uuid:product_id&gt;/` | `production_views.recipes` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/demand/` | `production_views.demand` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/availability/` | `job_views.availability` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/jobs/` | `job_views.jobs` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/jobs/options/&lt;uuid:order_id&gt;/` | `job_views.options` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/jobs/&lt;uuid:job_id&gt;/cancel/` | `job_views.cancel` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/jobs/&lt;uuid:job_id&gt;/batches/` | `job_views.batches` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/jobs/&lt;uuid:job_id&gt;/batch-options/` | `job_views.batch_options` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/inventory/&lt;uuid:plant_id&gt;/suppliers/` | `purchase_views.suppliers` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/inventory/&lt;uuid:plant_id&gt;/suppliers/&lt;uuid:supplier_id&gt;/` | `purchase_views.supplier` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/inventory/&lt;uuid:plant_id&gt;/receipts/` | `purchase_views.receipts` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/costs/&lt;uuid:product_id&gt;/` | `production_views.cost_estimate` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/inventory/&lt;uuid:plant_id&gt;/valuation/` | `valuation_views.overview` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/inventory/&lt;uuid:plant_id&gt;/valuation/&lt;uuid:product_id&gt;/checkpoint/` | `valuation_views.checkpoint` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/orders/&lt;uuid:order_id&gt;/actual-costs/` | `job_views.actual_costs` |
| `api/v1/organizations/&lt;uuid:organization_id&gt;/production/&lt;uuid:plant_id&gt;/jobs/&lt;uuid:job_id&gt;/batches/&lt;uuid:batch_id&gt;/void/` | `job_views.void_batch` |

Update this index when routes change; expand tested contracts before public/private external integrations. Financial data has separate permissions; do not bypass by using unscoped queries.

I-01A addition: POST `api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/<uuid:job_id>/close/` → `job_views.close_partial`. Payload version, reason, request_id, confirm_partial=true; production.close plus scoped view prerequisites. Job serialization adds closure, closure_eligible, unmet_m3 and remaining_reserved for each material. Closed job remaining_m3=0. Batch options adds closed. Full validation pending.

I-01B.1: POST `api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/<uuid:job_id>/batches/<uuid:batch_id>/waste/` → job_views.observe_waste. Payload version, request_id, quantity_m3 (Decimal string), reference, reason, confirm_measured=true; production.waste.record + scoped view prerequisites. Batch response includes nullable waste_observation; options adds waste_eligible. No stock or accounting posting. Verification pending.

I-01B.2a: GET/POST `api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/raw-waste/` (paginated observations, POST returns 200 including idempotent retry); GET `raw-waste/options/` paginated eligible material storage places for record grant. POST storage_id, request_id, quantity (Decimal string), unit, reference, reason, confirm_measured=true. production.view/inventory.view and plant scope required, production.raw_waste.record for options/write. Response reconciliation_status=pending; ledger_posted_by_observation=false does not establish whether other operations posted the loss. Verification pending.

I-01B.2b-read: GET `api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/raw-waste/<uuid:observation_id>/ledger-review/?page=N` (production.view + inventory.view, plant scope). Returns observation, book_balance, storage_unit, unit_matches, movements, has_next, page and basis=manual_ledger_review_only. Movement fields include existing movement_json plus is_reversed, batch_linked, purchase_linked, same_issue_quantity. Equality is informational; no costs or settlement. GET only, no migration or writes. Verification pending.

I-01C.1: POST `api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/trips/<uuid:trip_id>/return-observation/` → transport_views.observe_return; version, request_id, quantity_m3 (Decimal string, measured zero allowed), reference, reason, confirm_measured=true; transport.return.record plus scoped read prerequisites. Trip response adds nullable delivery_discrepancy_m3 and return_observation (quantity, unexplained remainder, source, author/time/reason, reconciliation_status=pending). No fulfillment/stock/cost posting. Verification pending.

I-01C.2-read: GET `api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/return-review/?kind=all|missing|measured&page=1`; transport.view + orders.view and plant scope. Returns trips (same serialization as trip list), kind, page, has_next. Returned, noncancelled trips with positive loaded/delivered discrepancy only; measured zero is measured, not missing. No settlement/writes, 50/page, no date restriction. Verification pending.

I-02A-read: GET `api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/receipts/<uuid:receipt_id>/review/?page=1`; inventory.view + inventory.purchase.view + inventory.valuation.view, plant scope. Returns receipt, original_movement, current_location_balance/sequence, current_pool, nullable valuation_anchor, later_location_movements, later_pool_events, page/has_next, pool_history_known and basis. Read-only; no eligibility assertion. Pagination independent timelines with shared page. Verification pending.

I-02B.1: GET/POST `api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/receipts/<uuid:receipt_id>/correction-evidence/`; scoped inventory.view + inventory.purchase.view, POST also inventory.purchase.correct. GET `{evidence: null|record}`; POST fields kind, document, line_reference, reason, request_id, confirm_evidence_only=true, quantity and net_delta (Decimal strings or null according to kind). Status pending only; POST 201 creation, 200 exact replay. No posting, edit or deletion endpoint. Verification pending.

I-03A-direct: GET/POST `api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/orders/<uuid:order_id>/direct-costs/`; existing production/jobs scope and production.direct_cost.view, POST also production.direct_cost.record. GET page, entries, category sums, known_subtotal nullable, complete=false. POST category, source, document, line_reference, amount (positive CZK net Decimal string), order_version, reason, request_id, confirm_direct_nonoverlap=true. 201 creation, 200 exact replay. No update/delete or posting. Verification pending.

I-03B-read: GET `api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/orders/<uuid:order_id>/cost-review/`; existing production/jobs scope and production.actual_cost.view + inventory.valuation.view + production.direct_cost.view. Returns planned_m3, produced_m3, production_complete, material issue coverage/known amount/recorded batches amount, direct known amount/categories/missing categories, blocker codes, complete=false, nonoverlap_verified=false, combined_cost/full_cost/cost_per_m3/margin=null. Unknown material amount null if no known issues, known zero remains 0.00. Read-only; no schema change. Verification pending.

I-03C.1-preview: POST `api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/allocation-preview/`; production.direct_cost.view + existing jobs access and CSRF. Input from (ISO date), days (integer 1–31), amount (positive CZK decimal string, max 22 integer and 2 fractional digits), confirm_preview_only=true. Returns planned_m3, amount, allocated, unallocated, eligible order count, excluded_nonconcrete_orders, rows with order ID/customer/planned volume/hypothetical amount, persisted=false and actual_cost=false. No writes or migration. Verification pending.

I-03C.2: GET/POST `api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/shared-costs/`; existing jobs access + production.shared_cost.view; POST also production.shared_cost.record. GET page, optional paired from/until_exclusive dates (overlap, no proration), entries and complete=false. POST category, period_start, period_end (exclusive), source, document, line_reference, amount (positive CZK decimal string), reason, request_id, confirm_evidence_only=true. 201 creation, 200 exact replay. Pending/allocated=false, no edit/delete or allocation endpoint. Verification pending.

O-01A: GET/POST `api/v1/organizations/<uuid:organization_id>/dispatch/<uuid:plant_id>/planner-items/`; orders.view + orders.planner_notes.view, POST also orders.planner_notes.write, orders/dispatch modules and plant scope. GET week (Monday), page, items, has_next. POST day (ISO date), kind note/task, priority normal/reminder/urgent, text 1–1000 chars, request_id UUID; 201 creation, 200 same-author exact replay of normalized original payload (current item state returned). GET/POST same path with `<uuid:item_id>/`: detail and last 100 audit events; POST action edit/close/reopen, version, reason, edit additionally day/priority/text. No deletion. Audit omits note text, includes text_changed flag and metadata. No order or capacity change. Verification pending.


Orders desktop workflow using the original demo
- GET the orders collection with optional `q` for customer, item, delivery or contact text. Rows include display items and delivery address within the existing order and plant scope.
- POST the orders collection with `plant_id`, `scheduled_local`, `address` and a `dispatch` object for the direct concrete form. The object includes `customer_id`, `product_id`, decimal-string `quantity`, the default-mode calculation preview `fingerprint` and a `request_id`. Optional delivery metadata are `contact_name`, `email`, `fraction`, `pump_type`, `pump_length` and `notes`. Supply `phone` or use a scoped CRM `contact_id` with a phone. This uses order creation and calculation grants and accepts one concrete product in m³. It saves the reviewed calculation and draft atomically. Status 201 indicates creation and 200 indicates an exact replay by the same actor.
- Delivery correction optionally accepts `dispatch_fields` for fraction, pump and notes under the existing version, reason and operational guards. New audit entries store changed structured option values (fraction, pump type and boom length) under `before.delivery_values` and `after.delivery_values`. The keys appear only for changed options. Older entries lack these objects. Free-text delivery fields and CRM IDs continue to be excluded from the value snapshots.
- Planner items support optional local `time` (HH:MM) for tasks. GET also supports optional `kind` and text `q`. Earlier tasks without a time retain their records and replay behavior.


Shared dispatch board. GET `api/v1/organizations/<uuid:organization_id>/dispatch/<uuid:plant_id>/planner-board/?week=YYYY-MM-DD` returns the week's versioned cells and an overdue-task preview for the plant. POST with `day`, `slot`, `text`, `done` and `version` saves one cell. Slots are `daily`, `important`, `reminder` and `check-1` through `check-14`. Daily cells use their own date and weekly cells use Monday. A new cell expects version zero. Exact-state replays return the saved cell and stale conflicting edits are rejected. POST with `action=rollover`, the current preview `fingerprint` and `reason` moves the previewed open tasks to the plant's local current date in one transaction. Reads and writes require the corresponding planner-note grants and plant scope. Audit keeps state and change flags.

Task items also accept optional `description`, `category` and `color`. The print endpoint accepts `planner=1` for a daily or weekly printout with tasks and notes, with an explicit planner-note view grant.


External pump confirmation. POST the existing order detail endpoint with action=confirm_pump, version and boolean confirmed. Requires orders.view, orders.confirm and plant scope. Order detail, list and day/week projections return pump_confirmation as not_required, pending or confirmed. New or previously saved orders with a selected pump require explicit supplier confirmation. A changed delivery term, address, pump type or boom length clears it under the same lock as the edit. Optional dispatch.pump_notes and delivery correction dispatch_fields.pump_notes are bounded free text and their content is excluded from audit. Customer confirmation and each departure check the current external pump state. Internal resource reservation remains optional for a supplier pump. Staff arrange the pump directly with the supplier and record the agreement in the order. Apply orders.0009_pump_confirmation.

Unified order edit. POST the existing order detail endpoint with `action=edit`, the current `version` and any changed `scheduled_local`, `status` and `delivery_change`. The latter uses the existing delivery correction fields and CRM source fingerprint where applicable. A status transition requires `reason`. Routine changes record the standard order-edit reason. Each operation's existing permissions and guards apply in one transaction. Each changed area emits its audit event. Formal confirmation uses the separately authorized confirmation endpoint.

O-01B-delivery: GET/POST `api/v1/organizations/<uuid:organization_id>/orders/<uuid:order_id>/delivery/`; orders.view/write + orders.delivery.write, plant scope, orders.plan for planned orders. GET order_id/version/eligible/blocked_reason/delivery/choices/source_fingerprint; choices only for eligible order, capped at 200 sites and 200 contacts. POST version, reason, confirm_delivery_change=true, address_mode (keep/site/manual), contact_mode (keep/contact/main/manual); site_id or address, contact_id or contact_name/phone/email according to explicit mode. CRM selection requires current source_fingerprint. Returns order detail; stale version/source, no-op, invalid choice or operational dependency rejected. Audit action order.delivery_changed includes redacted field names/modes, not address/contact values. No schema change. Verification pending.

O-01C.1: GET `api/v1/organizations/<uuid:organization_id>/dispatch/calendar/?plant=<uuid>&view=day|week|month&date=YYYY-MM-DD`; existing orders.view + enabled orders/dispatch + plant scope. Week date Monday, month date first day, day any supported date. Returns plant_id/name/timezone, view, start, until_exclusive, count and days. Each day includes date, planned_m3, draft_m3, unclassified, order_counts (draft/planned/cancelled); day/week also orders with existing detail/fulfillment, month omits orders. Reject excessive record counts rather than truncate. Legacy dispatch/week GET response shape retained. No writes or migration. Verification pending.

O-01C.2: GET `api/v1/organizations/<uuid:organization_id>/dispatch/print/?plant=<uuid>&view=day|week|month&date=YYYY-MM-DD&status=active|all|draft|planned|cancelled`; same orders.view + enabled orders/dispatch + plant scope and period validation as calendar. Returns standalone UTF-8 HTML (not JSON on success), no-store, script-free CSP/no external resources. Day/week includes customer names and item summaries; month aggregates only. Count filter explicit; unfiltered recognized volume totals labelled. No contact/address/price/note values or raw IDs, no persistence. Browser print/Save as PDF, not issued documents. Verification pending.

O-01D.1: GET/POST `api/v1/organizations/<uuid:organization_id>/dispatch/preferences/`; own authenticated user, orders.view + enabled orders/dispatch. GET returns mode (day/week/month), status (active/all/draft/planned/cancelled), nullable plant_id and version (0 if absent); no write. POST accepts exactly those four fields, expected version, plant_id must be currently accessible or null. Returns saved state; stale version rejected, identical state no version change. No access grant, order data or other user's settings. Revoked plant masked as null. Verification pending.

O-01D.2: GET `api/v1/organizations/<uuid:organization_id>/orders/<uuid:order_id>/repeat-suggestions/`; orders.view/write + existing calculation access and source order plant scope. Returns source_order_id, customer {id,name,code}, products [{id,name,sku,unit}] from current active directory/catalog, no historical quantities, prices or delivery. GET only, no writes. UI uses existing calculations POST preview/save with mode=default, new quantities and fingerprint/request ID, then existing order creation. Verification pending.

O-01E.2: POST `api/v1/organizations/<uuid:organization_id>/orders/legacy-review/`; orders.view/write + existing calculation access and plant scope, CSRF. Exact fields plant_id/customer_id/product_id UUID strings, quantity (decimal string per pricing limits), scheduled_local (plant-local YYYY-MM-DDTHH:MM), confirm_review_only=true. Returns selected current customer/product, plant/time/quantity, current_net_total (concrete-only net CZK), up to 100 same-plant/customer/exact-time candidates with order_id/status/same_product_quantity, persisted=false/import_eligible=false. Reject overflow or unavailable entities/price. Read-only POST, no writes. Verification pending.

O-01E.3a: POST `api/v1/organizations/<uuid:organization_id>/orders/legacy-draft/`; orders.view/write + orders.legacy_import + existing calculation access, plant scope, CSRF. Exact fields action=preview, namespace UUID, source_key 64 lowercase hex SHA-256, plant_id/customer_id/product_id, quantity decimal string, scheduled_local, reviewed address, reason, confirm_concrete_only=true. Preview returns fingerprint, customer/product/quantity/current_net_total, delivery snapshot and scheduled_local, persisted=false. Save adds fingerprint and request_id, action=save; returns order_id/status/persisted=true, 201 creation or 200 exact same-author replay. Revalidate input, price/delivery and source/candidate uniqueness; only a draft, no operational posting. No historical import. Verification pending.

## O-01E.3b source registry and provenance
- GET `organizations/<organization_id>/orders/legacy-sources/?page=1`: registered sources and unregistered prior namespace identifiers, each bounded to 50/page with `has_next`. Requires orders.view/write/legacy_import and normal calculation access. Read-only/no-store; organization-wide just like calculation access.
- POST same URL: exact fields `label`, `existing_namespace` (null for server-created identity, or an existing unregistered namespace in this organization), `reason`, `request_id`, `confirm_identity=true`. Adds organization-wide orders.legacy_sources.manage; 201 new / 200 exact same-author replay, 400 changed request/duplicate label/unknown or already-registered namespace. No update/delete endpoint. Namespace is never an access credential.
- Legacy draft preview/save now requires the selected registered namespace. Previously completed exact request replay may still return the existing order even if its old namespace awaits registration; it creates nothing.
- Scoped order detail adds nullable `legacy_origin`: id, namespace, source_key hash, source_label (null if unregistered), source_registered, author and created_at. No raw legacy ID, request/review fingerprint or whole backup. Ordinary order cancellation keeps origin and registry unchanged; exact replay returns current cancelled status and new import remains forbidden.

### O-02A — daily resource schedule (implemented; verification pending)
GET `/api/v1/organizations/{org}/transport/{plant}/resource-schedule/?day=YYYY-MM-DD`: existing transport.view and orders.view, enabled transport, scoped plant, no-store. Response plant_id/day/timezone/from/until_exclusive/as_of/resources/trip_count. Resources retain existing fields plus trips entries with id, order_id, stage, planned_start/end, departed_at/returned_at, planned_overlap/observed_overlap/open_now/planned_end_passed. Local ISO offsets, null unknown times. Excludes cancelled; includes currently open regardless of date. Bounded complete result (1000 resources/1000 trips), reject overflow, no mutations or availability guarantee.

### O-02B.1 — concrete grade review (implemented; validation pending)
GET `/api/v1/organizations/{org}/transport/{plant}/grade-review/?order={order}`: transport.view + orders.view, enabled transport, scoped plant and order, no-store. Immutable calculation items with product_id/sku/name/ordered_m3, classification_complete, grade_allocation_supported=false, allocated/delivered/remaining_m3=null until explicit attribution implemented. Unattributed noncancelled trip aggregate separate (max 1000 trips; reject overflow). No price/contact, no mutations or automatic inference.

### O-02B.2 (implementation pending verification)
Trip POST accepts product_id (mandatory for multi-grade; omitted for complete single-grade only). Trip response planned_grade nullable snapshot product_id/sku/name. Grade review grade_allocation_supported=true, known planned-grade allocation and associated delivery volumes, remaining null if unresolved legacy rows. Aggregate unattributed separate. No physical grade evidence.

### O-02C — edit a reservation before departure

POST the existing trip's resource IDs (`mixer_id`, `driver_id`, optional `pump_id`), `starts_local` and `ends_local` in the plant's local time, `product_id`, decimal-string `quantity_m3`, integer `version` and `order_version`, and `reason`. The order comes from the trip. The caller needs transport view and plan, order view and plan, and access to the plant.

A successful edit returns the updated trip with its incremented version. Trip responses include the resource IDs, current order version and confirmation flag. The service validates capacity, interval overlaps and available order and grade volume while excluding the edited trip. A confirmed order allows changes to resources and time for a reservation with an identified grade. Changing grade or volume requires withdrawing the confirmation. Validation failures including stale versions return 400 and leave the reservation unchanged. Reload the trip to resolve a lost response. The audit event is `transport.trip_changed`.
