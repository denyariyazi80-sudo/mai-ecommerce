# MAI E-Commerce Backend

## Current implementation

- FastAPI application and versioned API.
- Process health endpoint: `GET /health`.
- Database readiness endpoint: `GET /ready` (returns HTTP 503 when the database cannot be reached).
- Buyer registration: `POST /api/v1/auth/register`.
- Buyer login: `POST /api/v1/auth/login`.
- SQLAlchemy user model and database session foundation.
- Argon2 password hashing through pwdlib.
- Signed JWT access tokens.
- Automated API tests using an isolated in-memory SQLite database.

New accounts are created with the `buyer` role. Seller privileges must only be granted after a separate seller application and review workflow; clients cannot choose their own role during registration.

## Development

Use Python 3.12 or newer.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

API documentation is available at `/api/v1/docs`.

## Tests

```bash
pytest -q
```

## Important production prerequisites

- Set a long, randomly generated `JWT_SECRET_KEY` outside source control.
- Configure a managed PostgreSQL database and `DATABASE_URL` using `postgresql+psycopg://...`.
- Set `BANK_ACCOUNT_ENCRYPTION_KEY` to a valid Fernet key and keep it in a managed secret store; production startup rejects a missing or invalid key.
- Set `PAYMENT_FINISH_URL` to the HTTPS frontend payment-return URL and configure explicit HTTPS `CORS_ORIGINS`.
- Apply reviewed Alembic migrations before production traffic; never use the test schema fixture for production.
- Add rate limiting, email verification, password reset, refresh-token/session revocation, and abuse monitoring before public account registration.
- Configure trusted CORS origins for the actual frontend domain. Production startup rejects wildcard or non-HTTPS CORS, SQLite, HTTP payment return URLs, a missing/invalid bank encryption key, and the development JWT secret; use a unique JWT secret of at least 32 characters and an access-token lifetime between 5 and 60 minutes.
- Do not deploy this API publicly until security review and production configuration are complete.


## Seller onboarding endpoints

- `POST /api/v1/seller/applications` — authenticated buyers submit a seller application.
- `GET /api/v1/seller/applications/me` — view the current user's application.
- `POST /api/v1/seller/stores` — create a store only after the account has an approved seller role.
- `GET /api/v1/stores/{slug}` — retrieve an active public store.

Seller applications begin in `pending` status. An authenticated admin can approve or reject them through the moderation endpoints below; no public endpoint allows a user to grant themselves seller privileges.


## Product catalog endpoints

- `GET /api/v1/products` — list active products with optional `q`, `category`, `offset`, and `limit` filters.
- `GET /api/v1/products/{slug}` — retrieve an active public product.
- `POST /api/v1/seller/products` — create a draft product for an approved seller's active store.
- `GET /api/v1/seller/products` — list products belonging to the authenticated seller's own store.

New products are created as `draft` and are not publicly visible until an approved seller publishes them. Product prices are stored as integer IDR amounts. Sellers can attach a public HTTPS `image_url`; the field is optional and image hosting/storage remains the seller deployment responsibility.


## Admin seller moderation

- `GET /api/v1/admin/seller-applications?application_status=pending` — list applications by status.
- `POST /api/v1/admin/seller-applications/{id}/approve` — approve a pending application and grant the seller role.
- `POST /api/v1/admin/seller-applications/{id}/reject` — reject a pending application.

All moderation endpoints require an authenticated account whose role is already `admin`. The one-time bootstrap script is `python -m app.scripts.create_admin` and requires `ADMIN_EMAIL`, `ADMIN_NAME`, and a strong `ADMIN_PASSWORD`; it refuses to run if an admin already exists or the email belongs to an existing account. A durable admin audit trail is still required before production use.


## Cart and order APIs

