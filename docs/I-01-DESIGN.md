# I-01 — production closure, measured waste, returns and reconciliation

Status: I-01A automated gate verified; I-01B.1 automated verified; I-01B.2a evidence-only source implemented, verification pending; remaining posting/returns proposed, 2026-12-02. Baseline reviewed: 75231305f7c1a9372bcc291cb51c60ee79869b5e. Scope R-06/R-08/R-09/R-10/R-14. The following is an engineering proposal, not approved accounting, operational or environmental policy. Original design follows; I-01A implementation differs by additionally requiring unconfirmed order and blocking subsequent confirmation. See implementation update below.

## Source constraints verified in review

- production/models.py: ProductionJob holds original planned quantity, produced_m3, cancelled, version and order/recipe; a cancelled job must have zero produced output. MaterialReservation is a planning amount. ProductionBatch is measured output; BatchInput links immutable stock issue; BatchVoid is one-to-one nonphysical correction.
- production/jobs.py: availability() derives remaining reservation using remaining/planned volume, rounds upward to .001; active jobs include all noncancelled jobs to prevent duplicate reservation by order/SKU. cancel() only works before any output. There is no distinct partially closed state.
- production/batches.py and corrections.py: recording writes actual measured stock issue once; void restricted to latest eligible nonphysical batch and no intervening pool changes. Never use void for real waste.
- transport/models.py and execution.py: trip holds order, loaded and delivered quantities and returned timestamp, but not a batch/SKU allocation or explicit measured return disposition. Loaded minus delivered is a discrepancy, not proof of actual returned quantity or usable material.
- inventory/services.py and valuation.py: stock ledger and plant/SKU valuation events; generic positive unpriced receipt invalidates unknown value. One plant warehouse with internal places. Existing receipt/issue reversal protection must remain.
- orders/services.py, actual_costs.py, inventory overview, permissions, frontend ProductionJobs/ProductionBatches must be considered when changing state. Do not assume order completion, shipment attribution or reuse of concrete.

## I-01A — close unfinished production job without rewriting history

Proposed minimal first implementation after gate:
1. Introduce immutable closure event per job (one-to-one PROTECT link, author/time/reason, expected version, request ID or equivalent idempotency proof, planned and produced snapshot). Original plan and measured produced quantity unchanged. For zero produced keep existing cancellation workflow; for fully produced existing completed display suffices. For first slice permit only 0 < produced < planned, order planned, no departed trip; broader reconciliation requires later agreed policy.
2. Use existing organization transaction lock and plant-scoped access, dedicated explicit permission (proposed production.close) added to permission registry, plant-scope set and Czech admin UI; no default grants to ordinary staff. Validate version and reason, same actor/same payload retry returns original event; conflicting retry rejected; immutable audit in same transaction.
3. Derive job closed state, remaining-to-produce=0 for operational planning, unmet plan=original planned-produced. Do not set cancelled=True or change production target/actual. Release remaining reservations in availability(); keep original reservation rows and historical quantities. Inventory overview should use same availability source. No stock or valuation movement at closure.
4. Guard new batch recording, batch void, cancellation and reserve-for-same-order/SKU where closure exists. Preserve one job per order/SKU policy; do not silently reopen or permit second full reservation. API exposes planned, produced, unmet, active remaining and closure metadata separately; existing version checks honored. Order remains planned, not automatically delivered/closed. Review order/transport guards; if later dispatch exceeds known output, do not claim linkage, defer broader fulfillment changes to O-02.
5. Czech UI: "Uzavřít částečně vyrobený úkol", explicit reason, planned/actual/unmet/released reservation preview, confirmation; history "Částečně uzavřeno". Preserve normal batch history and actual material cost report. No automatic closure.
6. Migrations additive, verify append-only protection with DB trigger patterned on BatchVoid; no historical fabricated closure events. Backup/rollback strategy before use. Update API/DATABASE/TESTING/ROADMAP docs and user guide.

Synthetic acceptance example: plan 10 m³, actual 4 m³, original cement reservation 3000 kg, remaining 1800 kg; closure preserves 10 and 4, unmet 6, releases 1800 kg planning commitment, no new movement/valuation, actual cost unchanged. No implication of customer acceptance for short delivery.

Tests: zero/full/cancelled/stale/version/unauthorized/cross-plant/cross-org/disabled modules/CSRF; same replay versus conflicting replay; concurrent closure versus batch record/void; no departure; no extra audit on retry; immutable closure event; accurate reservation release and unknown stock; existing reports unchanged; browser flow and Czech permission controls.

## I-01B — measured waste/yield loss

Separate physical events from erroneous bookkeeping. Proposal: immutable waste event with type, measured amount/unit, job/batch link where known, evidence/reference, actor/time, reason, request identity, optional disposition and approval. Distinguish:
- raw material loss before mixing: actual measured raw material issue only if not already included in a batch issue; linked ledger movement, valuation event and audit; no second posting for same material/source.
- waste of concrete already produced: record measured concrete output loss, not an additional cement/sand issue; never undo real batch or restore raw material. Keep produced total separate from usable/delivered amount. No automatic monetary write-off policy or reduction of measured output.
- yield discrepancy: compare measured values and recipe norms; flag incomplete/unknown, no fabricated stock adjustment.

Do not infer volume from mass without approved density/conversion. A physically wasted quantity may require separate disposal/legal record; no statutory claim. Decide with plant manager whether excess production outside plan is permitted; current batch cap remains until explicit approved separate design.

