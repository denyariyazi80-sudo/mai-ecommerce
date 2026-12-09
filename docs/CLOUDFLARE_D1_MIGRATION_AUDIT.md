# Cloudflare-native D1 migration audit

Date: 2026-12-09
Target branch: feature/cloudflare-python-backend

## Verified current state

- `wrangler.jsonc` currently starts `worker/index.js`, a JavaScript Worker that serves Vite assets and proxies API requests to `BACKEND_ORIGIN`.
- `worker/index.js` returns HTTP 503 for API paths when `BACKEND_ORIGIN` is absent or invalid. This explains the observed login error.
- `backend/app/main.py` contains the existing FastAPI application and all marketplace routers.
- `backend/app/db.py` creates synchronous SQLAlchemy engines and sessions. In production it expects a Cloudflare Hyperdrive binding and uses PostgreSQL via `pg8000`.
- `pyproject.toml` already lists FastAPI and Cloudflare Python Workers runtime packages, but this is only dependency scaffolding; it is not currently the Wrangler entrypoint.
- `backend/app/api/media.py` already contains an R2 binding path using `request.scope["env"].RAMEIN_MEDIA`.
- Existing deployment workflow builds/deploys the JavaScript Worker and frontend assets. It does not deploy the FastAPI application as a Python Worker.
- The current source therefore is not a complete Cloudflare-native D1 deployment.

## Target architecture

- One Cloudflare Python Worker running the existing FastAPI app.
- Static frontend assets served through the same Worker using the ASSETS binding.
- Cloudflare D1 binding named `DB`.
- Cloudflare R2 binding named `RAMEIN_MEDIA`.
- Worker secrets for JWT, bank-account encryption, and payment provider credentials.
- No Render, Neon, external PostgreSQL, or Hyperdrive in the target architecture.

## Critical compatibility constraint

The current API routers depend on SQLAlchemy `Session` operations, synchronous transactions, ORM relationships, and PostgreSQL-oriented behavior. Cloudflare D1 is accessed through its Worker binding API (`prepare/bind/first/all/run/batch`), not through a TCP SQLite/PostgreSQL connection string. Merely adding a D1 binding or changing `DATABASE_URL` will not make the existing SQLAlchemy sessions work.

A D1-native persistence adapter or repository layer must be implemented and the API routers migrated to it. SQL semantics and transaction boundaries must be checked endpoint-by-endpoint. D1 does not support arbitrary SQL transaction-control statements through prepared statements; use the documented batch/transaction patterns.

## Progress update (2026-12-09)

- Added `backend/app/d1.py`: asynchronous D1 binding wrapper for parameterized `all`, `first`, `run`, and `batch` calls, plus a FastAPI dependency.
- Added isolated `backend/app/api/d1_auth.py`: D1-native register, login, `/me`, forgot-password, and reset-password routes. Buyer/seller onboarding, seller legal profile, own referral code, and referral attribution are written in one D1 batch. Password reset tokens are hashed, expire after 30 minutes, and are consumed once. It is not mounted into the production FastAPI app or production Worker.
- Added `backend/app/d1_main.py`, `backend/d1_worker.py`, `backend/wrangler.d1.jsonc`, and `backend/README_D1_STAGING.md`: an isolated Python Worker/ASGI staging entrypoint and setup guide. It exposes only health/readiness and D1 auth routes; production Wrangler config remains unchanged.
- Expanded `backend/tests/test_d1_auth.py`: SQLite-backed route tests cover buyer/seller registration, login, password recovery, seller/store/product lifecycle, cart/wishlist, reviews, checkout, cancellation/restock, and saved-address checkout. GitHub Actions run 151 passed the D1 adapter, migration, and route test suite.
- Added `backend/tests/test_d1.py`: fake-binding unit tests for the D1 wrapper; passed in GitHub Actions run 151.
- Added `backend/tests/test_d1_migration.py`: SQLite compatibility tests for auth, marketplace, order, support, rewards, affiliate, wallet, payout, and settlement schema constraints; passed in GitHub Actions run 151.
- Added `backend/d1_migrations/0001_auth_core.sql`: additive D1 schema for users, password reset tokens, seller applications, seller legal profiles, referral codes, and referral attributions.
- Added isolated diagnostic project `cloudflare/d1-smoke/` with a minimal Python Worker, its own Wrangler config, minimal Python dependency manifest, and setup guide. It exposes `/health`, `/ready` (D1 SELECT 1), and `/api/schema-check` (checks initial auth tables).
- The diagnostic and D1 API staging configs use an explicit placeholder D1 database ID and are intentionally not deployable until the user creates/selects the D1 database and supplies its real ID.
- No existing SQLAlchemy route has been switched to D1 yet. The production Wrangler entrypoint and deployment workflow remain unchanged.
- GitHub Actions run 151 passed Python compileall, D1 adapter/migration/route tests, staging FastAPI import, PyWrangler CLI check, and Python Worker dry-run bundle. This is not a substitute for testing against a real Cloudflare D1/R2 binding. No remote D1 migration or staging deployment has been performed.

## Required implementation phases

1. Add and verify a dedicated Python Worker entrypoint using `workers.asgi.entrypoint(app)`; configure Wrangler with `compatibility_flags: ["python_workers"]` and preserve static asset handling. The existing diagnostic Worker is not the marketplace API.
2. Implement an async D1 data-access layer around the Python FFI binding. Add tests for parameter binding, row conversion, writes, batches, and errors.
3. Inventory every model, migration, ORM query, relationship, and transaction. Convert schema/migrations to D1-compatible SQLite SQL and create a repeatable D1 migration runner.
4. Continue migrating ads, voucher redemption, COD remittance, refund/recovery workflows, and remaining administrative reporting to the D1 layer. Authentication, seller applications, store management, product catalog, buyer cart, wishlist, verified-purchase reviews, checkout, buyer orders/cancellation, seller fulfilment, saved addresses, Midtrans Snap/webhook, admin seller/legal review, D1 wallet/payout-bank/payout-request APIs, seller settlement ledger, and R2 product upload now have isolated D1 route implementations, but have not been run against Cloudflare D1 and are not production-wired. Preserve authorization, atomic stock updates, idempotency, and ledger invariants.
5. Connect R2 media storage and verify uploads/retrieval after deployment.
6. Add integration tests against local D1/Wrangler and smoke tests against a staging Worker.
7. Only after all tests pass, change the production Worker entrypoint and deploy. Keep the existing production deployment recoverable until cutover is verified.

## Release gates

- No API route returns the placeholder 503 because of missing `BACKEND_ORIGIN`.
- `/health`, `/ready`, `/api/v1/docs`, registration, login, and `/api/v1/auth/me` pass on local D1.
- Buyer-to-seller checkout, stock reservation/decrement, cancellation/restock, payment notification idempotency, seller ledger, and admin actions pass integration tests.
- R2 upload and public media retrieval pass.
- No external database URL, Render service, Neon project, or Hyperdrive binding is required at runtime.

## References

- Cloudflare FastAPI on Python Workers: https://developers.cloudflare.com/workers/languages/python/packages/fastapi/
- Query D1 from Python Workers: https://developers.cloudflare.com/d1/examples/query-d1-from-python-workers/
- D1 binding API: https://developers.cloudflare.com/d1/worker-api/d1-database/
- Python Workers FFI: https://developers.cloudflare.com/workers/languages/python/ffi/
