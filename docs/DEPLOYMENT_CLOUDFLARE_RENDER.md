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

Create a Render Blueprint from this repository's `render.yaml` on branch `main`. Supply a PostgreSQL `DATABASE_URL` when Render requests it. Use the actual service URL shown in the Render dashboard as the Cloudflare `BACKEND_ORIGIN` value.

Before connecting the Worker, verify these backend endpoints directly on the Render service:
- `/health` returns HTTP 200 and `status: ok`.
- `/ready` returns HTTP 200 and `database: connected`.
- `/api/v1/docs` displays FastAPI documentation.
- `POST /api/v1/auth/login` is registered as POST in the OpenAPI document.

Render Free is a demo/pilot runtime: it may sleep after inactivity, cold-start, and has ephemeral filesystem storage. The current product-image upload code writes to local disk. Do not treat uploads on a free ephemeral filesystem as durable. Before real seller onboarding, move product media to persistent object storage (for example Cloudflare R2) and test upload/download after redeployment. Use durable database backups before storing customer or order data.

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
