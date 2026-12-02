# I-01A implementation checkpoint

I-01A executable source checkpoint: c10152e4cf7f71612ee566c30fcc91b537920607; exact-head CI queries returned no runs during review. Last green source a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f, run 46940674828 (110 tests twice). That evidence was accepted for the unchanged pre-I-01A application after Git comparison, NOT for I-01A. Windows helper remains separately pending issue #3. No new business slice, merge or deployment until I-01A full CI and review.

Implemented: migration production/0005_job_closure, JobClosure append-only event, production.close plant capability, atomic POST /jobs/{job_id}/close/ with version/reason/request_id/confirm_partial, active reservation exclusion, active list and batch/void guards, order confirmation guard; Czech closure form, release preview and immutable history. Original planned/produced quantities and measured cost preserved. Partial closure before confirmation and departure only. Existing job remains noncancelled and cannot be reserved twice. No actual stock movement, waste or returned material posting.

Two added Django regression methods cover unchanged movement/valuation/report, reserve release, audit/idempotency and stale versions, tenant/permission/CSRF, confirmed order denial, and later confirmation guard. Not executed in this session. Need migration drift, full suite, frontend build and isolated Compose plus browser/concurrency checks. Proposed business policy still requires manager approval before operational use. No real data, merge or deployment.

Backend commit 0b86831003551377d9ce719717cc0e0fb8983bf0; combined backend/UI commit c10152e4cf7f71612ee566c30fcc91b537920607. Docs-only changes after it do not create new application evidence. See PROJECT_STATUS and TESTING.