Synthetic tests: 4 m³ batch already consumed materials, 0.3 m³ recorded physical waste; batch still 4 m³, no extra raw-material movement; report 0.3 measured waste and explicit usable quantity only if definition accepted. Raw waste 5 kg not previously posted -> one authorized issue; replay unchanged; negative/excess amounts, duplicate source, missing evidence, foreign tenant, unknown costs, rollback on failure rejected or clearly flagged.

## I-01C — returns and physical disposition

No direct automatic restoration of cement or sand from returned mixed concrete. A trip return timestamp is not measured quantity. Show unallocated loaded-delivered discrepancy until measured evidence exists; separate measured return and disposition (discarded, verified recovered stock where policy permits, other/unknown). Proposed immutable return/reconciliation records with trip/grade/batch references only when actually known. No inference of SKU allocation from mixed-order trip. Do not post raw stock for mixed concrete; separate approved recovery SKU/unit/quality/location and valuation policy required for any usable reclaimed material. Unused raw material returns require verified quantity and traceable original issue, no double credit; keep out of ordinary standalone reversal if linked to a batch. Purchase returns/corrections are I-02, not here.

Synthetic tests: trip loaded 7, delivered 5, returned timestamp -> discrepancy 2 m³ but no assumed stock return; later measured 1.8 m³ return, 0.2 m³ unresolved, no raw-stock movement. Validate quantities, source/replay, concurrent posting, evidence, cross-scope, separate actual versus estimated costs; no invented zero values. No automated settlement while evidence incomplete.

## Explicitly unresolved decisions

Owner/plant manager: definition of usable output/waste, approved closure authority and whether closure after dispatch/partial delivery is permitted, reopen/replan workflow, traceability of concrete grades to trips, measurement source/units/tolerance, disposal and recovery policy. Accountant: management cost allocation to waste, recoverable stock valuation, adjustments/retention. Real data or external reports only via authorized private channel. These are not blockers to designing synthetic examples but block unsupported business posting behavior.

## Gate and execution sequence

V-4K exact current-head test evidence first. Then I-01A in one bounded change with migrations, service, permission, API/UI and tests; no new waste/return posting yet. I-01B and I-01C only after I-01A verified and relevant policies accepted. Each slice must preserve tenant isolation, organization lock, optimistic version, idempotency, append-only facts, Decimal precision, Czech UI and no changes to main/gh-pages. Report observed exact-SHA tests and limitations; do not merge/deploy. If policy or CI blocks a slice, record it and do not invent results.

## I-01A implementation update
Implemented limited closure before confirmation and departure; later order confirmation blocked until separate reconciliation. No change to plan or actual, no warehouse posting. Dedicated production.close grant, immutable event, Czech UI and regression tests. This is synthetic development, not approved operational policy. Full exact new-code CI pending.

## Current continuation — I-01A source implemented, verification pending
Green full application evidence run 46940674828 at a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f (110 tests twice). Recorded Git comparison to eb164e6c2bb55d9e8777145ba1bbc3866bd2266f found only docs and Windows helper differences, so application gate considered verified for starting this bounded task; Windows helper remains pending and no claim that later SHA was tested. I-01A adds new executable source, so exact-head full CI is now required before further implementation. No merge/deploy. I-01B/C remain planned; no real operational/accounting policy inferred.

I-01A executable source checkpoint: c10152e4cf7f71612ee566c30fcc91b537920607; exact-head CI queries returned no runs during review. Last green source a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f, run 46940674828 (110 tests twice). That evidence was accepted for the unchanged pre-I-01A application after Git comparison, NOT for I-01A. Windows helper remains separately pending issue #3. No new business slice, merge or deployment until I-01A full CI and review.

## Current I-01B.1 scope (supersedes earlier checkpoints)
I-01B.1 implemented in source only: one immutable measured concrete waste observation per nonvoid batch before order confirmation/departure; explicit plant-scoped production.waste.record, positive Decimal m³ <= batch volume, evidence reference, reason, request identity, version, atomic audit and same-payload replay. Plant-wide duplicate reference/request guarded under organization lock. No raw material movement, valuation, change to produced quantity, reservation or cost; no inferred usable/delivered amount. Void and order confirmation blocked pending separate reconciliation. No correction/reopen workflow, raw waste posting, disposal or financial allocation. Czech form and history; two new Django tests not executed. This is a conservative synthetic development proposal, not approved operational policy. Full exact new-code CI required before further executable changes.

## Current I-01B.2a scope
I-01B.2a implemented in source only: append-only measured raw material loss evidence per plant and existing material storage place (kg/t/m3), explicit production.raw_waste.record with scoped production/inventory read prerequisites. Decimal quantity, matching unit, unique normalized measurement reference and request ID per plant, actor/time/reason, exact same-actor replay, atomic audit and DB uniqueness/check/immutability constraints. Czech source picker and paginated history. Always pending reconciliation; ledger_posted_by_observation=false means this operation did not post, NOT proof the loss was not already recorded elsewhere. No stock, valuation, reservation, cost, batch or order changes; no validation against book balance because actual loss evidence may disagree with book stock. No automatic posting, correction, disposal, source linkage or cross-type deduplication claimed. Two new Django regression methods not executed. Operational accounting and duplicate-source reconciliation require approved policy.
