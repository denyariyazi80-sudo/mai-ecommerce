# RAMEIN deployment checklist — Cloudflare only

RAMEIN production uses Cloudflare Workers for the frontend and FastAPI API, Cloudflare Hyperdrive for PostgreSQL connectivity, and Cloudflare R2 for product media. Vercel and Render are not part of this deployment.

## 1. Cloudflare resources

Create or confirm these resources in the same Cloudflare account:

- Worker frontend: `ramein`
- Python Worker API: `ramein-api`
- Hyperdrive configuration connected to a managed PostgreSQL database.
- R2 bucket named exactly `ramein-media`.
- Public HTTPS domain for the R2 bucket (custom domain recommended).

Record the Hyperdrive configuration ID and R2 public base URL. The R2 URL must be HTTPS and must not include a filename.

## 2. API Worker bindings and secrets

The API Worker configuration is `wrangler.api.jsonc`. It declares the `HYPERDRIVE` and `RAMEIN_MEDIA` bindings. Before deploying, replace the Hyperdrive ID and R2 public URL placeholders.

Set these Worker secrets securely (never commit them or paste them into chat):

- `JWT_SECRET_KEY`: unique random secret, at least 32 characters.
- `BANK_ACCOUNT_ENCRYPTION_KEY`: valid Fernet key generated with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
- `MIDTRANS_SERVER_KEY` and `MIDTRANS_CLIENT_KEY`: only when enabling Midtrans; begin with sandbox credentials.

Worker variables are declared in `wrangler.api.jsonc`: `APP_ENV`, `CLOUDFLARE_WORKERS`, `CORS_ORIGINS`, `PAYMENT_FINISH_URL`, `ACCESS_TOKEN_EXPIRE_MINUTES`, and `MIDTRANS_IS_PRODUCTION`.

## 3. GitHub Actions deployment secrets

In GitHub repository Settings → Secrets and variables → Actions, configure:

- `CLOUDFLARE_API_TOKEN`: scoped to the target account with permission to deploy Workers and manage Worker resources needed by Wrangler.
- `CLOUDFLARE_ACCOUNT_ID`
- `CLOUDFLARE_HYPERDRIVE_ID`
- `CLOUDFLARE_R2_PUBLIC_BASE_URL`
- `CLOUDFLARE_DATABASE_URL`: PostgreSQL connection URI for the same database attached to Hyperdrive. Use a SQLAlchemy-compatible `postgresql+pg8000://...` URI. Treat this as a secret.

The deployment workflow first applies all Alembic migrations using `CLOUDFLARE_DATABASE_URL`, then deploys the API Worker and finally the frontend Worker. It runs on pushes to `main` or by manual workflow dispatch. CI on the feature branch validates and bundles the Workers but does not publish production.

## 4. Database and schema

Use PostgreSQL through Hyperdrive; do not use SQLite or the Codespaces filesystem for production data. The deployment workflow applies the repository's Alembic migrations before deploying either Worker. Confirm the schema is at the latest migration revision and configure database backups/restore.

## 5. Smoke tests after deployment

1. Open `https://ramein-api.denyariyazi80.workers.dev/health`; expect HTTP 200.
2. Open `https://ramein-api.denyariyazi80.workers.dev/ready`; expect HTTP 200 and database connected.
3. Open `https://ramein.denyariyazi80.workers.dev/health` and `/ready`; both should proxy to the API.
4. Open `/api/v1/docs` on the frontend Worker domain.
5. Test registration/login, seller onboarding, product upload to R2, catalog, cart/order, and admin flows with test accounts.
6. Keep Midtrans in sandbox until webhook signature verification and the full payment/refund lifecycle have been tested.

## 6. Launch boundaries

A successful build or Worker deployment does not prove the database, secrets, payment gateway, email delivery, or custom domain are ready. Verify each smoke test before accepting real users or transactions. Do not enable production payments until provider credentials and webhook configuration are verified.
