# Autonomous continuation / Start here

Baseline: 2026-12-02, ERP source commit `751b3702a6232c261f451d36684e75fcb750d99e`. Repository: TechSite-Solutions/Betonarka-Manager. Product: Betonarka-Manager, intended for the DEFBETON concrete plant workflow; ZEMAN is an external production system integration target. Confirm final commercial branding with owner; do not infer vendor access or endorsement.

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
- Review changes since last observed green a61e9f2b0099958e0fd55e4f1ff6872c05a239d0 (intermediate 4J; see TESTING.md). Fix reproducible defects, add regression tests, then rerun the gates. No new business module until V-4K passes.
- After gate, select one bounded roadmap task. Inspect related code and existing tests before edits. Implement backend services/migrations and Czech UI, permission checks, error paths, audit and data integrity together as applicable.
- Record evidence (SHA, command, status, limitations), changed files, migration/rollback notes and next task in PROJECT_STATUS, ROADMAP, TESTING and development log. Update requirements/decisions/API/database if affected. Do not report unobserved tests as passed.

## Completion format
Task ID; objective; files/commit; implemented versus verified; test commands and results; known blockers; new decisions; next exact task; confirm demo/main unchanged. Keep one current checkpoint and append history in CHANGELOG/ERP-DEVELOPMENT. No dependence on chat or hidden memory.

## Copyable instruction for any agent
Read AGENTS.md and docs/HANDOVER.md, follow their links, inspect current feature/erp-foundation HEAD and CI, then continue first unfinished roadmap task. Preserve the existing public demo and main. Use synthetic data only. Do not merge/deploy. Update the checkpoint and test evidence before finishing. If blocked, report exact evidence and do not invent results.

Current V-4K blocker: [issue #3](https://github.com/TechSite-Solutions/Betonarka-Manager/issues/3). Run the isolated Windows validation from a clean clone/worktree; script now prints tested SHA. The cancelled 4K.2 backend job log shows 109 tests OK, but latest full validation remains pending. See TESTING.md for evidence and acceptance.
