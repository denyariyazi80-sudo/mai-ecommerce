# RAMEIN Cloudflare D1 API staging

This Python Worker is an isolated staging API. It does not replace the public JavaScript Worker and must not be connected to the public frontend until the remaining marketplace features are migrated and staging checks pass.

## Cloudflare resources
- D1 database: ramein-db
- R2 bucket: ramein-media
- Public HTTPS domain for R2 media
- Wrangler authenticated to the intended Cloudflare account

## Configure staging
1. Create/select the D1 database ramein-db and copy its database ID into backend/wrangler.d1.jsonc.
2. Create the R2 bucket ramein-media and configure a public HTTPS domain. Replace R2_PUBLIC_BASE_URL in the Wrangler vars with that domain.
3. Apply both migrations from the repository root:

```sh
npx wrangler d1 execute ramein-db --remote --file=backend/d1_migrations/0001_auth_core.sql
npx wrangler d1 execute ramein-db --remote --file=backend/d1_migrations/0002_marketplace_core.sql
```

4. Generate a Fernet key and a strong JWT secret. Store them as Worker secrets, never in Git:

```sh
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
npx wrangler secret put JWT_SECRET_KEY --config backend/wrangler.d1.jsonc
npx wrangler secret put BANK_ACCOUNT_ENCRYPTION_KEY --config backend/wrangler.d1.jsonc
```

5. For email password recovery, add EMAIL_API_KEY and EMAIL_FROM secrets. For online payments, add MIDTRANS_SERVER_KEY and configure Midtrans production mode only after merchant activation.
6. Run local staging checks from the repository root: `uv run pywrangler dev --config backend/wrangler.d1.jsonc`.
7. Deploy only the isolated staging Worker after local tests pass: `uv run pywrangler deploy --config backend/wrangler.d1.jsonc`.

## Implemented D1 staging routes
- Authentication: register, login, profile, forgot password, reset password.
- Seller onboarding: seller application, legal profile, admin legal review and approval.
- Stores and products: public catalog, seller store, product create/update/publish.
- Buyer: saved addresses, cart, wishlist, verified-purchase reviews.
- Orders: checkout, buyer order history, cancellation/restock, delivery confirmation.
- Seller fulfilment: seller order list, shipment details, fulfilment status.
- Payments: Midtrans Snap session and signed notification; manual bank transfer submission and admin review.
- Affiliates: apply, admin approval, product links, click tracking, checkout commission attribution.
- Rewards and games: points ledger, daily mission claim, scratch/spin and challenge games.
- Support: ticket creation, conversation, status management.
- Media: authenticated product image upload to R2.
- Seller wallet: encrypted payout bank account, admin bank verification, wallet ledger/balances, idempotent payout request and admin review.
- Settlement: paid orders create held seller proceeds and marketplace fee ledger entries; delivery confirmation releases net proceeds and affiliate commission.
- Admin: seller/legal review, dashboard summary, order overview.

## Known limitations before production cutover
- Refund recovery workflows, payout-provider completion callbacks, and reconciliation reports still need implementation. The D1 wallet and seller settlement foundation is implemented but not yet verified against real D1.
- Voucher redemption/discounts, COD remittance, shipping carrier integration, ad campaign management, refund workflows, reward cashout, and full admin moderation/reporting still need D1 implementations.
- Midtrans notification currently verifies signature and amount and marks eligible orders paid; accounting settlement and automated expiry/restock workflows must be completed before live transactions.
- Staging API route behavior and Python Worker/D1/R2 runtime compatibility still require actual local Wrangler and remote Cloudflare verification.
- Existing production ramein Worker and frontend routing are intentionally unchanged.

Do not point the public frontend to this staging API or replace the production Worker until remaining items are migrated, CI is green, and end-to-end staging tests pass.
