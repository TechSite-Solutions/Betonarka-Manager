# Vývoj ERP — Phase 0 / Phase 1A / Phase 1B / Phase 1C / Phase 1D / Phase 1E

## Lokální spuštění (pouze vývoj)
Původní plánovač spustíte beze změny podle README.md. ERP je samostatný experimentální projekt na větvi feature/erp-foundation.

1. Nainstalujte Docker Desktop nebo Docker Engine s Compose.
2. Zkopírujte .env.erp.example do .env.erp a nahraďte obě hodnoty náhodnými tajnými řetězci. Soubor .env.erp nikdy necommitujte.
3. V kořeni repozitáře spusťte:

```sh
docker compose --env-file .env.erp -f docker-compose.erp.yml up
```

Otevřete http://localhost:5173. Stav databáze ověříte také na http://localhost:8000/api/v1/health/.
První spuštění vyžaduje internet pro stažení obrazů a balíčků. Backend automaticky aplikuje základní migrace Django. PostgreSQL není publikován na hostiteli. Webové porty jsou svázané s localhost. Vývojový server není určen pro veřejný provoz.

Testy:
```sh
docker compose --env-file .env.erp -f docker-compose.erp.yml exec backend python manage.py test config core crm catalog orders -v 2
docker compose --env-file .env.erp -f docker-compose.erp.yml exec frontend npm run build
docker compose --env-file .env.erp -f docker-compose.erp.yml down
```
Příkaz down bez -v zachovává databázový svazek. Neodstraňujte data příkazem down -v bez zálohy.

## Stav Phase 1A
- Custom Django user, organization, plant, organization-wide membership and explicit grants; owner-protected mutations, audit records, and module state storage.
- Login/logout/session and organization detail API, CSRF, Czech login and organization overview.
- Initial migrations and tests. The business modules, plant-level permission scopes, invitations, employee administration UI, dependency-aware module activation, audit browser/export, login rate limiting, MFA and production deployment are NOT yet implemented. Module flags are stored but no business modules exist to enforce them. Audit is service-generated, not yet tamper-resistant at the database level.
- PostgreSQL 17 in development. Existing Phase 0 databases used the default Django user model. Do NOT migrate such a database in place without a reviewed migration plan. Use a new disposable development database/volume for Phase 1A, preserving any existing volume. No real data.

## První majitel (pouze lokální důvěryhodný správce)
After starting a fresh development database:
```sh
docker compose --env-file .env.erp -f docker-compose.erp.yml exec backend python manage.py bootstrap_organization --username demo-owner --organization "Demo betonárna"
```
Enter a unique strong password interactively. Sign in at http://localhost:5173. Do not share credentials. Organization owner is not a Django superuser. No public registration is exposed yet.

## Phase 1B — Správa systému (development only)
Organization-scoped administration API and Czech UI: list up to 200 employees, create a NEW local user account, owner-only membership change with reason, create plants, toggle future module configuration with prerequisite validation, browse audit events by actor/action with pagination. Deputies with members.manage can create ordinary employees without grants, not deputies or privileged accounts. Existing accounts cannot be attached by username. Blocking membership revokes organization access, not global identity. The owner cannot be disabled or demoted via this interface. Passwords are hashed and excluded from responses/audit. This local onboarding is superseded by invitations in Phase 1C; email verification and reset are still required. Use only synthetic data. Do not expose the development server.

## Phase 1C — Pozvánky a audit
- In Správa systému > Zaměstnanci > Pozvat zaměstnance, the owner (or authorized deputy for ordinary unprivileged staff) sets a username and permitted role/grants. The UI shows a single-use random code once, valid 24 hours. Deliver it privately to a verified employee; there is no email service yet.
- Employee opens the logged-out app, selects Mám pozvánku, pastes the code, chooses and confirms a private password, then signs in. Codes travel only in POST bodies, are hashed in storage, are omitted from subsequent listing and audit, and are redeemable only while the issuer still holds the necessary authorization. The owner can revoke pending invitations.
- Direct administrator-entered passwords via the old API are disabled by default; only explicitly enabled DEBUG test environments may use that path. No public registration or production password recovery yet.
- PostgreSQL migration 0002 adds a row-level trigger that rejects UPDATE/DELETE of audit events. This is a safeguard against ordinary application mutations, not protection against a privileged database administrator, TRUNCATE, or a compromised infrastructure. Independent protected archival and separate least-privilege DB roles remain required.
- Existing Phase 1A/B development databases can migrate forward to 0002. Preserve backups; do not drop volumes.

