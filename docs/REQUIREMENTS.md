# Product requirements — independent of chat

## R-18 — Weather calendar (requested 2026-12-05)

Compact forecast between day and date, Czech labels, day/night conditions and temperature, precipitation probability in percent, wind and gusts, optional animation respecting reduced motion, hourly details on demand, plant-specific forecast and eventually site/time risk context. Missing/outdated data must be explicit, not invented; informational only, never automatic concrete/pump permission. Preserve calendar navigation, drag/drop, separate public demo. Provider/license and plant location still require configuration.


Baseline 2026-12-02. Sources: recovered project discussions (including “Поради чим зайнятися”), existing ERP-ARCHITECTURE and ERP-DEVELOPMENT and source at 751b370. This is a reconstructed requirements baseline, not a verbatim transcript or owner sign-off of every technical proposal. IDs are stable; add corrections here rather than relying on chat. “Requested” = recovered user goal; “design” = engineering approach, subject to review. Implementation status is in PROJECT_STATUS.

| ID | Requested behavior / acceptance intent |
|---|---|
| R-01 | Full Czech employee/customer UI, clear navigation, easy use by dispatcher; cs-CZ dates/numbers, Czech labels and errors. |
| R-02 | Preserve public synthetic-data manager demo exactly as separate gh-pages; develop ERP separately. No real information on public GitHub/demo. |
| R-03 | Weekly calendar as main planner, hourly rows from 06:00 through 18:00, exact times on cards, and additional rows for later entries, day/week/month context, notes/tasks/priorities, printing; order modal with customer, date/time, concrete type, m³, fraction if relevant, pump, address and contacts; saved order read-only until explicit edit; quick reschedule. ERP must eventually preserve useful legacy workflows. |
| R-04 | Shared customer directory, company identity/contact/site, customer code, internal notes, history, individual discounts/prices and customer rating. Do not use customer code alone as authentication. |
| R-05 | Catalog concrete/materials/products/services, units, prices and discounts; support personal agreed terms, transparent calculation, historical price snapshots, reuse last settings as prefill only, validate current values. No silent discount stacking. |
| R-06 | Dispatcher reviews/validates requests, confirms with customer, records changes and reasons; plan/confirmed/actual states distinct, audit history searchable by actor/time/object. |
| R-07 | Schedule mixers, drivers, small/large pumps (36 m threshold is UI convention); volume/capacity conflicts; route/time preview using Mapy.cz/Mapy.com or Google Maps candidate; no automatic unsafe travel/production assumptions. Actual departures/delivery/return and remaining quantities. |
| R-08 | One logical warehouse per concrete plant (not independent warehouses); internal silos/bins/places; materials, receipts/issues, measured stock, free/occupied capacity, projected shortages, supplier and lot/document provenance; distinguish physical volume and mass. |
| R-09 | Recipe revisions and material quantities per m³, calculate planned material needs and reserve, then automatically post actual consumption from verified measured inputs once; reconcile actual vs plan, record waste/returns and corrections, prevent duplicate import/negative inventory without authorized policy. |
| R-10 | Purchase costs, planned and actual concrete cost, per-order/batch material cost, labor/energy/transport/overhead assumptions, margins with coverage; preserve unknown not zero. Internal management valuation is not statutory accounting. |
| R-11 | Role-based access: owner, deputy, employees, per-person accounts, explicit grants and plant scope, changes logged, least privilege and no escalation; owner cannot be ordinary global superuser. Preserve user preferences; secure sessions/invitations/recovery. |
| R-12 | Quotes, invoices, print/download/email, payments, customer-specific pricing; issued document snapshots, correction docs, numbers, tax/rounding and accounting reviewed in Czech context before actual use. |
| R-13 | Online shop/customer portal: registration and verification, company/customer code and discounts, order request submitted for dispatcher review, no automatic booking/production. Customer sees only own permitted data. |
| R-14 | Progress/activity charts, daily/hourly planned vs actual production, deliveries, stock/capacity, costs and coverage. |
| R-15 | Customer/order and dispatcher evaluation: evidence, history of who did/changed what, admin notes; reviewable rating criteria; no automatic punishment or overriding confirmed orders. Metrics and privacy policy need business sign-off. |
| R-16 | Evaluate ZEMAN production data integration (read-only imports; staged, validated, deduplicated and reconciled) and FLOWii integration; Mapy route preview; ARES/bank/email candidates where appropriate. No assumed access/API and no PLC/dosing control. |
| R-17 | Modular maintainable system, separate demo, centralized database, reproducible startup/test, documentation and backups; explicit approval for real-data deployment. |

## Unresolved business inputs (not blockers to synthetic design)
- Actual catalog, SKU/unit definitions, price list, customer agreements, discounts/approval authority, registration/identity policy and exact preferences to persist.
- Actual plant address, fleet, capacities, opening stock and conversion/density basis, authoritative source for measured dosing, recipe revisions, waste/returns reconciliation and stock exception policy.
- Confirm vendor/version and permitted formats/API for ZEMAN and FLOWii; sample data only through authorized private channel; route provider license, address sharing and cost.
- Legal identity, VAT and tax treatment, numbering, rounding, accounting method, payment rules, legal retention; accountant approval; employee rating metrics and worker privacy/appeal.
- Production hosting, access, disaster recovery objectives, support ownership, pilot acceptance. Branding and scope of external integration require confirmation.

Security invariants: public repository, synthetic fixtures only; no customer/employee actual data, contracts, price lists, reports, credentials, backups or tokens. See AGENTS and DECISIONS.

Implementation trace for R-03/R-06/R-11/R-17: O-01E.3b provides source registration, origin inspection and retained identity after normal cancellation. This is a bounded engineering slice, not acceptance of bulk/historical migration or automatic rollback. See O-01E3B-IMPLEMENTATION and PROJECT_STATUS for observed validation.

O-02A traces R-01/R-06/R-07/R-11: daily resource schedule separates plan and actual, includes unresolved trips, and does not infer availability. D-37 owner-approved legacy restriction deferral allows O-02; other operational/accounting policies remain open.
