# Decision register

2026-12-02 reconstruction. User constraints are distinguished from engineering decisions recorded in current architecture. Update IDs with date, rationale, alternatives and impact when changed.

| ID | Kind | Decision / rationale |
|---|---|---|
| D-01 | User constraint | Preserve gh-pages manager demo; ERP in feature/erp-foundation; do not change main/demo as part of ERP work. |
| D-02 | User constraint | Czech UI; weekly planner and explicit edit/quick scheduling workflow. |
| D-03 | User constraint | One logical warehouse per plant with internal places, not several independent warehouses. |
| D-04 | Design | Modular Django monolith, PostgreSQL 17, React/TypeScript/Vite, Docker; shared DB and service-layer writes. Avoid distributed complexity for now. |
| D-05 | Design | Tenant/plant isolation server-side, explicit permissions, owner/deputy non-escalation, auditable reason and optimistic versions; UTC persisted, Prague display. |
| D-06 | Design | Exact Decimal quantities/money, immutable historical price and recipe revisions, idempotent writes and explicit unknown. |
| D-07 | Design | Stock ledger; planning reservations distinct from physical movements; measured batch linked to movements; no duplicate source posting. |
| D-08 | Design | Moving weighted average per plant/SKU across internal locations for internal management only; historical issue costs immutable, unknown values propagate; no statutory claim. |
| D-09 | Design | Batch void limited to erroneous nonphysical latest eligible batch; no destructive historical rewrite, real waste separate. |
| D-10 | Design | External integration read-only/staged for ZEMAN; Mapy transient preview optional; no automatic customer promise or equipment control. |
| D-11 | User constraint / design | Dispatcher confirms customer requests before booking; per-user rights, reviewable history, later evaluation. |
| D-12 | Release gate | No new module or merge/deploy until exact current ERP validation is observed; no real data in public repo. |
| D-13 | Documentation proposal | Repository is canonical handover; numbered requirements, task IDs and test evidence maintained each session. Roadmap ordering after 4K is engineering proposal, not fixed deadline or signed specification. |

Unresolved: accounting method approval, return/waste policies, portal identity, production security and recovery, employee metrics, vendor access, hosting, brand. See REQUIREMENTS. Do not invent business decisions.

D-14 (engineering sequencing, 2026-12-02): application evidence may be inherited across documented Git comparison proving identical source, tests, migrations, dependencies, applicable workflow and Compose. Platform helper separately pending. Applied once to green a91fafe before I-01A; cannot apply across new code. Exact new-code CI and review required before next business slice or merge.
D-15 (proposed limited policy): I-01A partial unconfirmed, undeparted job closure, no automatic order settlement or reopening; block subsequent confirmation until reconciliation. Manager approval needed for operational use.

D-16 (proposed limited policy): one measured concrete waste observation per existing batch before confirmation/departure, no raw-stock or monetary posting, block void and subsequent confirmation pending reconciliation. No inference of usable quantity; real operational use and correction/disposition require approval.

D-17 (proposed limited policy): raw material loss measurement registry only; pending reconciliation, not an inventory issue. No inference from book balance; no automatic cost, cross-source match, correction or disposal. Posting requires traceable nonduplicate stock issue and agreed policy; synthetic development only.

D-18 (engineering design): read-only raw loss ledger review of exact storage only; same-quantity indicator never proof or automatic settlement. Persistent link, posting, reversal and source policies remain unapproved.

D-19 (proposed limited policy): one measured return observation after trip return with positive loaded/delivered discrepancy; explicitly measured zero allowed, no assumed return. For measurement greater than discrepancy, separate reconciliation required. Never restore mixed concrete into raw stock. No automatic disposition, settlement, batch/SKU allocation or financial posting; real use requires policy approval.

D-20 (engineering design): plant-wide read-only return review queue; no automatic allocation, disposal, inventory posting or settlement. Corrected duplicate D-17 numbering for return observation to D-19; content unchanged.

D-21 (engineering design): purchase correction preparation via read-only receipt and subsequent location/plant valuation review. Requires both purchase and valuation read grants. No inferred lot ownership, correction eligibility, posting or historical cost rewrite. Remaining I-01 and actual I-02 posting policy-blocked; this preparatory slice may proceed without assuming those policies.

D-22 (proposed limited policy): one pending correction evidence record per purchase receipt; physical return measurement, documented signed net price difference or erroneous whole receipt distinguished. Evidence only, not approval or accounting correction; same source line cannot be reused as receipt/evidence for supplier. No settlement/revision until operational/accountant policy approval. Conservative first-slice one-record limit is not a permanent business rule.

D-23 (proposed limited policy): direct non-material expense evidence only when attributable to one planned order, explicitly not already included in another expense; positive net CZK. Five categories, no shared allocation, no automatic matching across registries or plants, absent amounts null, no full cost or profit. Manager/accountant must approve attribution, treatment of corrections, explicit zero and overhead allocation before operational use.

D-24 (engineering design): coherent order cost review requires both existing cost read grants. Material and direct evidence remain separate, known zero distinct from no evidence, no automatic unreconciled sum or margin. All categories present does not prove complete coverage. Shared costs, independent nonoverlap and reconciliation remain approval-dependent.

