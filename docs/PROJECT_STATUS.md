# Current project checkpoint

## Fresh production and stock views

The production queue, job availability and warehouse balances reload when users open their modules. Draft state is retained across workspace navigation. The browser shift scenario covers the complete synthetic workflow and employee activity across two sessions.

## Local training and staff oversight

The local DEMO contains 15 customers, 30 orders, 12 products, 33 calculations, seven trips, six storage locations and purchase receipts, four recipes, three production jobs, one batch and six months of synthetic ZEMAN analytics.

Administration includes an organization-scoped employee profile and a request history with successful and failed outcomes. The profile uses existing membership data. Background traffic is excluded from the request history, which covers recognized write routes, sessions and selected sensitive views from the point the feature is enabled.

Organization links and reloads resolve the requested organization against the authenticated session memberships.

Dispatch now shows due deliveries without a recorded production batch or departure. Local training data is held in its own organization and follows the normal order and transport workflow.

The day and week calendars show adjacent bookings by exact minute and reject new or moved orders at an occupied minute on the same plant. The header payment star reads from the latest verified receivables snapshot when the user has commercial access.

Supplier pump status is indicated by the color of the full pump row in the calendar card, with status text available to screen readers.

Calendar cards use red pending and green confirmed supplier pump rows, a saved winter flag and warning explanations.

Day and week dispatch cards show the saved delivery contact, order fraction and net total alongside a short concrete description. The authenticated order scope applies to these fields.

## ZEMAN monthly analytics

ZEMAN can now value the matched material lines using public Defbeton catalog prices. The production analytics view uses the current documented reference price against historical quantities.

The production screen displays locally imported plant-scoped monthly reports and volume-weighted historical recipe estimates. The graph uses the actual and recipe columns from the material consumption report.

## ZEMAN report discovery

Private source PDFs are available locally for reconciliation and import into the monthly analytics view.

## Local encrypted database backup

The installed Windows task produced an encrypted copy of the running ERP PostgreSQL database on C:. The archive decrypted and restored into a temporary PostgreSQL 17 container without network access. The source and restored counts matched for migrations, plants, orders and audit entries. The recovery identity is protected by the current Windows user account.

## Dispatch shift workflow

Planning an order and confirming a supplier pump refresh the existing Transport view. Recording departure, delivery and return refreshes the order calendar. Timetable and fulfillment reads retain their existing plant and organization scope.

## ERP color theme

The signed-in ERP and its sign-in page have a Czech dark-mode toggle. The browser stores the preference. The shared palette covers the workspace, module panels, calendar cards, dialogs, native form controls and state indicators.

## 2026-12-03 — Clear order times and late slots

Day and week views use hourly rows through 18:00. Occupied rows show the exact time on each order card and grow independently by day. Orders or timed tasks after 18:00 add a row at their actual time in the relevant column. Users can enter any minute in the order form, including later deliveries through the out-of-hours action. Drag review uses the target row's time.

## 2026-12-03 — Quick moves and external pump confirmation

The order offers a schedule-only quick move. Day and week views support dropping a movable card into an hour or onto a day heading. The review confirms the selected customer, quantity, concrete, pump and both terms before one versioned save. Dropping onto a time row proposes the displayed time. A day heading keeps the current time. The existing controls for customer-confirmed orders and transport and production reservations still apply.

Orders with a rented pump start with supplier confirmation pending. Authorized staff record and may revoke the supplier's confirmation. A changed term, delivery address, pump type or boom length clears the confirmation. Order and plan views display the pending state. Pending supplier confirmation blocks customer confirmation and vehicle departure. The pump note is stored with delivery details and its text is redacted in audit.

## 2026-12-03 — Values in order history

The order dialog compares the previous and new Czech display values for the delivery time, status and customer confirmation. New delivery corrections record changes to fraction, pump type and boom length in the audit. Earlier delivery records without values retain their field labels. Free-text addresses, contacts and notes are redacted.

## 2026-12-03 — Unified order editing

The order dialog accepts schedule, delivery and internal status changes together. An atomic operation checks the order version, applicable plant permissions and operational dependencies. Routine saves have a system audit reason and status changes require the editor's reason. Recording customer confirmation uses the existing dedicated permission.

## 2026-12-03 — Readable order history

