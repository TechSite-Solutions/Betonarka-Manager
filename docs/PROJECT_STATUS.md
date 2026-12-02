# Current project checkpoint

2026-12-02 — I-01B.2a automated gate VERIFIED; I-01B.2b-read implemented, verification pending. Draft PR #2.

I-01B.2a verified: [run 46953542091](https://github.com/TechSite-Solutions/Betonarka-Manager/actions/runs/46953542091) at e0bad175216eaeba1909c7aa1e7a78b24a724e1b. Backend 119/119 in 32.492s, isolated 119/119 in 31.040s, both frontend builds, migration/drift and Compose validation successful. Both new raw loss observation tests passed twice. Git comparison to 6ccc0ccfdaf6c3e62798078b439ab79c7583cb3b shows only eight documentation files; identical executable application and validation inputs.

I-01B.2b-read implemented in source only: authenticated plant-scoped GET review of the loss observation's own storage movement history, stable paginated sequence, book balance (unknown remains null), unit compatibility, exact Decimal equal issue quantity indicator, reversal/batch/purchase links. Scoped production/inventory read permissions, organization lock for coherent snapshot; no cost fields, no automatic match, no settlement, no ledger, valuation or audit writes. Czech UI in measurement history, explicit no-match/no-posting warnings, refresh and paging. Two new Django regression methods cover equal but reversed/unrelated issue, count and receipt, scope, read-only permission, no mutation, batch link and uninitialized balance. Expected 121 tests, actual execution pending. No new migration.

Next: exact new-code CI and review. Persistent settlement and stock posting remain separately blocked by agreed source/approval/reversal/accounting policies; all observations stay pending. I-01C return/disposition still planned. Browser/concurrency acceptance and Windows helper remain pending. No real data, merge/deploy. Preserve main and gh-pages.
