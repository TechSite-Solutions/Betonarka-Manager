# Independent development roadmap

No deadlines or percentage invented. Status: IMPLEMENTED = code exists; VERIFIED = observed specified test evidence at recorded SHA, not production acceptance; BLOCKED = required gate not observed; PLANNED = not accepted. Read PROJECT_STATUS first. Existing historical phase labels retained; new task IDs below organize future work without claiming prior approval of exact sequencing.

| Task | Status | Scope and acceptance gate | Dependencies |
|---|---|---|---|
| F-00 | IMPLEMENTED | Phase 0 isolated scaffold and modular design | — |
| F-01 | IMPLEMENTED | Phase 1A–E accounts, invitations, scope, audit, MFA; tenant denial tests; recovery still pending | F-00 |
| F-02 | IMPLEMENTED | Phase 2A–D CRM, terms, catalog, snapshots, calculation; pricing precision tests | F-01 |
| F-03 | IMPLEMENTED | Phase 3A–E orders, dispatch, trips, confirmation, route preview | F-02 |
| F-04 | IMPLEMENTED | Phase 4A–G stock, recipes, reservations, actual batches, one warehouse, purchases, estimate | F-03 |
| F-05 | IMPLEMENTED | Phase 4H–J inventory valuation, actual material costs and narrow batch void | F-04 |
| V-4K | APPLICATION VERIFIED; Windows helper pending | Phase 4K.3 exact-head backend tests + migration drift + frontend build + Compose config and isolated execution; review since green 4K.2, record SHA/results, fix regressions | F-05 |
| I-01 | I-01A/I-01B.1 automated VERIFIED; I-01B.2a IMPLEMENTED, verification pending | [Proposed design](I-01-DESIGN.md): I-01A partial job closure, I-01B measured waste, I-01C return/disposition reconciliation; distinguish nonphysical void, document reasons, balance quantities/reservations, no duplicate consumption; regression tests | V-4K |
| I-02 | PLANNED | Purchase returns/corrections and reconciliation across later movements; accountant-reviewed cost policy, immutable compensating events, unknown cost behavior; prevent duplicate document lines | I-01 |
| I-03 | PLANNED | Full measured production cost model and order reconciliation; labor, energy, fuel, transport, freight/rebates, overhead, avoid double-counting; compare planned/actual with completeness flags | I-02 |
| O-01 | PLANNED | Complete ERP planner parity: notes/tasks, read-only/edit, quick rescheduling, address/contact corrections, settings prefill, print; safe legacy JSON import preview/dedup/rollback | V-4K |
| O-02 | PLANNED | Dispatcher workflow, grade-specific allocations, partial deliveries/corrections, resource timelines/capacity and route-time validation; browser/concurrent sessions | O-01, I-01 |
| F-10 | PLANNED | Quotes and delivery/confirmation documents, versioned snapshots, numbering and PDF/print, explicit issuance gates | I-03, O-02 |
| F-11 | PLANNED | Czech invoices/corrections, VAT and rounding golden fixtures, payments/debt, exports; accountant sign-off before statutory use | F-10, approved accounting inputs |
| C-01 | PLANNED | Customer portal registration, verified company linking/code, discounts and own-data isolation; email/recovery/rate limits | O-02, security policy |
| C-02 | PLANNED | E-shop request, dispatcher review/quote, confirmation and booking; test duplicate requests and rejection | C-01, F-10 |
| A-01 | PLANNED | Dashboard planned/actual progress, stock/capacity, margin/coverage, operational graphs; reconcile to authoritative records | I-03, O-02 |
| A-02 | PLANNED | Customer and dispatcher ratings, history, admin notes, transparent review/correction and privacy safeguards; no automatic sanctions | A-01, approved metric policy |
| X-01 | PLANNED | ZEMAN/FLOWii discovery and read-only import adapters; authorized schemas, staging, dedup and reconciliation; monthly aggregates not delivery evidence; optional ARES/bank/email adapters | V-4K, approved access; posting after I-02 |
| S-01 | PLANNED | Password recovery/email, privileged MFA policy, session and audit retention/export, least-privilege DB, security review, privacy controls | V-4K |
| S-02 | PLANNED | Browser E2E, concurrency/load, backup/restore drills, staging deployment and operational runbook; no public dev server | O-02, S-01, applicable modules |
| P-01 | PLANNED | Owner-authorized private pilot with accepted scope, training, data migration and verified rollback; no auto-deploy | S-02, sign-offs for enabled modules |

