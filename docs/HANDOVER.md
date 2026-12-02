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
O-01C.1-calendar automated gate verified at dcf0929958e4683a07d847ddf3e68b79ea965a22: [run 46971595676](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46971595676), all three jobs/steps success; backend 145/145 in 27.342s (job 143787491069), isolated 145/145 in 31.027s (job 143787491193), both calendar-period tests passed twice, Django check/migrate/drift, both frontend builds, both Compose checks and isolated cleanup successful, isolated exits 0/0. Second run 46971583741 reports success. Windows helper and browser/concurrency acceptance remain open.

O-01C.2-print implemented in source only: separate authenticated GET print preview for selected plant-local day/week/month, same order/dispatch permissions and plant scope, validated status filter, existing bounded calendar projection under organization lock, server generation timestamp, Czech labels and explicit plan/actual distinction. Day/week chronological order tables include time/customer name/saved item labels and quantities/state, including out-of-hours orders; month only daily counts/recognized volumes and unclassified indicators. Counts respect filter, recognized planned/draft volume totals remain unfiltered and labelled. No addresses, phone/email, customer codes, prices, internal notes, raw order IDs or interactive editing controls rendered. Dynamic text escaped through Django format_html/format_html_join; script-free, no external resources, restrictive CSP, no-referrer, nosniff, never-cache. A4 print CSS, repeating table headings, page-break hints, browser Ctrl+P/Save as PDF instructions; ERP link opens separate tab with noopener/noreferrer. No persistent document, invoice, audit write or schema change. Two regression methods for modes, filters, HTML escaping, omission of sensitive fields, access and nonmutation; expected 147 tests, not observed.

Printing is an internal operational snapshot, not an issued delivery note, invoice or official confirmation. Customer names and product details still appear in day/week printouts, so printed/saved copies must be handled under internal access policy; a saved copy cannot be revoked. Monthly view is summary only. Browser print pagination, PDF output and actual printers remain untested; no server-generated PDF. User preference persistence and safe legacy import remain open. I-01/I-02 settlement/posting and I-03 actual allocation/full cost or profit remain policy-blocked. No real data, merge/deploy. Preserve main and gh-pages.

Read [O-01C.2 implementation](O-01C2-IMPLEMENTATION.md). Inspect actual HEAD and run exact current-code validation before further implementation. Expected 147 tests, not observed. After green gate, continue O-01D safe preference persistence and explicit prefill. Windows helper issue #3 remains open.

## Complete a session
Report task ID, changed files/commit, implemented versus verified, actual test commands and results, limitations, decisions and exact next task. Update PROJECT_STATUS, ROADMAP, TESTING, CHANGELOG and ERP-DEVELOPMENT; update API/database/requirements/decisions if affected. Preserve synthetic data, main and gh-pages, no merge/deployment. Keep one current checkpoint and historical evidence separately.

## Copyable instruction
Read AGENTS.md and docs/HANDOVER.md; follow linked sources. Inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve main and public demo. Synthetic data only. Do not merge/deploy. Update checkpoint and observed test evidence; do not invent results.
