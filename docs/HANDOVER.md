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
I-03A-direct automated gate verified at 4e517128ddcaddb1ffee9f5b5c541083c0ab5f82: [run 46962519224](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46962519224), all jobs/steps success; backend 131/131 in 33.443s (job 143754240672), isolated 131/131 in 26.817s (job 143754240809), both direct-cost regression tests passed twice, Django check/migrate/drift, both frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46962506577 reports success. Windows helper and browser/concurrency acceptance remain open.

I-03B-read implemented in source only: coherent read-only order cost review under the organization lock; requires both production.actual_cost.view + inventory.valuation.view and production.direct_cost.view plus existing order/plant/production/inventory scope. Reuses historical material and documented direct reports, counts nonvoid batch issues, distinguishes unknown from known zero and no production, exposes planned/produced, issue coverage, five category amounts/counts and missing categories. Direct coverage and nonoverlap remain unverified even if all five categories have records; explicit blocker codes. Combined/full cost, cost per m³ and margin remain null; no automatic unreconciled sum. Czech overview alongside separate reports, refresh after recording direct evidence, exact decimal strings; no stock, accounting or other writes. Two regression methods for empty/partial/known-zero/historical unknown, full production/all categories still incomplete, both grants/plant isolation, read-only and no mutations. No migration or new permission. Expected 133 tests, not observed.

I-01/I-02 settlement and correction policies remain unresolved. I-03C shared cost allocation requires agreed attribution, source identity, periods, denominators, rounding and allocation/correction rules. I-03D completeness and nonoverlap sign-off, actual revenue and margin remain blocked. Do not equate category presence with coverage or a recorded attestation with independent nonoverlap verification. No real data, merge/deploy. Preserve main and gh-pages.

I-03B-read CI failure observed at 61dc7b597dbeb8d74e32638cdd243f9ea7fa0e4b: [run 46963447811](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46963447811), backend job 143757635671, 133 tests in 25.090s, 1 failure, exit 1. Frontend, Django check/migrate/drift succeeded; isolated job and second run were still in progress at query time. Failure in test_cost_review_requires_both_grants_and_withholds_total_even_with_all_categories: counts (6,8,5,46) vs (6,8,5,43); all other assertions in that test reached the final check. Source review confirms add_member emits membership.created; three test readers were created after the audit baseline. Fixed test setup to create all three readers before taking baseline; retain final no-mutation assertion and assert counts after each authorized/denied GET. No application, schema or UI change, no weakened audit check. Corrected test not executed here; exact new SHA full CI required.

Next: verify corrected I-03B-read full backend 133 tests, migration checks, frontend and isolated Compose/cleanup on exact HEAD. I-03C remains planned; no new allocation or posting while CI is red. Shared-cost policy, nonoverlap and completeness approval, I-01/I-02 settlement, Windows helper #3, browser/concurrency acceptance remain open. No real data, merge/deploy. Preserve main and gh-pages.

Read [I-03 design](I-03-DESIGN.md).

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