The order dialog summarizes creation, delivery corrections, schedule and status changes, confirmations and legacy imports. Delivery fields have Czech names.

## 2026-12-03 — Demo weekly dispatch actions in local ERP

The weekly plan has fourteen editable checklist rows, daily note fields and weekly priority notes with automatic saving. Timed tasks appear with the orders in each hour. Untimed tasks have their own section below the grid. Task forms support details, categories, colors and rescheduling. Print settings offer a separate export including internal tasks and notes.

## 2026-12-03 — Concrete options grouped in the order form

The new-order dialog places fraction and pump directly below concrete class and quantity. The driver note follows the delivery contact fields.

## 2026-12-03 — Common ERP navigation and populated local catalog

The planner, production and remaining modules use the same light navigation and keep organization and account controls in the sidebar. The local DefBeton catalog contains 110 supplier products, including 21 concrete variants. The import recorded 107 published net prices with their source and left three products without a fixed price.

## 2026-12-03 — Demo-style order and planner dialogs verified locally

Calendar slots and the searchable order list use the same order dialogs. Order details open read-only. Staff with appropriate grants can edit the delivery fields, change the status or move the delivery with an audit reason. From a slot, staff can select a customer and concrete grade, review the calculated price and save a draft in the same dialog. The separate notes view and timed tasks use the shared ERP planner-item records. All 174 isolated backend tests and ten local Chromium scenarios passed. The local Docker workspace applied the optional task-time migration.

## 2026-12-03 — Demo-style ERP weekly planner verified locally

The full-width planner now shows aligned hours in each weekday, stacked weekend schedules, delivery cards with status colors, and a rail for weekly tasks and notes. Hourly cells open the ERP order editor with the plant, delivery date and time preset. All ten local Chromium scenarios and the isolated frontend build passed.

## 2026-12-03 — ERP workspace and first-run guidance verified

The local Docker ERP now has a styled sign-in screen, a workspace with separate views for available modules and an overview that guides new owners to setup. The entry points follow the selected organization and its grants. All nine local Chromium scenarios and the isolated frontend build passed.

## 2026-12-03 — dedicated Docker disk verified on Windows

A separate WSL 2 distribution runs the Docker development stack from its own VHDX. The Windows launcher and the ERP's loopback URL are documented in [ERP development](ERP-DEVELOPMENT.md). The PostgreSQL cluster identity and all 46 applied migrations survived a restart of the distro. Isolated Compose validation passed with 173 backend tests and the frontend build. Exact-source GitHub CI for O-02C remains pending.

## 2026-12-03 — O-02C reservation editing verified locally

Dispatchers with scoped planning rights can edit a reserved trip before departure. The change retains the order, validates resource conflicts and grade allocation, requires both versions and a reason, and records an audit event. Confirmed orders retain their grade and volume until confirmation is withdrawn.

The local changes are based on `f107968ee445b78b4a0a00b8c5bfdbbd04b86c73`. Windows checks passed with 173 backend tests, eight Chromium scenarios and six parser tests. The TypeScript check, Vite build, migration drift check and both Compose configuration checks passed. The local ERP restarted and responded through Vite. Exact-source GitHub CI remains pending.

## 2026-12-03 — O-02B.3 verified and Windows development checkout running

Exact ERP commit `f107968ee445b78b4a0a00b8c5bfdbbd04b86c73` passed the backend, frontend, Compose and Chromium jobs. [GitHub Actions run 47130255450](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47130255450)

The local Windows checkout ran the ERP on native PostgreSQL 17.12 with 169 backend tests and 7 Chromium scenarios passing. The frontend build and its six parser tests passed. The original planner also ran on Windows after fixing Czech console encoding and stale search totals. O-02C is the next ERP phase. Docker Desktop failed during WSL bootstrap on this computer, so local container execution is pending.