## Phase 1D — Rozsah betonáren a ochrana přihlášení
- The owner can assign all plants or a selected subset to each employee, including at invitation issuance. A newly invited employee without a selected plant sees none by default. Deputies may invite ordinary employees to selected plants but cannot grant all-plant access. Organization-level management grants require all-plant access; remove them before restricting the scope. The organization owner cannot be restricted. All scope changes are audited.
- Migration 0003 preserves existing membership visibility (all plants). Review and narrow old memberships manually. Pre-0003 pending invitations receive no plant access; pending invitations carrying organization-wide grants must be revoked and reissued with explicit all-plant access. No real data should exist in the development database.
- Organization detail now filters plants server-side. Future plant-specific business APIs must call require_plant_access and enforce the corresponding operation permission; the helper alone is not a full business authorization policy.
- Persistent PostgreSQL login throttling: 5 attempts per IP/username pair, 30 accepted attempts per IP per 10-minute fixed window; invitation acceptance has a separate IP bucket. Successful attempts also count. No raw IP or username stored in the counters. The application uses REMOTE_ADDR, not untrusted forwarding headers. Behind Vite or a reverse proxy, this may group users together; configure trusted edge rate limiting, client IP handling, and counter cleanup before production.
- Run tests after applying migration 0003. Use synthetic data only.

## Phase 1E — Zabezpečení účtu
- Every user can change their own password after providing the current password and, if enabled, a valid TOTP or unused recovery code. A password change invalidates other sessions while preserving the current session. Account-security changes are audited in active organizations without password, TOTP secret or recovery code.
- Optional TOTP MFA is implemented using PyOTP and Fernet authenticated encryption. To enable it in the local development environment, generate a unique Fernet encryption key on your computer with Python:
```sh
python -c "import secrets,base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```
Set the output as MFA_ENCRYPTION_KEY in the private .env.erp file, then recreate the backend container. Do not paste the key into Git, chat, logs or issue reports. Preserve the key separately in a secure backup. Never replace it without an explicit re-encryption/rotation procedure for existing secrets. Enrollment is unavailable if no valid key is configured; existing MFA is not bypassed if the key is missing.
- Sign in > Zabezpečení účtu > Nastavit dvoufázové ověření. Enter the current password, manually add the secret to an authenticator app (TOTP, six digits, 30 seconds), then confirm with an authenticator code and the current password. Setup expires after 10 minutes. Ten one-time recovery codes appear once; save them offline. The server stores hashes of recovery codes and an encrypted TOTP secret. The accepted TOTP time step is recorded, so the same or earlier step cannot be accepted again. A new code may require waiting for the next 30-second interval.
- Login requires the password and second factor if MFA is enabled. Both MFA activation and deactivation invalidate previously issued sessions; disabling MFA requires the password and second factor. Account-security operations are throttled. MFA is opt-in in this development version, not yet mandatory for privileged accounts.
- If a password is lost, the trusted technical operator can use Django's native local command only after independently verifying identity:
```sh
docker compose --env-file .env.erp -f docker-compose.erp.yml exec backend python manage.py changepassword USERNAME
```
This is an emergency development procedure, not a self-service reset. It does not remove MFA. The operator must record the action in a separate operator log, deliver the temporary password privately, and have the employee change it promptly. Verified email reset, enforced initial password change, auditable operator recovery and recovery of lost MFA without any remaining backup code are not yet implemented. A business owner must never get direct database credentials for this purpose.
- Migration 0004 adds MFADevice. Use synthetic data until browser tests and independent production security review are complete.

## Remaining Phase 1 gates
- Verified email invitations/delivery and self-service password reset; enforced MFA for privileged users, audited operator recovery, production-grade edge rate limiting and counter cleanup, secure production hosting and recovery.
- Plant-scoped business-operation roles and delegation after domain modules are introduced; current plant scoping restricts visibility, with administrative grants organization-wide only.
- Separate restricted database runtime role, independent audit archive and retention policy; row UPDATE/DELETE guard is installed, not absolute tamper protection.
- Safe module dependency evolution and enforcement by actual business modules; flags are configuration only.
- Browser end-to-end testing and concurrency coverage, backup/restore, production security review.
- Preserve the original planner; integrate only after authorization and migration review.

