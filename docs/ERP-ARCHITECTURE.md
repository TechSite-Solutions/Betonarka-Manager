# Betonarka-Manager — ERP architecture (Phase 0)

Status: proposed architecture, not a production-ready ERP. Czech UI, English code identifiers. First deployment: one concrete plant; support multiple organizations and plants without hardcoded customer data.

## Scope and boundaries
Preserve the existing root index.html, CSS, launcher and localStorage key den-za-dnem-planner-v1. Keep gh-pages unchanged and synthetic-only. Add new ERP under backend/ and frontend/. No real factory reports, contacts, credentials, contract prices or database dumps in Git. ZEMAN remains the production control system; integration is authorized, read-only and initially file-based. No PLC/control commands.

## Architecture
Django 5.2 LTS + DRF, PostgreSQL, React/TypeScript, Docker Compose. Modular monolith: each domain owns its tables, writes through services, exposes versioned interfaces. Use database transactions and transactional outbox for reliable cross-module events. No direct writes into another domain's tables. Avoid microservices until justified. Company-scoped module registry with dependencies, disable new operations without deleting records. UI navigation depends on permissions and enabled modules; backend enforces both. Production deployment requires TLS, backups with restore tests, MFA for privileged users, secret management and offline operating procedures.

## Domain modules
- Core: organizations, plants, membership, invitations, scoped roles and grants, settings, module activation, audit.
- CRM: phonebook search (name, phone, ICO, customer code), contacts, sites, corporate portal memberships, recent order defaults, internal notes restricted to authorized management, communication, history. Immutable unique customer code per seller organization; never authentication or proof of entitlement. Verified corporate membership before customer prices apply.
- Catalog: products, services, concrete classes, recipe versions, raw materials, finished goods, unit types (m3, kg, t, ks, hod, etc.). Approved public catalog and effective-dated price lists. Product and recipe are separate.
- Pricing: customer contracts, per-product/category discounts in percent or CZK, unit price or agreed total, explicit VAT basis, approval limits, price snapshots on documents; use Decimal, never binary floats. Store recurring vs one-off terms separately. Never silently reuse old quantity/address/date/discount without validation.
- Orders/dispatch: quote/request/order distinction, approval, weekly planner with 06–21 hours, notes/tasks, explicit edit, quick rescheduling; order lines, deliveries, truck/driver/pump schedules, conflict detection, partial fulfillment, status history and reasons.
- Production: import PDF/CSV reports to staging, validate, deduplicate, reconcile per delivery/recipe/time when present. Monthly summary is analytics only, not a delivery or stock movement. No assumption of API availability. Track source and freshness.
- Inventory: immutable stock movements and reversals, receipts, production consumption, direct sale, manufactured goods, transfers, adjustments, counts, reservations. Separate theoretical recipe usage from measured consumption; one authoritative source per movement type. Units and conversions explicit; density-dependent physical capacity is estimate, not sensor measurement. Capacity by storage location, occupied/free capacity, warnings, projected shortages, supplier and lot references. No negative stock unless authorized exception policy. Prevent duplicate imports with external keys and idempotency.
- Transport: vehicle capacity, driver, pump/boom, availability, route/delivery status and services.
- Commerce: public e-shop inquiry, registration, dispatcher review/contact/quotation, customer confirmation, booking only after approval. No automatic production or promises of availability.
- Invoicing: quotes, order confirmations, delivery documents, advance requests, invoices, correction documents, immutable issue snapshots, numbering, partial payments, overdue amounts, PDF preview/download/print/email, ISDOC export later. Tax rules and accounting integration require Czech accountant approval. No arbitrary VAT rate selection by unprivileged user.
- Finance: receivables/payables, expenses, payments and reconciliation, cost estimates vs actual, margin and reports; not full statutory accounting until separately verified.
- Analytics: planned/actual hourly production, progress per order/day, stock use/capacity, downtime only if evidence available, dispatch KPIs, data coverage/freshness. Separate unknown future values from zero.
- Loyalty/risk: configurable customer scores, commercial tiers, priorities for available capacity, not displacement of confirmed orders; independent credit control. Employee evaluation with reviewable evidence, contextual incidents, correction/appeal and no automated sanctions.
- Documents/integrations: adapters for ZEMAN, FLOWii, ARES, bank and email; separate credentials and permissions. External systems not connected during Phase 0.

## Core data model (proposed)
Organization(id, name, status); Plant(id, organization_id, name, timezone); User(id, unique login); Membership(user_id, organization_id, state); PlantScope(membership_id, plant_id); Role(organization_id, name); Permission(code); RolePermission; RoleAssignment(membership, role, scope); Delegation(grantor, grantee, explicit permission, scope, expiry); ModuleState(organization, module, enabled); AuditEvent(org, plant?, actor, action, object_type, object_id, before_redacted, after_redacted, reason, timestamp, request_id).
All tenant resources carry organization ownership, plant where applicable. Enforce scoped lookups, FK consistency and object-level permissions; never trust tenant ID from browser. Prefer UUID IDs, UTC timestamps displayed Europe/Prague, Decimal quantities and prices. Audit writes are atomic with critical changes; append-only to application accounts. Minimize personal data, redact secrets and retention-controlled fields. Export audit to separately secured storage later. Owner and deputy are business roles, not Django superuser. Owner bootstrap via secured one-time procedure; ownership transfer separately protected.

## Acceptance gates
0: documentation, isolated scaffold, repeatable CI, legacy unchanged.
1: database migrations; login/logout, invitation, owner/deputy RBAC, default deny, cross-tenant denial, delegation non-escalation and audit tests. No production until recovery and security review.
2: CRM, pricing and dispatch integrated; concurrency checks, old planner migration preview/dedup/rollback.
3: catalog, transport, inventory ledger and production imports with reconciliation and capacity tests.
4: quotes, invoices, printing, payments with accountant review and golden fixtures.
5: customer registration and e-shop review workflow; privacy, rate limits, access isolation.
6: dashboards, customer/employee evaluation with metric definitions, human review and privacy policy.
7: staging acceptance and verified backup/restore; authorized pilot, not automatic deployment.

## Open inputs
Confirmed current price list and tax/accounting rules; approved legal identity and bank details; recipe component quantities and effective dates; warehouse capacities and initial inventory; detailed delivery/dosing exports and authoritative inventory source; ZEMAN vendor/version/export interface; site/API access and owner approval; employee notice/retention policy. The public website and monthly PDF alone cannot supply these.
