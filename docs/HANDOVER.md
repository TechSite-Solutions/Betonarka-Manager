# Autonomous continuation / Start here

Repository TechSite-Solutions/Betonarka-Manager, branch feature/erp-foundation, draft PR #2. Public synthetic-only repository; main and gh-pages frozen. Product Betonarka-Manager, ZEMAN external read-only integration target. Current checkpoint 2026-12-02.

## Read order
1. [Agent rules](../AGENTS.md)
2. [Project status](PROJECT_STATUS.md)
3. [Requirements](REQUIREMENTS.md) and [Decisions](DECISIONS.md)
4. [Roadmap](ROADMAP.md), [I-01 design](I-01-DESIGN.md), [implementation checkpoint](I-01A-IMPLEMENTATION.md)
5. [Testing](TESTING.md), [architecture](ERP-ARCHITECTURE.md), [development log](ERP-DEVELOPMENT.md)
6. [Database](DATABASE.md), [API](API.md), [deployment boundaries](PRIVATE_DEPLOYMENT.md), [demo](GITHUB_PAGES_DEMO.md)

## First unfinished task
O-01D.1-preferences automated gate verified at 77a4de33f2433c6426328361a6437bceb2ef7f20: [run 46974371371](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46974371371), all three jobs/steps success; backend 149/149 in 42.103s (job 143797596730), isolated 149/149 in 32.073s (job 143797596229), both preference tests passed twice, Django check/migrate/drift, both frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46974359467 reports success. Windows helper and browser/concurrency acceptance remain open.

O-01D.2-repeat implemented in source only: order-local read-only repeat suggestions, existing orders.view/write and calculation access plus source order plant scope, organization lock, active current customer and products only. Returns current customer identity and product IDs/names/SKUs/units, not old quantities, amounts, discount, delivery/contact, schedule, status, confirmation or reservations. Reject archived customer/products and missing or inaccessible source. Czech explicit repeat button, empty required quantity for each suggested product, fresh default-mode price calculation using existing preview/fingerprint/save workflow and request identity, no copied historical manual price adjustment. After explicit save, opens existing order creation form with newly saved calculation, fresh directory and empty delivery selection/date. Existing order creation validates current access, active customer/products and unused saved calculation, creates draft only. Existing saved-calculation price snapshot semantics remain: new price is validated at calculation save, not continuously repriced afterwards. No source mutation, automatic order creation, new permission or migration. Two new regression methods cover current catalog/customer, current price, preserved historical snapshot, archived items, authorization, read-only and no audit writes. Expected 151 tests, not observed.

This bounded repeat flow requires re-entering quantities for all original products; changing the product list/customer uses normal calculation workflow. It does not silently reuse previous order amounts, addresses, prices, discounts, approvals or reservations. Calculation and draft creation are separate explicit operations; abandoning the form may leave an unused saved calculation. No durable source linkage on the new order. Browser end-to-end repeat workflow, actual simultaneous sessions, Windows helper #3, print acceptance and legacy import remain open. I-01/I-02 settlement/posting and I-03 actual allocation/full cost or profit remain policy-blocked. No real data, merge/deploy. Preserve main and gh-pages.

O-01D.2-repeat CI failure observed at 85b200a0c717ca43b147f87a049498d2457f3a25: [run 46976323435](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46976323435), backend job 143804702444: 151 tests in 34.881s, one error; isolated job 143804701989: 151 tests in 31.733s, one error, exits 1/0. Frontend succeeded, both full workflows failed. The sole error is test_repeat_suggestions_scope_permissions_and_read_only at add_member: organization-wide CRM/catalog/pricing grants cannot be assigned to a plant-restricted membership (validate_plant_scope). Corrected fixture to explicitly assert rejection of this invalid combination, then create a legitimate all-plant pricing/order editor. Plant-restricted staff lacking calculation access is denied both sources, legitimate editor can access both authorized plants, nonexistent order and foreign organization are denied, existing read-only counts, POST denial, module and authentication checks retained. No permission registry or production code change; no authorization relaxation. Corrected suite not executed here; exact new SHA full CI required.

Next: exact latest executable SHA full CI, expected 151 tests, no new feature until green. O-01E safe legacy import preview/deduplication next; no unreviewed migration or import posting. Browser repeat flow and session concurrency acceptance, Windows helper issue #3, print acceptance and policy-blocked cost/settlement remain open. No real data, merge/deploy. Preserve main and gh-pages.

Read [O-01D.2 implementation](O-01D2-IMPLEMENTATION.md).

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
