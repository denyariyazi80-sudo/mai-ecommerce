# MAI E-Commerce — Source Code Audit

**Audit date:** 6 December 2026  
**Repository:** den yariyazi80-sudo/mai-ecommerce  
**Branch:** main  
**Audited commit:** 91bf6e8012a1220e14e95c58ad7fee85a1607b80

## 1. Repository and CI status

- Repository is public and active; default branch is `main`.
- Latest audited commit: `91bf6e8` — "Allow registration without referral code".
- GitHub Actions workflow: `.github/workflows/ci.yml`.
- Latest run: #141, run ID `47591980965`, triggered by push.
- Result: **success**.
- Both jobs passed:
  - Frontend typecheck and production build (`npm run build`, which runs `tsc -b && vite build`).
  - Backend API tests, including Alembic migration upgrade and `pytest -q`.
- CI is a useful baseline, not proof of production readiness.

## 2. Implemented source areas confirmed in repository

### Buyer
- Registration, login, current-user profile.
- Active product catalog, search and category filter.
- Cart read/add/update/remove.
- Checkout creates a multi-seller order and conditionally reserves stock.
- Buyer order history.
- Wishlist and product reviews.
- Referral code generation, signup attribution, referral profile and referral list.

### Seller
- Seller application and admin approval/rejection.
- Store creation and public store profile.
- Product draft creation and product status updates.
- Seller order listing, status transitions, courier name and tracking number entry.
- Stock restoration when a seller order is cancelled.

### Admin
- Seller application moderation API and dashboard.

### Infrastructure
- FastAPI, SQLAlchemy, SQLite development database, Alembic migrations.
- JWT bearer authentication and Argon2 password hashing.
- GitHub Actions CI for frontend build, backend tests and migration verification.

## 3. Confirmed incomplete areas

These are explicitly described as not activated in the current README and/or are not represented by a complete provider-backed implementation:

1. **Payment:** QRIS, bank transfer/VA, e-wallet, payment gateway callbacks, signature verification, idempotency, refunds and reconciliation. Checkout currently creates an unpaid order; it does not collect money.
2. **COD operations:** eligibility, order limits, fraud controls, confirmation, settlement and returns.
3. **Logistics:** live shipping rates, shipment booking, labels, pickup requests and carrier tracking. Seller-entered courier/tracking details are manual only.
4. **Affiliate monetization:** referral signup attribution exists, but commission calculation, order attribution, commission ledger, payout and reconciliation are not implemented.
5. **Rewards and engagement:** points, vouchers, missions/games, reward ledger and redemption.
6. **Product media:** secure image upload/storage and media validation.
7. **Notifications:** transactional email and WhatsApp notifications, templates and delivery status.
8. **Operations and trust:** rate limiting, refresh-token/session lifecycle, complete audit log, monitoring/alerting, backup/restore and privacy/data-retention workflows.
9. **Client delivery:** PWA installability/offline strategy and native Android/iOS are not implemented.

## 4. Technical audit findings / work items

- CI currently runs frontend build and backend tests/migrations; add frontend unit/component tests, API contract/integration coverage and security/dependency checks.
- Frontend dependencies are installed with `npm install`; add and commit a lockfile, then use `npm ci` for deterministic CI.
- Backend requirements currently do not include a PostgreSQL driver. Add the chosen production driver and validate migrations against PostgreSQL before describing PostgreSQL deployment as ready.
- Production settings validate JWT secret length, CORS wildcard prohibition and token lifetime. Deployment must supply a unique secret, explicit CORS origins, HTTPS and production database configuration.
- Frontend `VITE_API_BASE_URL` must point to the deployed backend. Do not expose backend secrets in Vite variables.
- Current workflow success does not exercise a real payment provider, courier provider, production database, end-to-end browser flow or live deployment.
- Confirm that production deployment is not accepting real payments until provider integrations and their sandbox/webhook tests are complete.

## 5. Recommended completion order

1. Stabilize foundations: deterministic dependency lock, PostgreSQL support/migrations, API error handling, authorization and test coverage.
2. Complete payment domain with a provider adapter, payment transaction records, signed webhooks, idempotency, expiry, refunds and reconciliation. Provider credentials must remain server-side.
3. Complete logistics domain with a provider adapter, shipping quotes, booking, labels and tracking webhooks; retain manual mode as a controlled fallback.
4. Complete affiliate monetization: order attribution, configurable commission policy, immutable commission ledger, reversals for cancelled/refunded orders and payout reconciliation. Commission rates must be configured by the business, not hard-coded as an assumption.
5. Complete rewards/loyalty: points ledger, earning rules, redemption, vouchers and mission/game rules with abuse controls.
6. Complete media upload, transactional notifications and operational audit/monitoring/backup.
7. Finish PWA, accessibility, responsive UX and end-to-end acceptance tests.

## 6. Production release gate

Do not mark the marketplace production-ready until payment and logistics sandbox flows, PostgreSQL migrations, security/authorization tests, order cancellation/refund behavior, backup/restore, monitoring and end-to-end buyer/seller/admin journeys all pass.

This audit records the repository state at the audited commit. Re-run the audit after subsequent code changes.
