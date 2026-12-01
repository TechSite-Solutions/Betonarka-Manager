# Development rules for Betonarka-Manager

Read docs/ERP-ARCHITECTURE.md before changing ERP code. Keep scope explicit; do not silently implement unrelated phases.

- Preserve the existing static planner, its Czech labels, storage key and launch workflow. Do not edit gh-pages or deploy production without explicit authorization.
- All customer-facing and employee-facing UI is Czech; code identifiers may be English. Use locale cs-CZ and Europe/Prague display times; UTC in persistence.
- Repository is PUBLIC: use only synthetic fixtures. Never commit actual ZEMAN reports, customer or employee data, private prices, passwords, tokens, .env, database dumps or backups.
- Build a modular Django monolith. Domain writes through service interfaces; scope all business reads and writes to authenticated organization/plant membership. Default deny. Never use frontend-only authorization. An owner is not a global Django superuser. Delegations must not escalate privileges or change ownership. Customer identifiers are not secrets or proof of access.
- Critical changes, permissions and pricing overrides must have atomic audit events, redacted before/after fields, actor, time, reason and object identifiers. Do not provide ordinary update/delete endpoints for audit events, issued documents or posted inventory movements.
- Money and quantities use Decimal; preserve units, historical recipe and price versions. Distinguish plan, measured fact and estimates. Never double-count imported documents or stock movements. No invented operational figures.
- ZEMAN integration is read-only with explicit permission. Do not control PLCs, equipment, recipes or dosing. Stage and validate imports before posting. Monthly aggregates are not delivery-level facts.
- Require explicit approvals for orders and privileged operations. E-shop requests are not confirmed production orders. Respect privacy and customer/employee access isolation.
- Add tests for new behavior including negative access, concurrency/idempotency and tenant boundaries as relevant. Keep migrations, documentation and rollback instructions consistent.
- Never claim tests passed without observed results. Report changed files, commands, results, limitations and next phase. Do not merge a failing or unreviewed PR.