## Phase 2A — Adresář zákazníků (CRM)
- In Správa systému > Správa modulů, enable Zákazníci. The module is disabled initially. The owner has access; authorized organization-wide employees require crm.view (read), crm.write (write in addition to read) and separately crm.notes (private management notes in addition to read). Grant crm.notes only to authorized management. Plant-restricted staff cannot yet receive these organization-wide permissions; plant-scoped business-operation permissions are a later gate.
- The Czech phonebook lists active companies and individuals; search by name, contact person, normalized phone, IČO, email and customer code. The customer code is generated once and is not a password or discount authorization. IČO uniqueness is enforced per organization, not globally. IČO is format-checked only; ARES verification and checksum validation are not implemented.
- Edit the customer with a reason; the version field rejects stale edits. Archive instead of deleting. Contacts and construction sites can be added to a customer; editing/archive of individual contacts and sites will follow. Customer codes and historical IDs remain unchanged through the API.
- Internal notes have a separate permission and endpoint; ordinary customer detail/search and general audit omit note text. Audit records actor, action, object ID, version, status and changed field names, without duplicating personal contact values. Do not put sensitive data into free-text audit reasons. A controlled correction/retention process for notes is still required before real use.
- CRM data is shared within a seller organization, never across organizations. Disabling CRM blocks its API and hides the UI without deleting records. Tests include tenant isolation, duplicate IČO, stale writes, archive, permissions, module disable, note isolation and CSRF.
- Remaining Phase 2 work: contact/site editing, verified corporate portal registration, ARES, individual prices and discount rules, customer ratings and credit control, saved order parameters and links to future orders. No fictitious historical sales or ratings seeded. Use synthetic data only. Do not expose the development server.

## Phase 2B — Obchodní podmínky a věrnost
- Customer-wide default discount: none, percent (0–100), or fixed CZK amount per order, before VAT. Amounts use exact decimals (up to two fractional digits). This is a stored commercial preference, not an invoice, a discount entitlement based on a public customer code, or a price calculation. No stacking or automatic deduction is implemented. Future pricing must cap fixed discounts at eligible net value and snapshot the confirmed terms, then calculate VAT under applicable rules.
- Optional payment term (0–365 days; unset differs from zero), credit limit in CZK (unset differs from zero), manual 1–5 rating (unrated differs from low rating), independent loyalty tier (new, standard, silver, gold, VIP), and processing priority when capacity allows. The manual rating does not calculate credit risk and priority must not displace confirmed orders. No automatic scoring, invoice balance or credit enforcement until source data and related modules exist.
- Access requires crm.view plus crm.terms.view; changes also require crm.terms.write. Ordinary CRM editors and general audit readers cannot retrieve the commercial values or reasons without the appropriate permissions. Keep permission assignments restricted to authorized staff. Commercial terms are organization-wide at present.
- Every change creates an immutable revision with author, timestamp, required reason and monotonically increasing version; stale edits are rejected, and PostgreSQL blocks ordinary UPDATE/DELETE. The current record is the latest revision. No revision exists until explicitly saved. Archived customers permit history reads but no changes. Disable CRM to block its API without deleting data.
- Remaining: product-specific and category pricing rules, individual unit prices, order-level agreed totals, effective dates, approval limits, contact/site editing and archive, verified portal registration, ARES, automatic loyalty metrics and financial credit control. The catalog must provide stable product IDs before product-specific prices are added. No real data or deployment.

## Phase 2C — Produkty a ceníky
- Enable Produkty (catalog) and Ceníky (pricing) in Správa systému. Pricing requires catalog; individual customer prices also require enabled CRM. The catalog starts empty: no actual DEFBETON products or prices are seeded.
- Each product has an immutable API SKU and unit, category, name, active status and version. Supported categories cover concrete, screed, materials, finished concrete products, transport, pumping, services and other; units include m³, t, kg, ks, hod, km, trip and PRMS. Archive instead of deletion. Unit or SKU changes require a new product.
- Permissions: catalog.view to read, catalog.write to change; pricing.view to read unit prices, pricing.write to revise. Individual customer prices also require crm.view and crm.terms.view; changes additionally require crm.terms.write. Organization-wide authorization only; plant-scoped business permissions still pending.
- Prices are exact decimal net CZK per stable unit, not VAT-inclusive invoices. Base prices and product/customer-specific agreed unit prices have independent immutable revision streams, actor, time, reason and version. NULL is explicit withdrawal, not zero. A current customer-specific price replaces the base price; withdrawing it falls back to the current base, and absent/withdrawn base is unpriced. Archived products or customers have no usable price. Changes take effect immediately; scheduled effective dates, category discounts and overrides of order totals are not implemented. General audit contains revision references rather than confidential price amounts.
- In the Czech catalog, select a product, edit its base price, or search for a customer to maintain the individual price. Search and histories are paginated or bounded. Enable and authorize the relevant modules first.
- Future order pricing must resolve price and customer terms on the server in a transaction, retain the exact revision IDs and monetary snapshots, and explicitly define when discounts apply. Do not silently stack customer-wide discounts on negotiated unit prices. VAT, rounding across invoice lines, order-total overrides, stock, recipes and public shop publication remain separate future work.
- PostgreSQL row triggers reject UPDATE/DELETE of price history; privileged database administration is not protected by these triggers. Tests cover tenant isolation, price precedence and withdrawal, validation, version conflicts, module gates, CSRF and audit isolation. No real data or deployment.

