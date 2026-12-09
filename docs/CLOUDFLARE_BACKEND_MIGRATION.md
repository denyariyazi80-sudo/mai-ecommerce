# RAMEIN Cloudflare backend migration (staged)

## Current production safety

- The existing JavaScript Worker configuration remains `wrangler.jsonc`.
- The existing public frontend Worker remains named `ramein`.
- The new Python API Worker is isolated in `wrangler.python.jsonc` and is named `ramein-api`.
- Do not replace the existing production Worker or merge this branch until all gates below pass.

## Runtime entrypoint

Cloudflare Python Workers support FastAPI through the ASGI adapter. The experimental entrypoint is `backend/cloudflare_worker.py`; dependencies and Python runtime metadata are in the root `pyproject.toml`.

## Mandatory integration work before deployment

1. **Hyperdrive database injection:** the current `backend/app/db.py` constructs a SQLAlchemy engine at import time from `DATABASE_URL`. It does not yet consume the request-scoped `HYPERDRIVE.connection_string` binding. Add and test a Cloudflare-aware database session/engine adapter before public API traffic is routed here.
2. **R2 media binding:** `backend/app/api/media.py` currently uses boto3 and local filesystem writes. It must be adapted to a Cloudflare R2 binding (or a verified compatible S3 client) before product uploads are enabled.
3. **Worker runtime dependency compatibility:** verify all application imports and package wheels under Pyodide/Python Workers. In particular, verify `pwdlib[argon2]`, `cryptography`, `psycopg`, and `boto3`. Do not assume that passing the regular CPython requirements file proves Worker compatibility.
4. **Production settings:** provide secrets through Cloudflare Worker secrets/bindings, not committed files. Generate a fresh private `JWT_SECRET_KEY` and `BANK_ACCOUNT_ENCRYPTION_KEY`; do not reuse any previously exposed example key. Set production CORS to the RAMEIN origin and set `PAYMENT_FINISH_URL` to the HTTPS public origin.
5. **Database migrations:** apply Alembic migrations to Neon once from a controlled migration environment before directing production traffic. Do not run migrations on every request or every Worker startup.
6. **Frontend routing:** only after API health and integration tests pass, switch the frontend's same-origin API routes from the current `BACKEND_ORIGIN` proxy to the Python API Worker. Keep rollback instructions and the previous frontend Worker available.

## Local validation

From the repository root, install the existing Node dependencies and run:

```bash
npm ci
npm run test:worker
npm run build:cloudflare
```

For the Python Worker experiment, install Python 3.13+ and uv, then run:

```bash
uv sync
uv run pywrangler dev --config wrangler.python.jsonc
```

The Python Worker command is an integration probe, not a production-readiness sign-off. A successful frontend build or Worker startup alone does not prove database, authentication, uploads, checkout, or seller flows work.

## Free plan constraint

Cloudflare Workers Free has request and CPU limits. Benchmark real registration, login, product listing, and order flows before treating the Free tier as suitable for production. If a workload exceeds Free limits, stop and evaluate a lower-cost architecture before enabling paid billing.
