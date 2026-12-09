# RAMEIN Cloudflare D1 API staging

This is a separate Python Worker for validating the D1-native authentication
routes. It does not replace the production `ramein` Worker and does not yet
provide catalog, cart, checkout, order, payment, seller operations, or admin
APIs.

## Prerequisites

- Cloudflare D1 database named `ramein-db`.
- Python Workers dependencies from the repository root `pyproject.toml`.
- Wrangler authenticated to the intended Cloudflare account.

## Configure

1. Put the actual D1 database ID in `backend/wrangler.d1.jsonc`.
2. Apply the schema from the repository root:

   ```sh
   npx wrangler d1 execute ramein-db --remote --file=backend/d1_migrations/0001_auth_core.sql\n   npx wrangler d1 execute ramein-db --remote --file=backend/d1_migrations/0002_marketplace_core.sql
   ```

3. Set the staging Worker secrets (use generated, unique values; never commit them):

   ```sh
   npx wrangler secret put JWT_SECRET_KEY --config backend/wrangler.d1.jsonc
   npx wrangler secret put BANK_ACCOUNT_ENCRYPTION_KEY --config backend/wrangler.d1.jsonc
   ```

   The encryption key is required by the shared production settings validator,
   even though this auth-only staging app does not yet expose payout endpoints.
   Password recovery email delivery additionally needs `EMAIL_API_KEY` and
   `EMAIL_FROM`; without them, production recovery tokens are revoked rather
   than left active without delivery.

4. Run locally from the repository root:

   ```sh
   uv run pywrangler dev --config backend/wrangler.d1.jsonc
   ```

5. Create the R2 bucket `ramein-media` in Cloudflare and configure a public HTTPS domain. Replace `R2_PUBLIC_BASE_URL` in the staging config with that public base URL. Midtrans Sandbox/Production credentials must be added as Worker secrets before testing online payments.\n\n6. Deploy only the staging Worker when local checks pass:

   ```sh
   uv run pywrangler deploy --config backend/wrangler.d1.jsonc
   ```

## Staging endpoints

- `GET /health`
- `GET /ready` (checks the D1 binding)
- `GET /api/v1/docs`
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `POST /api/v1/auth/forgot-password`
- `POST /api/v1/auth/reset-password`\n- `GET /api/v1/products`, `GET /api/v1/products/{slug}`\n- `POST /api/v1/seller/applications`, `GET /api/v1/seller/applications/me`\n- `PUT /api/v1/seller/program-preferences`\n- `POST /api/v1/seller/stores`, `GET /api/v1/seller/stores/me`, `GET /api/v1/stores/{slug}`\n- `POST /api/v1/seller/products`, `GET /api/v1/seller/products`, `PATCH /api/v1/seller/products/{id}`, `PATCH /api/v1/seller/products/{id}/status`

Do not point the public RAMEIN frontend at this staging API until the remaining
marketplace routes have been migrated and verified. Do not modify the existing
production Worker configuration as part of this staging setup.
