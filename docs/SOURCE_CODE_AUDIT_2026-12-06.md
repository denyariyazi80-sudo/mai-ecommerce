# RAMEIN / MAI E-Commerce — Source Code Audit

**Audit date:** 8 December 2026  
**Repository:** denyariyazi80-sudo/mai-ecommerce  
**Audited application baseline:** `8bcef00d3f79441d8f02fa7bd937af029140edc1`  
**Default branch:** `main`

## 1. Repository and CI baseline

- The repository is public and its default branch is `main`.
- The application baseline contains React 18, Vite, TypeScript, FastAPI, SQLAlchemy, and Alembic.
- GitHub Actions run #628 for commit `8bcef00` completed successfully on 7 December 2026.
- The workflow validates the frontend TypeScript production build, backend tests and SQLite migration upgrade, Docker Compose configuration, and backend/frontend container builds.
- A successful CI run is a useful baseline, not proof that external providers or a live deployment are operational.

## 2. Implemented areas confirmed in the repository

### Buyer and marketplace core
- Registration, login, current-user profile, password-reset flow, and role-aware account onboarding.
- Public product catalog, product detail, search by product name, category filter, and pagination.
- Cart add/update/remove and server-side price/stock calculation at checkout.
- Multi-seller order creation, stock reservation, buyer order history, order status history, cancellation, and delivery confirmation.
- Buyer address book, wishlist, product reviews, referral signup attribution.

### Seller and administration
- Seller application and legal profile fields, including NIB/KBLI data and admin verification gate.
- Store creation and seller product draft/publish/archive flows.
- Seller order processing and manually entered courier/tracking information.
- Admin seller application moderation and dashboard areas for orders, payments, COD, payout, refunds/disputes, accounting, campaigns, affiliate and support.

### Social commerce / engagement foundations
- Affiliate application, product tracking links, click tracking, checkout attribution for linked cart products, commission calculation, and commission lifecycle states.
- Buyer points ledger, daily mission claim, voucher redemption and reward cashout review flow.
- Game campaign configuration and game endpoints for supported game types.
- Seller promotion interest, homepage ad campaign components, and customer support foundations.

## 3. Important limitations — do not represent as fully operational

1. **Payment:** Midtrans session creation and signed notification verification exist. Real payment acceptance still depends on merchant credentials, enabled channels, sandbox tests, webhook delivery, and reconciliation. Manual bank-transfer submission is not an automated bank integration.
2. **COD:** COD-related endpoints and remittance workflows exist, but live courier collection/settlement is not automatically provided by the application alone.
3. **Logistics:** Seller-entered courier and tracking fields are manual. No verified live carrier quote, booking, label, pickup, or carrier webhook integration was confirmed in this audit.
4. **Affiliate payout:** Commission attribution and status lifecycle exist; automatic bank payout and payout-provider reconciliation were not confirmed.
5. **Product media:** Upload validates declared MIME type, file signature, and a 5 MB limit. Files are written to local backend storage; production needs persistent/object storage and backup policy.
6. **Social feed/live shopping:** A complete creator video feed, livestream infrastructure, comments/moderation and recommendation engine were not confirmed. These must be staged rather than claimed as complete.
7. **Notifications:** Password reset has SMTP configuration hooks, but full transactional email/WhatsApp delivery templates, retry and delivery monitoring were not confirmed.
8. **Frontend architecture:** Most buyer-facing application state and workflows remain concentrated in `src/App.tsx`; incremental extraction into feature modules is recommended.
9. **Production operations:** Confirm production PostgreSQL migrations, durable media, backup/restore, monitoring, rate limiting, privacy retention, and operational runbooks before public commercial launch.

## 4. Deployment finding and correction

- `vercel.json` configures a Vite build and SPA fallback to `index.html`; Vercel's connected Git project must independently be configured to deploy the `main` branch.
- Before correction, `render.yaml` selected `feature/password-reset-flow` for the backend service even though the intended source of truth is `main`. This could leave backend deployments behind the main branch.
- **Correction committed:** `render.yaml` now selects `main` (commit `bd70f6e`). Render must sync/redeploy the updated Blueprint for the change to take effect; editing the repository file alone does not prove a live service has redeployed.
- The frontend API base URL must point to the deployed backend. Never put server secrets in `VITE_*` variables.

## 5. Priority implementation order

1. Verify deployment branch, API base URL, CORS origins, health/readiness and production environment variables.
2. Run an end-to-end buyer journey: register/login, browse, cart, checkout, payment sandbox callback, order status and cancellation/refund paths.
3. Run an end-to-end seller journey: seller application, NIB verification, admin approval, store, media upload, product publish, order fulfilment.
4. Harden database behavior and add concurrency/idempotency regression tests for checkout, payment notifications, inventory, voucher redemption and reward claims.
5. Move product media to durable object storage or a persistent volume before production.
6. Complete live shipping integration and COD settlement only after selecting provider(s).
7. Complete affiliate payout reconciliation and reward accounting before enabling cash-like benefits broadly.
8. Add the differentiated RAMEIN social layer in controlled increments: product-led creator posts first, then moderation and engagement; livestreaming only when operationally justified.
9. Extract the monolithic frontend into route/feature modules without changing working API contracts.
10. Add browser-level end-to-end tests and operational observability.

## 6. Release gate

Do not label RAMEIN production-ready until:
- Main-branch frontend and backend deployments are confirmed live and connected.
- PostgreSQL migrations pass on the target database.
- Buyer, seller and admin permission boundaries pass tests.
- Checkout, payment callbacks, stock restoration, refund and order-state transitions pass sandbox/integration tests.
- Media persists across backend restarts/deploys and is backed up.
- Privacy, terms, seller, refund, affiliate and reward policies are published.
- Monitoring, backup/restore, incident response and support ownership are defined.

This audit describes source and configuration visible in the repository at the audited baseline. External provider activation and live deployment must be verified separately.