- `GET /api/v1/cart` — view the authenticated buyer's cart.
- `POST /api/v1/cart/items` — add a product using `product_id` and `quantity`.
- `PATCH /api/v1/cart/items/{product_id}` — change item quantity.
- `DELETE /api/v1/cart/items/{product_id}` — remove an item.
- `POST /api/v1/checkout` — create a pending order, record `payment_method` (`qris`, `bank_transfer`, `ewallet`, or `cod`), and reserve/decrement available stock.
- `POST /api/v1/orders/{order_number}/payment-gateway` — create a Midtrans Snap session for QRIS, e-wallet, or bank transfer and return a hosted `redirect_url`.
- `POST /api/v1/payments/midtrans/notification` — receive Midtrans payment notifications; the backend verifies the SHA-512 signature and exact order amount before marking a pending order paid.
- `GET /api/v1/orders` — view the authenticated buyer's order history.

Online checkout methods use Midtrans Snap when `MIDTRANS_SERVER_KEY` is configured. QRIS is requested as the QRIS channel, e-wallet is restricted to GoPay/ShopeePay, and bank transfer uses the provider's bank-transfer channel alias. The buyer is redirected to the hosted Midtrans payment page. Only a verified webhook can mark an order paid and release the marketplace accounting workflow. Configure the public webhook URL in the Midtrans dashboard as `https://YOUR_API_HOST/api/v1/payments/midtrans/notification`.

COD bypasses the online gateway. The buyer pays the courier on delivery; seller COD remittance reporting and administrator verification remain manual. Do not mark COD orders paid based on a buyer click or a seller-entered tracking number.