D-25 (engineering design): nonpersistent hypothetical proportional allocation by scheduled planned concrete volume, integer largest remainder with stable order-ID tie break. Not an approved actual expense allocation; no actual cost or margin mutation. Empty volume leaves whole amount unallocated; unknown historical classification rejects. Actual denominator, source reconciliation and allocation methodology remain approval-dependent.

D-26 (proposed limited policy): shared expense evidence per plant and documented exclusive date period; no automatic allocation, proration, period totals or accounting posting. Exact normalized source/request identity rejected in both direct/shared service paths within plant. Not proof of independent nonoverlap or completeness; allocation and correction require approved policy.

D-27 (engineering design): independent planner parity may proceed while accounting policies remain blocked. Notes/tasks are plant-scoped calendar items, fixed kind and three legacy priority labels, explicit edit/close/reopen, versioned updates and metadata-only audit. Separate read/write grants; no automatic reminders or notifications, note text revision archive, assignment or deletion in this slice. These are first-slice limits, not permanent business rules.

D-28 (engineering design): explicit order-local delivery correction requires dedicated plant-scoped grant plus existing order-write/plan rules, no confirmed/cancelled or reserved/started order changes. Keep saved data by default; explicitly choose current customer-specific CRM data using source fingerprint or enter one-off values. No wider CRM access, no price/schedule/CRM mutation. Audit records metadata and changed fields, not personal address/contact content. Conservative dependency guards are intentional until operational reconciliation is designed.

D-29 (engineering design): retain weekly calendar API and add scoped day/week/month projection; monthly summary omits individual customer/order/trip details, uses recognized scheduled concrete volume rather than actual production. Detailed cap 1000, monthly cap 10000, fail explicitly above limit; performance to be measured. Month links to day; notes remain weekly context. Printing separate next slice.

D-30 (engineering design): isolated authenticated internal planner print projection, not printing whole application DOM, no server PDF or issued document. Same calendar scope and filter, fresh coherent read snapshot, escaped content, restrictive CSP and no-store. Day/week customer names and item data remain operationally necessary; omit contacts, addresses, prices, codes and notes; month summary only. Browser copy handling and pagination acceptance pending.

D-31 (engineering design): explicit server-side per-user/per-organization calendar defaults, mode/status/optional plant only, current date on opening. Revalidate plant access, reject unknown fields/stale versions; never grant access or store order data. No critical audit event for private display setting. Order prefill and business settings remain separate.

D-32 (engineering design): repeat-order suggestions use current customer and active product identities only, explicit new quantities and default current commercial terms, fresh calculation preview and separate draft creation. No old manual override, order state, schedule, delivery, confirmation or reservation reuse. Existing calculation snapshots remain immutable after save; no new permanent linkage or automatic order creation. First slice requires all original products, normal calculation handles changed list/customer.

D-33 (engineering design): first legacy migration slice is local browser-only structural inspection of actual v3 export, with explicit bounds, invalid row retention and duplicate warnings, no server upload, no actual mapping or import. Legacy historical status is evidence only, not a confirmed ERP status. Do not copy prices, approval or delivery facts; actual import requires a separate scoped review and draft creation policy.

D-34 (engineering design): explicit manual legacy-row mapping review uses selected current customer/active concrete product in m³ and accessible plant, current default net price and exact-time duplicate candidates including cancelled orders. No automatic identity match or import. Whole backup stays local, selected mapping data and manual search terms sent only by explicit ERP actions. Cross-file provenance and stable identity, full service/delivery mapping and transactional draft-only import policy remain open.

D-35 (engineering design): first bounded legacy transfer is a single explicit current-price concrete-only draft, separate permission and preview/save, manually stable namespace plus SHA-256 exact source ID, organization-wide uniqueness and immutable provenance; reject any same-plant/customer/time candidate and changed snapshot. Source authenticity and namespace governance are not proven. Preserve origin on cancellation; no bulk, historical status, omitted-service transfer or destructive undo. Central source registration and provenance review remain next scope.

D-36 (engineering design, O-01E.3b): register planner identities separately from individual import rights. New namespaces are server-issued; previous namespaces can be adopted only if the organization already has immutable origins using them. Registry and normalized names are immutable; no automatic alias merge or identity certification. New imports require registration, while older exact request replays remain nonmutating. Normal order cancellation retains provenance and duplicate protection. Source correction/deactivation and reconciliation require a separate reviewed design.

D-37 (owner-approved limited deferral, 2026-12-03): owner explicitly accepted the proposed legacy-import restrictions and authorized O-02. Preserve immutable source/origin, no rename/delete/merge or exceptional re-import. Erroneous eligible unconfirmed draft may be cancelled only through the existing authorized workflow; retain origin. Suspected aliases are reviewed manually and disputed imports stopped operationally, not by an implemented automatic hold. Append-only corrections/reconciliation deferred to a separately approved phase. No bulk import, real-data use or deployment approval.

D-38 (engineering design, O-02A): resource schedule is a read-only projection of planned intervals and actual recorded trips, not resource availability. Current open trips remain visible outside selected day; no assumptions about shifts, maintenance or return estimates. No new permissions, write behavior or grade allocation.

D-39 (engineering design, O-02B.1): display immutable order grade demand without inferring actual trip grade. Existing aggregate trips remain unattributed; per-grade allocated/delivered/remaining unknown, not zero. Explicit future grade allocation and compatibility migration separate. No operational or accounting posting.
