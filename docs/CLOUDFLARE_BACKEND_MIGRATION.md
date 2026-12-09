# RAMEIN Cloudflare backend migration (staged)

## Production safety

- Existing frontend Worker configuration remains `wrangler.jsonc`, named `ramein`.
- New API Worker is isolated in `wrangler.python.jsonc`, named `ramein-api`.
- Do not replace the frontend Worker or merge this branch until all integration gates pass.
- The frontend Worker can continue proxying `/api/*`, `/health`, `/ready`, and `/media/*` to the API Worker using its existing `BACKEND_ORIGIN` setting, once the API is verified.

## Runtime

FastAPI is hosted through Cloudflare's Python Workers ASGI adapter in `backend/cloudflare_worker.py`. Python package metadata is in root `pyproject.toml`. Python Workers require Python 3.13+ and the `python_workers` compatibility flag.

## Database: Hyperdrive (not yet wired)

The current `backend/app/db.py` creates a global SQLAlchemy engine from `DATABASE_URL` at import time. This does not consume the request-scoped `HYPERDRIVE` binding. The API Worker must not be deployed for real database traffic until the DB dependency is adapted to Hyperdrive and verified with concurrent requests.

Cloudflare documents PostgreSQL support through Hyperdrive for Python Workers and synchronous SQLAlchemy support. The connection driver must be validated in the actual Worker runtime. Configure a real Hyperdrive ID in `wrangler.python.jsonc` only after creating the Hyperdrive configuration for the Neon database.

Apply Alembic migrations to Neon once from a controlled migration environment before routing production traffic. Never run migrations on every request or Worker startup.

## Media: R2 binding

The seller image upload endpoint now prefers the native `RAMEIN_MEDIA` R2 binding exposed in the ASGI request scope. The Wrangler file declares the binding, but the bucket name remains a placeholder until the bucket is created. Set `R2_PUBLIC_BASE_URL` to the HTTPS public base URL for the bucket/custom domain before enabling uploads.

The legacy S3-compatible boto3 path remains for non-Workers deployments only. It is imported lazily and is not needed by the native R2 path.

## Production secrets and settings

Set secrets through Cloudflare Worker secrets/bindings, never commit them:
- `JWT_SECRET_KEY`: newly generated, unique secret (at least 32 characters)
- `BANK_ACCOUNT_ENCRYPTION_KEY`: newly generated valid Fernet key; never reuse any previously exposed example key
- `APP_ENV=production`
- `CORS_ORIGINS`: explicit HTTPS RAMEIN origin
- `PAYMENT_FINISH_URL`: HTTPS RAMEIN origin
- `R2_PUBLIC_BASE_URL`: HTTPS public media base URL

Do not paste credentials or connection strings into chat or Git.

## Required compatibility checks

Verify the complete import graph and package wheels under the Cloudflare Python Workers runtime. In particular, test `pwdlib[argon2]`, `cryptography`, `psycopg`, and any optional SMTP/S3 paths. A normal CPython test run does not prove Pyodide compatibility.

## Local checks

From the repository root:

```bash
npm ci
npm run test:worker
npm run build:cloudflare
uv sync
uv run pywrangler dev --config wrangler.python.jsonc
```

The Python Worker startup probe is not a production-readiness sign-off. Test health, database readiness, registration, login, product catalogue, seller approval, product creation, R2 upload, cart, checkout, order management, and admin flows before switching the frontend proxy.

## Free plan constraint

Cloudflare Workers Free has daily request and per-request CPU limits. Benchmark actual registration, login, catalogue, and order flows before treating Free as suitable for production. If workload limits block real usage, stop and assess a lower-cost architecture before enabling paid billing.
