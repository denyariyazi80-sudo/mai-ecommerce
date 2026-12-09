# RAMEIN deployment checklist — Cloudflare only

RAMEIN production uses Cloudflare Workers for frontend and FastAPI API, Cloudflare Hyperdrive for PostgreSQL connectivity, and Neon PostgreSQL for persistent data. R2 is optional and is intentionally deferred to avoid requiring a payment method for the first launch. Vercel and Render are not part of this deployment.

## 1. Cloudflare resources

- Frontend Worker: `ramein`
- Python API Worker: `ramein-api`
- Hyperdrive configuration: `ramein-db`, connected to Neon project `ramein-production`, branch `production`, database `neondb`.
- R2 bucket is not required for core API/frontend launch.

Record the Hyperdrive configuration ID from its dashboard URL (the segment after `/workers/hyperdrive/` and before `/settings`).

## 2. API Worker secrets

Set these Worker secrets securely (never commit them or paste them into chat):

- `JWT_SECRET_KEY`: unique random secret, at least 32 characters.
- `BANK_ACCOUNT_ENCRYPTION_KEY`: valid Fernet key generated with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
- Midtrans keys only when enabling the payment gateway; start with sandbox credentials.

The API Worker configuration `wrangler.api.jsonc` declares Hyperdrive. It does not require an R2 bucket or R2 public URL.

## 3. GitHub Actions deployment secrets

In repository Settings → Secrets and variables → Actions, configure:

- `CLOUDFLARE_API_TOKEN`
- `CLOUDFLARE_ACCOUNT_ID`
- `CLOUDFLARE_HYPERDRIVE_ID`
- `CLOUDFLARE_DATABASE_URL`: direct Neon PostgreSQL connection URI for running Alembic migrations. Use a SQLAlchemy-compatible `postgresql+pg8000://...` URI. Treat it as a secret; never paste it into chat or commit it.

The workflow applies Alembic migrations before deploying the API Worker and then the frontend Worker. It runs on pushes to `main` or by manual workflow dispatch. Feature-branch CI validates code but does not publish production.

## 4. Media limitation without R2

The marketplace APIs and catalog can run without R2. Product image upload endpoint intentionally returns HTTP 503 until persistent media storage is configured. During the first launch, products may use externally hosted HTTPS image URLs if the product form/API accepts them. Do not rely on local filesystem uploads in Cloudflare Workers.

## 5. Smoke tests after deployment

1. API `/health` returns HTTP 200.
2. API `/ready` returns HTTP 200 and confirms database connectivity.
3. Frontend Worker `/health` and `/ready` proxy correctly.
4. `/api/v1/docs` loads on the frontend Worker domain.
5. Test registration/login, seller onboarding, catalog, cart, order creation, and admin flows.
6. Test image upload only after R2 is configured.
7. Keep Midtrans in sandbox until payment callbacks, settlement, refunds, and ledger behavior are verified.

## 6. Launch boundaries

A successful build or Worker deployment does not prove production secrets, database access, payment gateway, or email delivery are ready. Verify smoke tests before accepting real users or transactions. Do not enable production payments until provider credentials and webhook configuration are verified.