## 2026-12-03 — O-02B.3 core acceptance VERIFIED; final grade UX and coverage refinement
Exact tested SHA `60eda06156bb1d905ada43e87e39427a6c02bc8c`: [run 47129077217](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47129077217) and [run 47129065270](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47129065270) completed SUCCESS all four jobs. Native 169/169 in 34.172s (job 144333493706), isolated 169/169 in 26.851s (job 144333494145), six parser tests per build, Compose exits 0/0. Chromium 7/7 in 35.251s (job 144333493935) and 30.788s (job 144333445094), both B.3 booking markers; observed concurrent distinct-resource grade cap and actual upgrade with historical record preserved. Added one-click quantity suggestion (minimum of current selected-grade remaining, aggregate remaining and selected mixer capacity, in integer thousandths), per-grade remaining hint, revision-scoped grade data and same-order refresh; no automatic booking or capacity/availability guarantee. Extended existing grade booking tests, not new redundant browser methods: foreign/nonconcrete/reader denial, partial delivery reopens only the affected grade, and browser suggestion 6, 8, 2 with no writes before submit. Expected 169 backend, 7 browser; exact new-code CI pending. No new migration, no production/stock/finance changes. O-02C design prepared below; implement only after this final B.3 checkpoint is green. Preserve main and gh-pages; no merge/deploy.

## 2026-12-03 — O-02B.2 automated VERIFIED; O-02B.3 acceptance implemented
Exact SHA `a5d2038bbff31f26a9e12b6205ebd259a8107c73`: [run 47126270430](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47126270430) and [run 47126257437](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47126257437) both SUCCESS all four jobs. Native 167/167 (52.080s, job 144323408409), isolated 167/167 (40.622s, job 144323408010), six parser tests per build, Compose exits 0/0. Both logs confirm migration 0004 and no migration drift, grade caps/confirmation and single-grade compatibility regressions passed. Chromium 6/6 (26.982s, job 144323408369) and 6/6 (33.202s, job 144323364607), existing review scenario only. Added two TransactionTestCase methods: concurrent grade cap with two actors and distinct resources (one succeeds, one rejects, one audit); actual upgrade from 0003 to 0004 with historical fixture in disposable test DB and unchanged values, null grade. Added seventh browser test: mandatory multi-grade selection, reject 7 m3 for 6 m3 line, create 6+8+2 m3 bookings, updated remaining volumes and confirmation eligibility, no other operational rows. These tests are implemented, not yet observed; expected 169 backend and 7 browser methods. No application or production migration changes this checkpoint. Further role/foreign-grade and partial-delivery evidence pending. Preserve main/gh-pages, no merge/deploy. Next verify exact new SHA and close O-02B.3 before O-02C.


## 2026-12-03 — O-02B.1 browser VERIFIED; O-02B.2 planned grade assignment implemented
Exact SHA `a3bca948a4e0d1da1d89b15fa32a41a944d914e0`: [run 47125231788](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47125231788) and [run 47125217272](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47125217272) both SUCCESS in all four jobs. Native 165/165 (51.420s, job 144319682018), isolated 165/165 (28.192s, job 144319681758), six parser tests per build, Compose exits 0/0; Chromium 6/6 (32.104s, job 144319681234) and 6/6 (20.829s, job 144319630019), both dedicated B.1 markers. Added nullable protected planned_product FK (0004), no backfill; single-grade new reservation compatibility, explicit multi-grade selection, per-grade and aggregate caps, multi-grade unknown legacy guard, exact per-grade confirmation, immutable snapshot labels, separated known/unknown quantities and Czech selector. Historical fixture tests explicitly simulate null rather than create new ambiguous trips; no production/stock writes or physical grade claim. Two new backend tests, expected 167; migration/drift/new-code CI and expanded concurrency/migration/browser evidence pending. No merge/deploy. Preserve main/gh-pages.


## 2026-12-03 — O-02B.1 automated VERIFIED; browser scenario implemented; B.2 design drafted
Exact SHA `1331e61451962dbb6267a973e5d9bd47de2cdd9b`: [run 47123373430](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47123373430) and [run 47123361971](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47123361971) both completed SUCCESS in all four jobs. Native 165/165 in 37.601s (job 144313042417), isolated 165/165 in 34.934s (job 144313042397); both grade-review tests passed in both environments. Six parser tests per build, Compose exits 0/0. Chromium 5/5 in 24.960s (job 144313041980) and 30.110s (job 144312997184); existing browser tests only, not dedicated grade review. Added sixth browser method to exercise real authenticated Czech grade review, immutable snapshot labels, service exclusion, unknown cells, aggregate unattributed volume, switching two orders, no private address/price and unchanged operational counts. Test implemented, not executed. Reviewed transport booking, confirmation, execution, production jobs/batches and order services; documented B.2 compatibility and test boundaries. No new application behavior or migration in this checkpoint. Next exact new SHA CI, then implement bounded grade assignment if green. No merge/deploy. Preserve main/gh-pages.


