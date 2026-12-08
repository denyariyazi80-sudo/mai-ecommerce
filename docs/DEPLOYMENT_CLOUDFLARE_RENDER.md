# RAMEIN deployment: one public domain

## Target architecture

The browser uses only the Cloudflare origin:

- Frontend: Cloudflare Worker static assets built from `dist/`.
- API: `worker/index.js` forwards `/api/*`, `/health`, `/ready`, and `/media/*` to the FastAPI service.
- Backend runtime: Render Web Service running the existing Dockerfile.
- Database: PostgreSQL (Neon can be used for a pilot; check its current quotas and backup/retention limits).

This is a same-origin browser architecture. The backend may run on a separate server internally; browser code does not call its Render URL directly. This avoids browser CORS configuration between two public origins and removes the dependency on a running Codespace.

## Cloudflare Worker

The repository includes `wrangler.jsonc` and `worker/index.js`.

Cloudflare build configuration:
- Build command: `npm run build`
- Deploy command: `npx wrangler deploy`
- Root directory: repository root
- Static assets: configured by `wrangler.jsonc` to use `./dist`
- SPA fallback: enabled
- API routes: sent to the Worker before static asset handling

Set one Worker runtime variable in the Cloudflare dashboard:
- Name: `BACKEND_ORIGIN`
- Value: the exact HTTPS origin shown by the Render service, for example `https://your-service.onrender.com`
- Do not add a path such as `/api/v1` and do not add a trailing slash.

Do not put database URLs, JWT secrets, payment keys, or other backend secrets in any `VITE_*` variable. Vite variables are compiled into browser-visible JavaScript.

The frontend deliberately uses relative API paths. Do not set `VITE_API_BASE_URL` to a Codespaces URL or Render URL.

## Backend service

Create a Render Blueprint from this repository's `render.yaml` on branch `main`. Supply these values when Render requests them: PostgreSQL `DATABASE_URL`, `CORS_ORIGINS` as a JSON array containing the actual public Cloudflare origin (for example `[\"https://your-worker.workers.dev\"]`), and `PAYMENT_FINISH_URL` as that same origin with a trailing slash. Use the actual service URL shown in the Render dashboard as the Cloudflare `BACKEND_ORIGIN` value. Do not copy the examples literally.

Before connecting the Worker, verify these backend endpoints directly on the Render service:
- `/health` returns HTTP 200 and `status: ok`.
- `/ready` returns HTTP 200 and `database: connected`.
- `/api/v1/docs` displays FastAPI documentation.
- `POST /api/v1/auth/login` is registered as POST in the OpenAPI document.

Render Free is a demo/pilot runtime: it may sleep after inactivity, cold-start, and has ephemeral filesystem storage. Product uploads now support Cloudflare R2 through the S3-compatible API. Configure all five backend variables (`R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_PUBLIC_BASE_URL`) before enabling seller uploads. In production, upload requests deliberately return 503 rather than silently saving to an ephemeral local disk when R2 is not configured. Use durable database backups before storing customer or order data.

## Verification after deployment

Run these checks against the Cloudflare public origin, not the Render URL:

1. `GET /health` returns the FastAPI health response.
2. `GET /ready` returns the database readiness response.
3. `GET /api/v1/docs` loads Swagger UI and its OpenAPI JSON.
4. `GET /api/v1` returns the API name and version.
5. Test buyer registration and login using a test account.
6. Test `GET /api/v1/auth/me` with the returned bearer token.
7. Test seller media upload only after persistent object storage is configured.

Expected routing:
- `/` and client-side routes are served by Cloudflare static assets.
- `/api/v1/*` is proxied to FastAPI with the original HTTP method, headers, body, and query string.
- `/media/*` is proxied to FastAPI.

## Important limits

- A successful frontend deployment does not mean the backend or database is deployed.
- A running Codespace is for development/testing only, not the permanent public backend.
- The free `workers.dev` hostname is suitable for a pilot, not a promise of business-critical uptime.
- Do not accept real payments until Midtrans credentials, webhook signature verification, settlement/refund flows, and production account settings have been verified.

## Product image storage with Cloudflare R2

1. Create an R2 bucket in the Cloudflare dashboard.
2. Create an R2 API token with object read/write access limited to that bucket.
3. Enable a public custom domain for the bucket (recommended) and note its HTTPS base URL.
4. Add these values as Render environment variables, never in Git:
   - `R2_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com`
   - `R2_ACCESS_KEY_ID`
   - `R2_SECRET_ACCESS_KEY`
   - `R2_BUCKET_NAME`
   - `R2_PUBLIC_BASE_URL=https://media.your-domain.example`
5. Redeploy the backend and test upload plus image retrieval from the public media URL.

The backend validates JPEG, PNG, and WebP signatures and limits each upload to 5 MB. R2 uploads are stored under `products/` with immutable cache headers. Keep the R2 bucket private to API writes; expose images through the configured public custom domain.
