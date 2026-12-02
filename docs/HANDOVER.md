# Autonomous continuation / Start here

Reviewed source/validation-script baseline: 2026-12-02, `75231305f7c1a9372bcc291cb51c60ee79869b5e`. Last fully green code: `a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f` (4K.3). Repository: TechSite-Solutions/Betonarka-Manager. Product: Betonarka-Manager, intended for the DEFBETON concrete plant workflow; ZEMAN is an external production system integration target. Confirm final commercial branding with owner; do not infer vendor access or endorsement.

## Read order
1. [Agent rules](../AGENTS.md)
2. [Project status](PROJECT_STATUS.md) — current gate and evidence.
3. [Requirements](REQUIREMENTS.md) and [Decisions](DECISIONS.md) — business context independent of chat.
4. [Roadmap](ROADMAP.md) — select first unclosed gate; no parallel unrelated feature work.
5. [Testing](TESTING.md), [architecture](ERP-ARCHITECTURE.md), [development log](ERP-DEVELOPMENT.md).
6. [Database](DATABASE.md), [API](API.md), [deployment boundaries](PRIVATE_DEPLOYMENT.md), [demo](GITHUB_PAGES_DEMO.md).

## Start a session
- Fetch remote and inspect actual branch HEAD, working tree, draft PR #2, CI for exact SHA and recent commits. Never reset a dirty tree or overwrite other work. Use feature/erp-foundation; main and gh-pages are protected by project policy. If docs lag behind evidence, update them before relying on them.
- Current first task V-4K: reproduce/verify backend, PostgreSQL migrations, frontend build and Compose at current HEAD. Use isolated Windows script in TESTING.md. Do not equate older CI with current validation. If no runner/Docker, record BLOCKED and exact commands needed; do not mark passed.
- Review changes since last observed green a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f (4K.3; run 46940674828; see TESTING.md). Fix reproducible defects, add regression tests, then rerun the gates. No new business module until V-4K passes.
- After gate, select one bounded roadmap task. Inspect related code and existing tests before edits. Implement backend services/migrations and Czech UI, permission checks, error paths, audit and data integrity together as applicable.
- Record evidence (SHA, command, status, limitations), changed files, migration/rollback notes and next task in PROJECT_STATUS, ROADMAP, TESTING and development log. Update requirements/decisions/API/database if affected. Do not report unobserved tests as passed.

## Completion format
Task ID; objective; files/commit; implemented versus verified; test commands and results; known blockers; new decisions; next exact task; confirm demo/main unchanged. Keep one current checkpoint and append history in CHANGELOG/ERP-DEVELOPMENT. No dependence on chat or hidden memory.

## Copyable instruction for any agent
Read AGENTS.md and docs/HANDOVER.md, follow their links, inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve the existing public demo and main. Use synthetic data only. Do not merge/deploy. Update the checkpoint and test evidence before finishing. If blocked, report exact evidence and do not invent results.

Current V-4K blocker: [issue #3](https://github.com/TechSite-Solutions/Betonarka-Manager/issues/3). Run the isolated Windows validation from a clean clone/worktree; script now prints tested SHA. Completed 4K.3 CI is green with 110 backend tests and isolated Compose; application/CI unchanged since tested SHA. Exact-head and Windows-specific script evidence still pending under strict gate. See TESTING.md for evidence and acceptance.

After V-4K only: use [I-01-DESIGN.md](I-01-DESIGN.md) as the proposed design and acceptance checklist. No I-01 code has been implemented. Resolve policy decisions before posting real waste/returns.

Latest evidence: see TESTING.md; green 4K.3 run 46940674828, 110/110 twice, both frontend builds successful. Reported missing canCorrect prop no longer exists in current source.

## Current continuation — I-01A source implemented, verification pending
Green full application evidence run 46940674828 at a91fafe23ac5e5dc6da2699a5e7ab7ba7bfff06f (110 tests twice). Recorded Git comparison to eb164e6c2bb55d9e8777145ba1bbc3866bd2266f found only docs and Windows helper differences, so application gate considered verified for starting this bounded task; Windows helper remains pending and no claim that later SHA was tested. I-01A adds new executable source, so exact-head full CI is now required before further implementation. No merge/deploy. I-01B/C remain planned; no real operational/accounting policy inferred.