## Phase 2D — Cenová kalkulace objednávek
- Enable CRM, catalog and pricing. Users need crm.view, crm.terms.view, catalog.view, pricing.view and pricing.calculate. Manual discount suppression, percent/CZK override or agreed net total also requires pricing.override and a reason. These permissions are organization-wide; plant-scoped business-operation authorization remains pending.
- Select an active customer and up to 50 distinct active catalog products; each quantity is a positive decimal (up to three fractional places, whole units for pieces and trips). The backend resolves base/individual price revisions. A missing usable price blocks calculation; zero price is not the same as missing.
- Prices and quantities are processed using Decimal. Round each net line to two decimals, half up. The default customer discount (percent or fixed CZK) applies only to lines with base prices; individual unit prices are not discounted again. Manual percent or fixed discounts replace the default and use the same eligible subtotal; cap fixed discounts at that subtotal. Agreed net total replaces the subtotal and may increase or decrease it. VAT and final invoice allocation/rounding are deliberately not calculated here. No credit limit or stock enforcement.
- Preview and save are separate operations. Saving recomputes under the organization lock shared by catalog and CRM writes and compares the deterministic fingerprint. If customer data, terms or prices have changed, a new preview is required. Client-supplied prices are ignored. Request UUID plus actor and fingerprint makes same-request retries idempotent.
- Saved calculations are immutable snapshots with customer identity, product names/units, exact price and terms revision references, quantities and totals, author, timestamp and manual override reason. They are accessible only to authorized organization users. The PostgreSQL trigger rejects ordinary UPDATE/DELETE; it does not prevent privileged database administration. The snapshot contains customer names and commercial information; define protected retention and correction procedures before production.
- The Czech calculator includes customer/product search, multiple lines, preview, save and paginated saved history. Saving a calculation is NOT a confirmed order, reservation, invoice, or authorization to produce concrete. The calculation is not yet linked to the dispatcher calendar.
- Tests cover exact arithmetic, no discount stacking, authorization, stale-price detection, same-request retry, immutable saved history, invalid input, tenant isolation, missing price, module gates and CSRF.
- Next: contact/site editing and order/dispatch domain (plant and operation scopes, date/time, delivery contact/site, snapshot linkage, order statuses, audit, legacy planner migration). Keep real data out of this public repository.

## Phase 3A — Objednávky: interní evidence
- Enable CRM, catalog, pricing and orders. Create a saved net-price calculation first. Select it in Objednávky > Nová objednávka, choose a plant, requested delivery date/time and customer site or an explicit delivery address; select a saved contact or use the customer's main contact. The server verifies that selected records belong to the same customer and organization and copies delivery details. The saved calculation (including its original prices and terms) is referenced one-to-one; reusing it for another order is rejected. Repeating an order will require a new calculation.
- The status is initially Rozpracováno. Interně naplánováno means an internal plan only: it is NOT customer confirmation, stock reservation, transport booking, production release or invoice. An authorized planner can reschedule, return to draft or cancel; cancellation is terminal in this iteration. Editing a planned order requires the planning grant, as does entering planned status. No capacity or conflict checks yet.
- Use plant-local date and time (Europe/Prague by default); ambiguous and nonexistent daylight-saving times are rejected. Store UTC and return the local time for editing. All edits use an expected version and a required reason. The order history shows the latest 100 matching audit events, with actor, date, old/new version, time and status. General audit excludes copied address and contact information.
- orders.view exposes orders, their delivery contact/address, saved calculation (including commercial amounts) and order-specific audit history within authorized plants. orders.write permits draft updates and, with existing organization-wide calculation permissions, new orders. orders.plan is additionally required for changes involving the planned status. Scoped grants apply only within assigned plants; they do not grant organization-wide CRM, pricing or administration. Plant-scoped workers can read and modify existing assigned orders with the corresponding grants, but creating a new order from organization-wide calculations currently requires organization-wide pricing/CRM permissions. Restrict grants accordingly. Future scoped quotation workflow is needed.
- Product/customer archival blocks new drafts and planning; an existing saved historical price is not automatically repriced. An order cannot yet change its calculation, plant, address or contact via this API; schedule/status edits only. No official order number sequence, multi-delivery, capacity checking, ERP calendar, legacy data import, customer communication or financial document generation yet.
- Tests cover tenant and plant isolation, role restrictions, one calculation per order, stable price after catalog changes, invalid site/time and daylight-saving input, stale edits, state transitions, cancellation, audit, module gate and CSRF.
- The original weekly planner and public demo stay unchanged. Next: ERP weekly calendar driven by the central orders API, order delivery scheduling, contact/site correction, scoped creation and capacity checks. Use only synthetic data until production security review and all release gates are satisfied.