## 2026-12-03 — O-02A VERIFIED; O-02B.1 grade review implemented
Exact SHA `97687f5949a6492be853af287510409ee4f48814`: [run 47122585087](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47122585087) completed SUCCESS all four jobs. Native 163/163 in 37.750s (job 144310239987), isolated 163/163 in 32.627s (job 144310242674), six parser tests per build, Compose exits 0/0. Chromium 5/5 in 28.996s (job 144310239677), companion browser 5/5 in 28.312s (job 144310146305); both logs show O-02A Czech daily schedule marker. Companion 47122559441 all four jobs individually succeeded at observation. Both schedule regression tests passed native and isolated. Technical O-02A acceptance verified; load/operational availability/pilot not certified. Started O-02B.1 read-only grade review: immutable calculation snapshot concrete m3 items, existing trips explicitly unattributed, unknown per-grade quantities null, aggregate volumes separate, scoped GET/no-store/coherent read/bounded result, Czech UI under selected planned order. No new trip allocations or production attribution, no migration, no booking/confirmation changes. Two new backend tests implemented (expected 165); exact new SHA unverified. Next verify CI and browser review, then O-02B.2 design/implement explicit per-trip grade allocation with legacy compatibility; do not infer actual grade from planned quantity or automatically backfill existing trips. No merge/deploy. Preserve main/gh-pages.


## 2026-12-03 — O-02A first CI failed; isolated clock fix and browser scenario implemented
Exact SHA `bbabf624020f800ab0e60d24a2b77f98c9b2b26a`: [run 47121758327](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47121758327) and [run 47121744774](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47121744774) failed. Native job 144307350302: 163 tests, 1 failure in 37.830s; isolated job 144307349616: 163 tests, same failure in 26.067s, backend exit 1/frontend exit 0. New schedule test received 401 because patching transport.timeline.timezone.now modified Django's shared clock, causing session expiry; the other new schedule test passed. Frontend builds passed; companion Chromium 4/4 in 22.518s (job 144307350010), original browser job 144307309158 failed during dependency setup (APT unable to locate fonts), before running tests. Changed the schedule's clock to a local imported alias and patched only that alias in its test, leaving session and authorization checks intact. Added fifth browser test for Czech daily schedule, real authenticated browser/API, mixer/driver/pump associations, cross-midnight, overdue open trip on other dates, refresh, private address/customer exclusion and no DB/audit writes. Uses synthetic fixtures only. Expected 163 backend and 5 browser tests; exact new SHA unverified. No CI infrastructure workaround without repeatable evidence; no migration or change to booking/authorization logic. O-02A remains pending verification. No merge/deploy. Preserve main/gh-pages.


## 2026-12-03 — owner decision accepted; O-02A implemented, validation pending
Owner explicitly approved the proposed import restrictions and instructed continuation to O-02 (D-37). O-01E.3c technical acceptance VERIFIED; correction/reconciliation deferred, not implemented. Baseline `d26d28f318da9a089599514e506f2cf232586cf1`: [run 47120782671](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47120782671) all four jobs success; native 161/161 (50.586s, job 144303908959), isolated 161/161 (33.311s, job 144303909570), six parser tests per build, Chromium 4/4 (17.786s, job 144303909498), isolated exits 0/0. Companion run 47120793920 success. Reviewed current transport reservation/execution/progress/views, planner projection and Czech Transport UI. First bounded O-02A implementation: read-only daily resource schedule with planned and observed intervals, current open trips even outside selected day, local offset-aware times, scoped grants, bounded complete response, no contact/price data, no availability inference, no writes. Two new backend regression methods, expected 163 tests; not executed at new SHA. No migration. See [O-02 design](O-02-DESIGN.md). Next: verify exact new-code CI and browser schedule flow; only then grade-specific allocation design. Preserve main/gh-pages, no merge/deploy. Accounting settlement/actual allocation, Windows helper and pilot remain separately pending.


