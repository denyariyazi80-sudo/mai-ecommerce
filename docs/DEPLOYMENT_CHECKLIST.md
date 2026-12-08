# RAMEIN deployment checklist

This repository separates the public Cloudflare frontend/edge proxy from the FastAPI application and its persistent database.

## 1. Cloudflare frontend and edge proxy

The GitHub Actions workflow builds the frontend and runs Worker tests on every relevant push. It deploys only when both repository Actions secrets exist.

Configure once in GitHub:
- Repository: Settings -> Secrets and variables -> Actions -> New repository secret.
- `CLOUDFLARE_API_TOKEN`: a Cloudflare API token scoped to the target account with permission to edit Workers and deploy Workers assets.
- `CLOUDFLARE_ACCOUNT_ID`: the Cloudflare account ID that owns the `ramein` Worker.

Do not put the API token in source code, a committed .env file, or chat.

Configure the Worker runtime variable:
- Cloudflare Dashboard -> Workers & Pages -> ramein -> Settings -> Variables and Secrets.
- Add variable `BACKEND_ORIGIN`.
- Value must be the HTTPS origin only, with no path, query, or trailing endpoint. Example format: `https://your-api-host.example.com`.
- Save and redeploy if Cloudflare prompts.

The temporary GitHub Codespaces forwarded URL is suitable only for a short integration test while the Codespace is running. It is not a production backend address.

## 2. FastAPI backend and database

The Render blueprint in `render.yaml` defines the FastAPI web service, but it expects a PostgreSQL connection to be supplied as `DATABASE_URL`. Provision a managed PostgreSQL database (Neon or Render PostgreSQL) and copy its pooled or direct connection string into the Render service environment.

Set these backend environment variables:
- `APP_ENV=production`
- `DATABASE_URL`: PostgreSQL connection string. Prefer the provider's SQLAlchemy-compatible URI; use `postgresql+psycopg://` if the provider URI starts with `postgresql://`.
- `CORS_ORIGINS=["https://ramein.denyariyazi80.workers.dev"]` (JSON array; replace with the final custom frontend origin when configured).
- `PAYMENT_FINISH_URL=https://ramein.denyariyazi80.workers.dev/`
- `JWT_SECRET_KEY`: unique random secret of at least 32 characters (Render can generate this).
- `BANK_ACCOUNT_ENCRYPTION_KEY`: valid Fernet key. Generate with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
- Optional payment credentials only when configured in Midtrans sandbox: `MIDTRANS_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, `MIDTRANS_IS_PRODUCTION=false`.

The Docker startup command runs `alembic upgrade head` before Uvicorn. Render health check is `/ready`; it confirms database connectivity. `/health` only confirms that the process responds.

## 3. Smoke tests after both services are configured

1. Open `/health` on the backend host; expect HTTP 200 and `{"status":"ok"}`.
2. Open `/ready` on the backend host; expect HTTP 200 and `{"status":"ready","database":"connected"}`.
3. Open the same paths on the Cloudflare Worker domain; they should be proxied to FastAPI.
4. Open `/api/v1/docs` on the Worker domain.
5. Test registration/login, seller onboarding, product listing, cart/order creation, and admin access with test accounts.
6. Keep Midtrans in sandbox until webhook verification and payment lifecycle tests pass.

## 4. Production data and media

Do not use SQLite or the Codespaces filesystem for production data. Confirm PostgreSQL backups and restore procedure. Product media must use persistent storage (Cloudflare R2 or another object store) before relying on uploads; container-local media can disappear on redeploy/restart.

## Current deployment boundaries

- GitHub CI validates frontend build, backend tests/migrations, Worker routing, and Docker image builds.
- Cloudflare deployment requires the two GitHub Actions secrets above.
- Runtime API routing requires the Worker variable `BACKEND_ORIGIN`.
- Production backend deployment requires an external PostgreSQL database and the Render environment variables above.
- Payment processing, SMTP, and production domain setup remain external account/configuration tasks and must be verified before launch.
