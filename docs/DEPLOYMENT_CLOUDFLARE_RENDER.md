# RAMEIN deployment: one public domain

## Target architecture

The browser uses only the Cloudflare origin:

- Frontend: Cloudflare Worker static assets built from `dist/`.
- API: `worker/index.js` forwards `/api/*`, `/health`, `/ready`, and `/media/*` to the FastAPI service.
- Backend runtime: Render Web Service running the existing Dockerfile.
- Database: PostgreSQL (Neon can be used for a pilot; check its current quotas and backup/retention limits).

This is a same-origin browser architecture. The backend may run on a separate server internally; browser code does not call its Render URL directly. This avoids browser CORS configuration between two public origins and removes the dependency on a running Codespace.

## First-time Cloudflare account connection and automatic deploy

The repository now includes `.github/workflows/deploy-cloudflare.yml`. Once the two GitHub Actions secrets below are saved, every relevant push to `main` builds the frontend, runs Worker routing tests, and deploys the Worker/assets to Cloudflare. A manual run is also available from GitHub Actions.

1. Create/sign in to a Cloudflare account at https://dash.cloudflare.com/sign-up. Verify the email address.
2. In the Cloudflare dashboard, open **Workers & Pages** and confirm Workers are available for the account. No domain purchase is required for the initial `workers.dev` pilot.
3. Open **My Profile → API Tokens → Create Token**. Use the **Edit Cloudflare Workers** template (or a custom token with account-level Workers Scripts edit permission and the minimum required account access). Copy the token once and keep it private.
4. Find the Cloudflare **Account ID** in the account overview/sidebar. This is not the Zone ID.
5. In GitHub open this repository → **Settings → Secrets and variables → Actions → New repository secret**. Add:
   - `CLOUDFLARE_API_TOKEN` = the token from step 3
   - `CLOUDFLARE_ACCOUNT_ID` = the Account ID from step 4
6. Do not paste either value into chat, source code, `.env`, or a committed file.
7. Open **Actions → Deploy RAMEIN to Cloudflare Workers → Run workflow**. The workflow builds `dist/` and deploys the Worker using `wrangler.jsonc`.
8. When Cloudflare reports success, open Workers & Pages → `ramein` and copy the actual `workers.dev` URL shown by Cloudflare. Do not guess the URL.
9. Once the Render backend exists, open Worker **Settings → Variables and Secrets** and add `BACKEND_ORIGIN` as a secret with the exact HTTPS Render origin (no path or trailing slash). Save and redeploy the Worker.

**Important:** this workflow deploys the public frontend/edge Worker only. The FastAPI backend, PostgreSQL database, and R2 bucket must also be provisioned and configured as described below. Until `BACKEND_ORIGIN` points to a healthy backend, API requests intentionally return HTTP 503; this is safer than showing a fake working marketplace.

## Cloudflare Workers Builds (Git integration)

Cloudflare stores Workers Builds CI settings separately from `wrangler.jsonc`. The repository now pins Wrangler 4, npm 10.9.2 (`packageManager`), and Node.js 22.12.0 through `.nvmrc` (also reflected in the package engine requirement). Configure the connected Worker once:

1. Open Cloudflare Dashboard → Workers & Pages → `ramein` → Settings → Builds.
2. Set the repository root directory to `/`.
3. Leave the dashboard **Build command** empty. The configured Wrangler deploy/preview commands invoke the repository's `build.command` from `wrangler.jsonc`; setting a second build command would compile the frontend twice.
4. Set **Deploy command** to `npm run deploy:cloudflare`.
5. Set **Preview command** to `npm run preview:cloudflare` if preview builds are enabled. This creates a Worker Preview rather than promoting the branch to production.
6. Ensure the build environment uses Node.js 22.12 or newer and npm 10.9.2 (the repository declares both versions). Save the settings and retry the latest failed build.

Important: Workers Builds does not read Wrangler's `build.command` as its separate CI Build command. However, the `wrangler deploy` and `wrangler preview` commands run that custom build step themselves. The dashboard Deploy and Preview commands must therefore invoke the matching package scripts.

## Cloudflare Worker

The repository includes `wrangler.jsonc`, `worker/index.js`, and a pinned Wrangler 4 development dependency.

Cloudflare Workers Builds settings:
- Build command: leave empty (Wrangler runs the custom build below)
- Deploy command: `npm run deploy:cloudflare`
- Preview command: `npm run preview:cloudflare`
- Root directory: repository root
- Node.js: 22.12 or newer

Wrangler project configuration:
- Custom build command: `npm run build:cloudflare`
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