Set `MIDTRANS_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, `MIDTRANS_IS_PRODUCTION=false` for Sandbox. Keep keys in environment variables or a managed secret store, never in frontend code or Git. After merchant onboarding and payment-channel activation, set Production credentials and `MIDTRANS_IS_PRODUCTION=true`. The application cannot accept real payments until the merchant account is approved and the webhook is reachable over public HTTPS. Shipping fees, courier booking, and carrier API tracking remain separate integrations.


## Seller order management

- `GET /api/v1/seller/orders` — list sub-orders belonging only to the authenticated seller's store.
- `PATCH /api/v1/seller/orders/{seller_order_id}/status` — move a seller sub-order through its allowed workflow.

A buyer checkout is split into one seller sub-order per store. Supported transitions are `pending -> processing -> shipped -> completed`; seller cancellation and buyer cancellation of eligible unpaid orders restore stock. Shipment booking and live courier rates are not implemented. Sellers enter courier name and tracking number manually; carrier event tracking is not connected.


## Database migrations

The backend schema is managed with Alembic. The initial baseline revision creates the current ORM schema for a fresh database.

```bash
cd backend
alembic upgrade head
```

To create a future migration after changing ORM models:

```bash
alembic revision --autogenerate -m "describe schema change"
alembic upgrade head
```

Review autogenerated migration files before applying them. Back up production data before every schema migration. Do not use `Base.metadata.create_all()` as a production schema deployment strategy.


### Seller shipment tracking

- Sellers can save a courier name and tracking number for each seller order with `PATCH /api/v1/seller/orders/{seller_order_id}/shipment`.
- Shipment details are scoped to the seller's own store. Sellers must add both fields before changing an order to `shipped`.
- The API records the shipment timestamp when the seller marks the order as shipped. This is manual fulfillment data only; it does not book a courier, calculate live shipping rates, or retrieve carrier tracking events.


### Buyer shipment visibility

The buyer order list `GET /api/v1/orders` includes a `shipments` array with one entry per seller/store: store ID, seller-order status, courier name, tracking number, and shipped timestamp when available. Carrier event tracking is not yet connected; the information reflects seller-entered fulfillment updates.


## Product reviews

- `GET /api/v1/products/{product_id}/reviews` — public paginated reviews for an active product.
- `POST /api/v1/products/{product_id}/reviews` — authenticated buyer review with `order_number`, rating (1–5), optional title, and comment.

Reviews require a matching completed seller sub-order containing the product and belonging to the authenticated buyer. A buyer can submit one review per product. Rating validation and a database uniqueness constraint provide additional protection. Review moderation, seller replies, image attachments, and aggregate rating display are not implemented yet.


### Production configuration guard

The settings validator fails application startup for insecure production settings: default/short JWT secret, wildcard or non-HTTPS CORS, SQLite database, non-HTTPS payment return URL, missing/invalid bank encryption key, or token lifetime outside 5–60 minutes. This is a guardrail, not a complete production security review. Rate limiting, verified email, password recovery, session revocation, audit logging, and security monitoring remain launch requirements.


## Buyer wishlist

- `GET /api/v1/wishlist` — list the authenticated buyer's saved active products.
- `POST /api/v1/wishlist/{product_id}` — save an active product.
- `DELETE /api/v1/wishlist/{product_id}` — remove a saved product.

Wishlist records are private to their owner. Products that are inactive or belong to inactive stores cannot be newly saved and are excluded from the returned list. A database uniqueness constraint prevents duplicate product entries per buyer.


## Affiliate and referral foundations

- Registration accepts an optional `referral_code`. Invalid or inactive codes are rejected.
- Each new account receives a unique MAI referral code automatically.
- `GET /api/v1/referrals/me` returns the current user's code, active status, and signup attribution count.
- `GET /api/v1/referrals/me/referrals` lists users attributed to the current account.
- A referred account can be attributed only once; self-referrals and duplicate attribution are blocked by database constraints.

This release records signup attribution only. It does not calculate commissions, award points, or process payouts. Commission rates and eligibility must be approved as commercial policy, and a trusted payment confirmation/webhook is required before any order-based commission can be earned.

## Manual bank transfer confirmation and review

- `GET /api/v1/orders/{order_number}/payment-submission` — buyer views their own transfer confirmation, if submitted.
- `POST /api/v1/orders/{order_number}/payment-submission` — buyer submits the exact order amount, payer name, and bank transfer reference for a `bank_transfer` order.
- `GET /api/v1/admin/payment-submissions?submission_status=pending_review` — administrators review the pending queue.
- `POST /api/v1/admin/payment-submissions/{submission_id}/review` — administrator verifies or rejects a submission with a review note.

A buyer submission never marks an order as paid. Only an authenticated administrator can approve it after independently matching the amount, sender, reference, and actual bank statement. This is a manual fallback workflow and does not connect to a bank or validate transfer references automatically. For QRIS, e-wallet and bank-transfer checkout, the separate Midtrans Snap integration and verified webhook are used when merchant credentials and public HTTPS webhook configuration are active.

## Marketplace accounting ledger

When a bank transfer or COD remittance is verified by an administrator, the application creates one idempotent marketplace ledger row per active seller suborder. The row snapshots gross merchandise value, the active marketplace fee policy, and seller net proceeds.

- Seller net proceeds are first credited to the seller wallet's pending bucket.
- Marketplace fee and gross sale are separately represented in the seller wallet ledger.
- After buyer delivery confirmation, pending net proceeds move to the available bucket.
- Admin reporting is available at `GET /api/v1/admin/marketplace-ledger`.
- The report is an internal accounting record, not a bank balance, payment-provider settlement, or proof of a completed bank transfer.
- Seller payout approval remains `approved_pending_provider`; actual bank transfer still requires an enabled payout provider and its settlement confirmation.

The default marketplace fee is 1% (100 basis points) unless an administrator changes the active fee policy. Fee calculation is applied per seller suborder, rounded to whole rupiah.


## Refund, cancellation after payment, and ledger reversals

Buyer endpoints:
- `POST /api/v1/orders/{order_number}/refund-requests` — submit a refund request for an order that is paid and not cancelled/refunded. Body: `{"reason":"..." }`.
- `GET /api/v1/orders/{order_number}/refund-requests` — view the buyer's own request.

Admin endpoints:
- `GET /api/v1/admin/refund-requests?request_status=pending_review` — review queue. Other states: `approved_pending_provider`, `rejected`, `refunded`.
- `POST /api/v1/admin/refund-requests/{id}/approve` — approve for manual refund processing. Body: `{"note":"..." }`.
- `POST /api/v1/admin/refund-requests/{id}/reject` — reject with a reason.
- `POST /api/v1/admin/refund-requests/{id}/confirm-refunded` — record the actual refund after funds have been returned outside this application. Body includes `refund_reference` and `note`.

The application never sends money back automatically. Admin must first execute and verify the return through the bank/payment provider, then record its reference using `confirm-refunded`. A refund request or approval alone does not change payment status. Confirmation reverses gross sales, marketplace fee, and seller net in a separate immutable adjustment record. Held seller proceeds are removed from pending balance. If proceeds were already released, the amount is recorded as seller recovery due; seller payouts are blocked until that liability is offset by later sales. Later seller proceeds automatically offset outstanding recovery due before becoming withdrawable.

If a paid order is refunded before seller fulfillment begins, its seller orders are cancelled and reserved stock is restored. For orders already processing or shipped, the refund remains an admin-managed return case; physical return, inspection, and courier collection still require operational handling. The refund API currently supports one full-order refund request per order, not partial-item refunds.

The admin marketplace ledger response includes gross/fee/net reversal totals and net totals after refunds. These are internal accounting records, not proof of bank settlement. Real payment-provider refund APIs, webhook reconciliation, and automated courier returns remain external integrations.


## Returns and dispute case management

- `POST /api/v1/orders/{order_number}/cases` — buyer opens one return or dispute case after shipment. Body: `{"case_type":"return|dispute","reason":"...","evidence_url":"https://..." }`. Evidence URL is optional.
- `GET /api/v1/orders/{order_number}/cases` — buyer checks the case for their own order.
- `GET /api/v1/seller/order-cases` — seller sees cases associated with their store.
- `POST /api/v1/seller/order-cases/{case_id}/respond` — seller submits a response. Body: `{"response":"..." }`.
- `GET /api/v1/admin/order-cases?case_status=open` — admin queue. Supported states: `open`, `seller_responded`, `need_more_info`, `resolved`, `rejected`.
- `POST /api/v1/admin/order-cases/{case_id}/resolve` — admin sets `action` to `resolved`, `rejected`, or `need_more_info` with a note.

One case per order is enforced to avoid duplicate parallel investigations. A case is available after shipment, not while an order is still pending or processing. Admin resolution is an operational decision and does not itself issue a refund or transfer money. Evidence is currently stored as a user-supplied HTTPS URL; file upload, malware scanning, retention policy, and evidence moderation must be added before production.


## Affiliate & Creator Center (foundation)

- `POST /api/v1/affiliates/apply` — apply as creator/affiliate with a public channel URL.
- `GET /api/v1/affiliates/me` — view application status, commission rate and product links.
- `POST /api/v1/affiliates/links` — create/reuse a tracked link for an active product after approval.
- `GET /api/v1/r/{code}` — validate a tracked link, increment its click counter and return the product slug.
- `GET /api/v1/admin/affiliate-applications?status=pending_review` — admin review queue.
- `POST /api/v1/admin/affiliate-applications/{id}/review` — approve/reject and set the commission rate in basis points (maximum 30%).

Affiliate applications are separate from signup referral codes. Self-promotion of products from the affiliate's own store is blocked. This foundation tracks approved profiles, product links and clicks only. Checkout attribution, conversion reporting, commission accrual/ledger and affiliate payouts are not yet active; no commission is payable until those controls are implemented and verified. The migration is `0019_affiliate_creator_center.py`.


## RAMEIN Buyer Rewards

- `GET /api/v1/rewards/me` — private points balance and latest 50 ledger entries.
- `GET /api/v1/rewards/missions` — active missions and the buyer's daily claim status.
- `POST /api/v1/rewards/missions/{mission_id}/claim` — claim an active daily check-in mission once per Asia/Jakarta calendar day.
- `GET /api/v1/rewards/vouchers` — list available vouchers.
- `POST /api/v1/rewards/vouchers/{voucher_id}/redeem` — spend points and issue a single-use redemption code.
- `POST /api/v1/rewards/admin/missions` — admin creates a daily check-in mission.
- `POST /api/v1/rewards/admin/vouchers` — admin creates a points voucher.

The initial earning rule is 1 point per Rp1,000 of an order total, credited only after the buyer confirms delivery and the order is marked paid. The points ledger has a database uniqueness key to prevent duplicate awards. A confirmed full refund reverses the order's previously earned points. Mission claims and voucher redemptions are also recorded in the same ledger; voucher redemption is single-use per buyer and decrements finite stock atomically.

Voucher redemption codes are accepted by checkout through `voucher_redemption_code`; the server checks ownership, issue status, expiry, minimum spend, and discount limits, then atomically marks the redemption used and stores the discount on the order. Daily check-in is the only mission type enabled; purchase, review, referral, and social missions must be verified server-side before activation. No points have cash value and points cannot be withdrawn. The admin endpoints are protected by the existing admin role check. No points have cash value and points cannot be withdrawn.


## RAMEIN Game Center

- `GET /api/v1/games/me` — daily play status for Scratch & Win, Spin & Win and Quiz.
- `GET /api/v1/games/leaderboard` — top 20 buyers ranked by current net points; public display names are masked and each buyer can identify their own row.
- `POST /api/v1/games/scratch/play` — one free server-scored scratch reward per Jakarta calendar day.
- `POST /api/v1/games/spin/play` — one free server-scored spin reward per Jakarta calendar day.
- `POST /api/v1/games/quiz/answer` — submit the daily quiz answer; the server validates the answer and awards 15 points for a correct answer.
- Game rewards are written to the same buyer points ledger and each game is protected by a unique user/game/day database constraint. Clients cannot submit reward amounts.
- The current quiz is a foundation example (capital of West Java); game content, prize schedules and campaign controls still need an admin-managed configuration before public launch. Games are free and not tied to purchases.
- Migration: `0022_buyer_games.py`.


### RAMEIN game campaign administration

- `GET /api/v1/games/campaigns/active` — buyer-facing active campaign metadata; quiz answers are never returned.
- `GET /api/v1/games/admin/campaigns` — admin-only campaign list.
- `POST /api/v1/games/admin/campaigns` — create a quiz, scratch, or spin campaign. Prize configurations are server-scored weighted outcomes with bounded points and weights.
- `PATCH /api/v1/games/admin/campaigns/{id}/status?is_active=true|false` — activate or deactivate a campaign.

Campaign start/end timestamps are enforced by the backend. If no active campaign exists, scratch/spin use built-in default prize tables and quiz uses the default Bandung question answer; the buyer UI continues to show the existing quiz prompt until it is wired to the campaign metadata endpoint. Admin access is role-protected. This is campaign configuration, not a guarantee of prize value or cash payout.


### Checkout voucher redemption

- Buyers can redeem points for a voucher in `POST /api/v1/rewards/vouchers/{id}/redeem`, then submit the issued `RV-...` redemption code as `voucher_redemption_code` to `POST /api/v1/checkout`.
- Checkout validates ownership, issued status, voucher activity/expiry, and minimum spend on the server. The voucher can be consumed once only.
- Fixed or percentage discounts reduce the buyer payable total and are allocated proportionally across seller suborders; seller proceeds and marketplace fees are calculated from the discounted seller suborder totals.
- Orders retain the original merchandise subtotal, discount amount, and payable total. A discount cannot reduce the payable total below Rp1.
- The voucher redemption status changes to `used` in the same checkout transaction. If checkout fails, the transaction is rolled back and the voucher remains available.
