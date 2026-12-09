# RAMEIN Cloudflare backend migration (staged)

## Production safety

- Existing frontend Worker configuration remains `wrangler.jsonc`, named `ramein`.
- New API Worker is isolated in `wrangler.python.jsonc`, named `ramein-api`.
- Do not replace the frontend Worker or merge this branch until all integration gates pass.
- After the API is verified, the existing frontend Worker can proxy same-origin API paths to `https://ramein-api.<account-subdomain>.workers.dev` through its existing `BACKEND_ORIGIN` setting.

## Runtime and bindings

FastAPI is hosted through Cloudflare's Python Workers ASGI adapter in `backend/cloudflare_worker.py`. The custom entrypoint passes `self.env` to `asgi.fetch`, making Worker bindings available to FastAPI through `request.scope["env"]`.

Python package metadata is in root `pyproject.toml`. Python Workers require Python 3.13+ and the `python_workers` compatibility flag.

## Database: Hyperdrive adapter implemented, live verification pending

- `backend/app/db.py` now reads the request's `HYPERDRIVE` binding and builds a SQLAlchemy `postgresql+pg8000` engine from its host, port, user, password, and database fields.
- Each request uses SQLAlchemy `NullPool` and disposes its engine/session after use so persistent application-side pools do not compete with Hyperdrive's pool.
- Local development continues to use `DATABASE_URL` (SQLite by default).
- Production fails closed when the Hyperdrive binding is missing.
- `/ready` checks the request-bound database connection.
- `pg8000` is the Worker driver. The conventional `psycopg[binary]` dependency remains in `backend/requirements.txt` for Docker/Alembic environments.

Cloudflare lists pg8000 and psycopg as supported PostgreSQL drivers for Python Workers and documents synchronous SQLAlchemy support. The adapter still requires runtime validation against the actual Hyperdrive binding and Neon database.

Create a Hyperdrive configuration for the Neon database and replace the placeholder ID in `wrangler.python.jsonc`. Do not put the database password or full connection string in Git.

Apply Alembic migrations to Neon once from a controlled migration environment using the conventional PostgreSQL driver. Never run migrations on every request or Worker startup.

## Media: R2 binding implemented, live verification pending

The seller image upload endpoint prefers the native `RAMEIN_MEDIA` R2 binding exposed in the ASGI request scope. The Wrangler file declares the binding, but the bucket name remains a placeholder until the bucket is created. Set `R2_PUBLIC_BASE_URL` to the HTTPS public base URL for the bucket/custom domain before enabling uploads.

The legacy S3-compatible boto3 path remains for non-Workers deployments only. It is imported lazily and is not part of the Python Worker dependency set.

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

Verify the complete import graph and package wheels under the Cloudflare Python Workers runtime. In particular, test `pwdlib[argon2]` and `cryptography`; verify R2 object upload and PostgreSQL connection using the actual Cloudflare bindings. A normal CPython test run does not prove Pyodide compatibility.

## Local checks

From the repository root:

```bash
npm ci
npm run test:worker
npm run build:cloudflare
uv sync --all-groups
uv run pywrangler dev --config wrangler.python.jsonc
```

The GitHub workflow runs dependency resolution, Python compilation, application/Worker imports, and focused database-adapter tests. A passing CI run or Worker startup is not a production-readiness sign-off. Test health, database readiness, registration, login, product catalogue, seller approval, product creation, R2 upload, cart, checkout, order management, and admin flows before switching the frontend proxy.

## Free plan constraint

Cloudflare Workers Free has daily request and per-request CPU limits. Benchmark actual registration, login, catalogue, and order flows before treating Free as suitable for production. If workload limits block real usage, stop and assess a lower-cost architecture before enabling paid billing.