## Execution order
Current: I-01B.2a exact new-code validation. Windows helper verification separately pending. After verification, reconcile remaining I-01B/C scope with approved policies, then I-02, I-03; prioritize O-01/O-02 alongside them only as explicit bounded tasks. Then financial documents, portal, analytics, integrations and security/staging gates as dependencies permit. Security and integration discovery may be advanced only with explicit scope after validation; release gates remain mandatory. No unrequested parallel refactor.

## Definition of done per task
Requirements traced; review current code; backend and Czech UI where applicable; permissions and negative tests; Decimal/version/idempotency/audit/data invariants; migration + rollback/backups; exact-SHA test evidence; docs update; known limitations and next task. Production acceptance is separate. Change status only with evidence, never based solely on code presence.

**Historical V-4K checkpoint (Phase 4K.3):** malformed JSON and explicit depth cap regression fixes, isolated Compose CI job, refreshed intermediate 4J evidence. Standalone parser check 15/15; not full validation. Do not start I-01 until exact-head gate passes.

Historical V-4K tracker: [issue #3](https://github.com/TechSite-Solutions/Betonarka-Manager/issues/3). 109 backend tests logged OK on earlier SHA despite cancelled workflow, 20/20 isolated parser checks on transcribed 4K.3 code. Exact-head full validation still required; status unchanged BLOCKED.

Historical V-4K checkpoint: fully green 4K.2 run 46934534147 (109/109). Current 4K.3 isolated parser 20/20, integration and isolated Compose still unverified. I-01 design prepared only; implementation remains blocked by V-4K. No promotion.

Historical gate evidence: 4K.3 run 46940674828 on a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f green, 110/110 in both backend and isolated Compose; frontend builds passed. Reviewed HEAD differs only in docs and Windows validation script. Strict exact-head gate still pending; no application defect identified by this run. I-01 remains planned.

## Current continuation — I-01A source implemented, verification pending
Green full application evidence run 46940674828 at a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f (110 tests twice). Recorded Git comparison to eb164e6c2bb55d9e8777145ba1bbc3866bd2266f found only docs and Windows helper differences, so application gate considered verified for starting this bounded task; Windows helper remains pending and no claim that later SHA was tested. I-01A adds new executable source, so exact-head full CI is now required before further implementation. No merge/deploy. I-01B/C remain planned; no real operational/accounting policy inferred.

**Current next task:** I-01A executable source checkpoint: c10152e4cf7f71612ee566c30fcc91b537920607; exact-head CI queries returned no runs during review. Last green source a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f, run 46940674828 (110 tests twice). That evidence was accepted for the unchanged pre-I-01A application after Git comparison, NOT for I-01A. Windows helper remains separately pending issue #3. No new business slice, merge or deployment until I-01A full CI and review.

**Current I-01A review follow-up:** closure UI navigation/permission hardening plus three added backend regression methods, not executed. Exact latest executable SHA full validation still pending. Latest fully green pre-I-01A run 46941587859 at 75231305f7c1a9372bcc291cb51c60ee79869b5e. Do not start I-01B until I-01A is verified.

Current gate tracker: [issue #4](https://github.com/TechSite-Solutions/Betonarka-Manager/issues/4). I-01A executable source 4b2dc64c2d6c1fb30cee274e4138e5538165a61b; standalone reservation arithmetic 10006/10006, exact application/Compose CI pending; no progress promotion. Windows helper tracked in #3.

## Current gate — I-01B.1 (supersedes historical checkpoints)
I-01A verified: [run 46949859559](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46949859559) exact SHA 83963298fe4ed25e26374d11e9188aed3aa47187, 115/115 backend in 24.403s and isolated 115/115 in 15.651s; migrations/drift, both frontend builds, Compose checks/cleanup success. All five closure tests passed twice. Second full run 46949705731 success. Compare from 4b2dc64c2d6c1fb30cee274e4138e5538165a61b shows only docs. Browser/concurrency acceptance and Windows helper remain pending.
I-01B.1 implemented in source only: one immutable measured concrete waste observation per nonvoid batch before order confirmation/departure; explicit plant-scoped production.waste.record, positive Decimal m³ <= batch volume, evidence reference, reason, request identity, version, atomic audit and same-payload replay. Plant-wide duplicate reference/request guarded under organization lock. No raw material movement, valuation, change to produced quantity, reservation or cost; no inferred usable/delivered amount. Void and order confirmation blocked pending separate reconciliation. No correction/reopen workflow, raw waste posting, disposal or financial allocation. Czech form and history; two new Django tests not executed. This is a conservative synthetic development proposal, not approved operational policy. Full exact new-code CI required before further executable changes.

## Current gate — I-01B.2a (supersedes historical checkpoints)
I-01B.1 full CI verified: [run 46951516179](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46951516179), exact SHA ba32e32e06dc19927f1c94484b23d7366e47a18c, 117/117 backend in 32.877s and isolated 117/117 in 22.319s. Both new waste tests passed twice, migrations/drift, both frontend builds, both Compose checks and cleanup successful. Independent local Python mock check of transcribed observe() and simplified validators: 25/25 scenarios (22 rejection, 3 accepted and replay); not imported Django code, actual authorization or database transaction evidence.
I-01B.2a implemented in source only: append-only measured raw material loss evidence per plant and existing material storage place (kg/t/m3), explicit production.raw_waste.record with scoped production/inventory read prerequisites. Decimal quantity, matching unit, unique normalized measurement reference and request ID per plant, actor/time/reason, exact same-actor replay, atomic audit and DB uniqueness/check/immutability constraints. Czech source picker and paginated history. Always pending reconciliation; ledger_posted_by_observation=false means this operation did not post, NOT proof the loss was not already recorded elsewhere. No stock, valuation, reservation, cost, batch or order changes; no validation against book balance because actual loss evidence may disagree with book stock. No automatic posting, correction, disposal, source linkage or cross-type deduplication claimed. Two new Django regression methods not executed. Operational accounting and duplicate-source reconciliation require approved policy.


## I-01B.2a validation and next design — 2026-12-02
At review, exact executable SHA e0bad175216eaeba1909c7aa1e7a78b24a724e1b has workflow [46953542091](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46953542091) in progress; frontend job reports completed/success, backend and isolated Compose in progress. Do not mark 119 tests or overall CI passed until final job/log evidence. Earlier full green run 46951516179 at ba32e32e06dc19927f1c94484b23d7366e47a18c (117 tests twice) remains latest completed verified application. No executable files changed in this checkpoint.
Prepared [I-01B2-RECONCILIATION-DESIGN.md](I-01B2-RECONCILIATION-DESIGN.md) after examining inventory/services.py, inventory/views.py, inventory/models.py, inventory/valuation.py, production/raw_waste.py, catalog/services.py and the current Czech RawWaste UI. First proposed next bounded implementation after passing CI: read-only ledger review for each loss observation (I-01B.2b-read), no allocation or posting. Persistent settlement and stock mutation are separate policy-gated decisions. Existing raw loss records stay pending. No new business code, no merge/deploy. Preserve main and gh-pages.