## 2026-12-03 — O-01E.3c technical browser acceptance VERIFIED; owner decision pending
Exact tested SHA `57816c31991d18a81eae70b4d8db33d721f1c9dc`: [run 47118493611](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47118493611) and [run 47118506251](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47118506251) both completed SUCCESS in all four jobs. Native 161/161 backend in 38.378s (job 144295867064), isolated 161/161 in 27.115s (job 144295868139), six parser tests per build, Compose exits 0/0. Chromium 4/4 in 26.667s (job 144295868132) and 26.471s (job 144295906406); Playwright 1.65.3, bundled Chromium 159.0.8154.6 build 1255, Django 5.2.20, PostgreSQL 17, UTC 13:43–13:44. Both log sets confirm all B01–B14 stage markers; native log confirms separate real PostgreSQL concurrent import and concurrent registration regressions passed. See the [final matrix audit](O-01E3C-ACCEPTANCE-DESIGN.md#final-technical-acceptance-audit). Technical acceptance of the bounded single-concrete-row synthetic workflow is VERIFIED. Not production acceptance, historical bulk import, semantic deduplication, automated reload recovery or unimplemented invoice/payment testing. No application, test, dependency, workflow or Compose changes in this checkpoint; retain exact tested SHA evidence. First remaining decision: owner review of source correction/reconciliation policy before O-02 per current handover. Recommended conservative boundary: preserve immutable source/origin, no rename/delete/merge/re-import exception; cancel erroneous unconfirmed draft only through existing authorized workflow; investigate suspected aliases manually, halt transfers from disputed source operationally (no new automatic hold implemented); defer any append-only correction or alias reconciliation workflow to separately approved phase. Owner may explicitly approve this limited deferral and proceed to O-02. Do not infer consent from a generic continuation request. Accounting settlement/actual allocation policy, Windows helper issue #3 and private pilot remain separate gates. No merge/deploy. Preserve main and gh-pages.

### Historical checkpoints (retained)


## 2026-12-03 — expanded browser assertions VERIFIED; double-click, cancellation and eligibility coverage extended
Exact SHA `ad68918bd1fc1547de056223fb4e7207f46d5e05`: [run 47111402782](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47111402782) and [run 47111413880](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47111413880) both completed SUCCESS in all four jobs. Native 161/161 in 29.138s (job 144270816138), isolated 161/161 in 33.644s (job 144270816083), six parser tests per build, Compose exits 0/0. Chromium 4/4 in 21.912s (job 144270815513) and 21.561s (job 144270857007), with observed B08 contact and same-time conflict rejection and B07/B09/B14 exact preview payload, calculation and redacted audit markers. Extended B10 to exercise actual mouse double-click while the first save request is held, assert busy controls and a single request before forwarding it to the real server, then lose the committed response and retry. Extended B12 with a different backup after cancellation and changed term, requiring source identity rejection in UI. Extended B13 with historical status, notes, fraction, incomplete mapping and direct non-concrete/malformed payload denial, and B06 with authenticated cross-tenant and plant-scoped order-detail denial. These extensions are implemented, not yet observed. Invoice/payment features are not implemented; no invoice posting assertion can certify a future module. Full gate stays pending exact new SHA and final coverage review. No business logic changes; correction/reconciliation remains a proposed policy, not approved for implementation. No merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — fourth browser slice VERIFIED; payload/contact/conflict assertions extended
Exact SHA `aaa1091ecdbd3f8367035200a647f3a83ae3a589`: [run 47110851412](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47110851412) all four jobs individually completed SUCCESS. Native backend 161/161 in 42.741s (job 144268927804), isolated 161/161 in 26.571s (job 144268927844), six parser tests per build, migrations/drift, TypeScript/Vite, Compose and cleanup; isolated exits 0/0. Chromium 4/4 in 16.924s (job 144268927881) confirms B04 adoption of an old namespace with origin and order unchanged, B05 registry pagination/reset, B11 recovery by authorized detail lookup after lost response and reload, rejection of duplicate even with changed term, plus previous markers. No automatic recovery after reload claimed. Extended first test to verify full selected preview payload, returned customer/contact/address/date, linked saved order and calculation, redacted source/draft audit, no confirmation or operational posting; extended third test to change customer contact after review and to insert competing real order at exact same term, assert both stale saves rejected with unchanged DB/audit counts (B07/B08/B09/B14). These extensions are implemented, not yet executed. Remaining matrix variants include explicit browser double click/busy and post-cancellation distinct-backup UI and permission/detail variants. Correction/reconciliation policy remains proposed, not implemented or owner-approved. No business logic changes, no merge/deploy. Preserve main and gh-pages. Next: verify exact new SHA and close remaining coverage before O-02.



## 2026-12-03 — third browser slice VERIFIED; adoption/pagination/reload slice implemented
Exact SHA `891ce787d578ed4803c28b7a3ace121c1fb33d0b`: browser job 144266942888 ([run 47110290628](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47110290628)) completed SUCCESS, Chromium 3/3 in 13.919s, with B06/B13 subset (role, foreign plant and tenant denial, pump and invalid row blocked) and B08 subset (stale price rejected, fresh price preview) plus all prior markers. All four jobs of that run individually reported success at observation. Companion [run 47110280552](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47110280552) native backend 161/161 in 51.033s (job 144266906865), isolated 161/161 in 33.668s (job 144266906856), frontend six tests and isolated exits 0/0; companion browser log was not yet available when inspected. Added fourth synthetic Chromium test: adoption of earlier namespace without modifying existing origin/order, 51-source registry pagination and reset, commit with lost response then browser reload and duplicate rejection even when changed scheduled time removes exact-time candidate (B04/B05/B11). Test uses real PostgreSQL fixtures, no real data, no production code changes. New test not yet verified. Full gate remains pending (including remaining B07/B08/B10/B12/B13/B14 variants and correction-policy approval). No merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — second browser slice VERIFIED; permission/stale-price slice implemented
Exact SHA `c17a0d2c93ba499f07e858e684b2df290225bbb3`: [run 47107976976](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47107976976) and [run 47107987421](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47107987421) both completed SUCCESS in all four jobs. Native 161/161 backend in 33.098s (job 144258744904), isolated 161/161 in 42.758s (job 144258745323), six parser tests per build, migrations/drift, TypeScript/Vite, Compose and cleanup; isolated exits 0/0. Chromium 2/2 in 5.812s (job 144258745485) and 2/2 in 8.429s (job 144258783973). Both logs confirm previous markers plus B03 registration lost response, exact replay and normalized duplicate, and B05 subset source switch and refresh invalidate the reviewed transfer. Registry pagination remains pending. Added third synthetic Chromium test for importer without source-management grant, no-import user, foreign tenant/plant, pump and invalid quantity blocked by UI, stale price rejection and fresh price preview (B06/B08/B13 subsets). New test implemented, not yet executed. Full B01–B14 matrix is not complete; adoption, registry pagination, reload-after-lost-response, double-click and additional variants remain pending. No new business behavior, no merge/deploy. Preserve main and gh-pages. Next: verify exact new SHA and close remaining coverage before O-02.



## 2026-12-03 — first browser acceptance slice VERIFIED; next slice implemented
Exact SHA `6949321c5865098a5fd100dbe6fecde824da530a`: [run 47107444294](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47107444294) and [run 47107455630](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47107455630) both completed SUCCESS in all four jobs. Native 161/161 backend in 40.216s (job 144256889325), isolated 161/161 in 34.443s (job 144256889196), six parser tests per build, migrations/drift, TypeScript/Vite, Compose and cleanup; isolated exits 0/0. Chromium LiveServerTestCase on PostgreSQL 1/1 in 5.333s (job 144256889020) and 1/1 in 7.017s (job 144256927761), with observed stage markers B01, B02, B07, B09/B10 and B12/B14. Verified actual login, local JSON preview and outgoing-request privacy checks, initial DB counts, mapping, source registration and audit, preview/hash and no-write counts, committed draft with deliberately lost response, same-request 200 replay, normal cancellation, retained origin and duplicate rejection, operational counts unchanged. These markers establish the assertions in the first test only, not every requirement of the 14-row matrix (e.g. double-click, distinct backup, pagination, role denial, adoption, stale price and recovery across reload remain pending in browser). Added a second browser test for B03 registration lost-response/replay, altered payload and normalized label rejection, and B05 source switch/refresh invalidation (pagination still pending). This new test is implemented, not yet executed. First unfinished gate remains O-01E.3c; run exact new SHA and extend remaining matrix only after green. No application changes, no merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — O-01E.3c browser locator correction; acceptance pending
At `ed930537384ed108abc885f1f44cc75dc2879b6b`, [run 47107061161](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47107061161), browser job 144255563881 executed login, JSON local preview, the no-raw-ID/unrelated-row outgoing-request assertion and the initial eight-table zero-count PostgreSQL assertion successfully, then timed out selecting the plant using get_by_label("Betonárna", exact=True). Native backend and frontend jobs reported success; Compose and companion run were still executing at observation. The actual React label contains nested select/options; exact label matching is a suspected locator issue, not a confirmed application defect. Changed the test to use explicit parent XPath and scoped, unique comboboxes inside the inspected mapping/source/cancellation sections, with explicit visibility and selected-value assertions. Added synthetic stage markers for diagnosis. No application/UI logic change, no bypass of authorization/CSRF or DB checks. Exact new-code CI and remaining matrix coverage required; O-01E.3c remains blocked. No merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — O-01E.3c browser/ORM isolation correction; acceptance pending
At `dd4769d00250f4d0dc4ce0f9b79e822bda884dae`, [run 47106534790](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47106534790) and [run 47106528852](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47106528852) passed backend, frontend and isolated Compose; run 47106534790 logs native 161/161 (37.780s), isolated 161/161 (33.975s), six parser tests per build and isolated exits 0/0. Previous esbuild ETXTBSY did not recur. Browser jobs 144253731255 and 144253709791 started the live server and executed the test through real login and local JSON preview; both failed at the first DB count with Django SynchronousOnlyOperation because Playwright sync API uses an event loop in its thread. Moved all in-browser ORM reads into a separate synchronous worker thread with explicit connection cleanup, returning only scalar/tuple results. No async-safety bypass, no weakened DB assertions, no changes to application settings/business logic. Exact new-code CI and remaining matrix coverage required; O-01E.3c not accepted. No merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — O-01E.3c live-server startup correction; browser gate pending
At `a636c9a7134a1fd5f51d6df58ac8ef557f16294a`, Playwright installation and Chromium setup succeeded. Both [run 47104805677](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47104805677) (browser job 144247649689) and [run 47104795696](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47104795696) (browser job 144247613513) failed before the test body: Django LiveServerTestCase static/media WSGI handler called str.startswith with a bytes prefix because the URL setting was unset. Vite started, but proxied health requests returned server errors; zero browser tests executed. Added explicit distinct test-only STATIC_URL and MEDIA_URL overrides, not global runtime configuration. This addresses the observed startup error; exact new-code execution remains required. Native backend/frontend jobs passed both runs. Isolated Compose passed companion run 47104795696 (161 backend tests in 24.524s, six parser tests, exits 0/0); run 47104805677 isolated backend succeeded but npm esbuild binary validation failed with ETXTBSY (job 144247649767), frontend exit 1, cleanup succeeded. Treat as a separate observed intermittent failure, not a proven application defect or guaranteed transient; no speculative retries or weakened checks. Recheck both isolated and browser jobs at new SHA; investigate if ETXTBSY recurs. No business logic changes, no gate promotion, no merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — O-01E.3c dependency correction; browser gate pending
At `4afdea87222832905815105fde6ed2dc0e6a8f4f`, [run 47095995214](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47095995214) failed only in the browser job: pip reported no distribution for the incorrectly pinned Python package playwright==1.51.1 (job 144216978305). The browser test did not execute. Backend 161/161 (38.331s), isolated backend 161/161 (24.708s), frontend 6/6 in both environments, migrations and Compose jobs successful; isolated exits 0/0. Companion run 47095988867 also failed. Corrected the CI-only pin to playwright==1.65.3, a version explicitly listed as available by the failing pip log. This is a dependency-selection decision, not evidence that installation or browser execution succeeded. No application changes or new scenario coverage. Run the exact new SHA and inspect the browser job; O-01E.3c stays blocked until actual acceptance evidence, and additional matrix scenarios remain pending. No merge/deploy. Preserve main and gh-pages.



## 2026-12-03 — O-01E.3c browser harness implemented, evidence pending
Baseline `f3d54aa2f1eaf7dc05cf55d84d4ff2d5e759c4fb`: [run 47092532098](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/47092532098) and 47092521904 both report success. Added a separate GitHub Actions Chromium job, explicit Django LiveServerTestCase with real PostgreSQL, Vite loopback-only test configuration, actual login/CSRF, synthetic backup, source registration, reviewed preview, lost response after server commit, identical retry, normal cancellation and duplicate rejection. DB counts assert no stock movement, production job, material reservation or trip. The test is a first bounded slice covering parts of B01/B02/B07/B09/B10/B12/B14; it does not cover all matrix rows. No observed browser execution at this checkpoint, no gate promotion. Run exact new-code CI and inspect browser log; fix failures before adding more scenarios. No application behavior changes, no production data, no merge/deploy. Playwright is a CI-only pinned dependency; ordinary frontend/backend dependencies and runtime remain unchanged.



## 2026-12-03 — O-01E.3c continuation checkpoint
Exact inspected HEAD `e617bdf4abb95c61fa19400a8034626eb0ed468f`: [run 46984226189](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46984226189) completed successfully, all backend/frontend/Compose steps successful. Native backend 161/161 in 41.615s (job 143833406429); isolated backend 161/161 in 45.822s (job 143833406362), six parser tests per build, TypeScript/Vite, migrations/drift, Compose checks and cleanup; isolated exits 0/0. Companion run 46984214670 reports success. This is actual log evidence at the inspected SHA, not browser acceptance.
[O-01E.3c browser matrix and correction proposal](O-01E3C-ACCEPTANCE-DESIGN.md) prepared from inspected source. All B01–B14 PENDING; browser runtime not available in this session, no browser execution, no application changes, no new business phase. Correction/reconciliation policy proposed only, not approved. First unfinished gate remains O-01E.3c. No merge/deploy; preserve main and gh-pages.

### Prior checkpoint

2026-12-02 — O-01E.3a and O-01E.3b automated VERIFIED; browser acceptance pending. Draft PR #2.

O-01E.3a automated gate observed at `20d82d3f15c042f6915618f3c5a1ae35b972a323`: [run 46981392890](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46981392890), all three jobs/steps successful. Native backend 155/155 in 47.927s (job 143823130100), isolated backend 155/155 in 43.934s (job 143823130674), six parser tests in each frontend build (native frontend job 143823130615); check, migrate, drift, both Compose configurations and isolated cleanup passed; isolated exits 0/0. PR run 46981407895 also reports success.

O-01E.3b adds an immutable organization-wide source registry, separate `orders.legacy_sources.manage` grant (all-plant membership), normalized unique label, server-issued namespace for new sources and explicit adoption of namespaces already present in immutable origins. Registration is atomic with a redacted audit and same-author exact request replay. New draft previews/saves require a registered source; an exact replay of an already saved older request remains available. Czech source selection replaces free UUID entry. Order detail exposes scoped provenance and preserves it through normal authorized cancellation; cancellation never releases source identity.

O-01E.3b automated gate VERIFIED at `d290b538dc11a8ce1e451f0473e6220d4f66dfb4`: [run 46983655911](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46983655911), all jobs/steps successful. Native backend 161/161 in 51.452s (job 143831345618), isolated backend 161/161 in 34.472s (job 143831345053); all four new registry/provenance regression methods and both real PostgreSQL concurrency tests passed in both environments. Six of six parser tests per build, TypeScript/Vite (native frontend job 143831345477), Django check/migrate/drift, both Compose checks and isolated cleanup passed; isolated exits 0/0.

First unfinished task: O-02B.1 exact-head validation and browser acceptance of grade demand review. D-37 owner decision recorded; legacy correction deferred. No bulk import, source correction or deployment authorized.

Registration is a human identity attestation, not proof of authenticity. Different labels/registered namespaces, changed row IDs and semantic aliases can still evade deduplication. No source rename/delete/merge/deactivation, automatic batch undo, historical fulfillment, full service import, inventory or financial posting. Prior origins are never rewritten or auto-certified. Windows helper issue #3 remains pending; general concurrency/load and production acceptance are separate from the two new PostgreSQL concurrency regressions. Main/gh-pages remain frozen; no merge or deployment.
