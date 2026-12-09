# RAMEIN D1 smoke Worker

This is an isolated diagnostic Worker. It does not replace the production
JavaScript Worker and does not expose marketplace APIs.

## Purpose

- Verify the Python Workers runtime.
- Verify the `DB` D1 binding.
- Verify that migration `0001_auth_core.sql` has been applied.

## Setup

1. Create a D1 database named `ramein-db` in the Cloudflare dashboard.
2. Copy its database ID into `wrangler.jsonc` in place of
   `REPLACE_WITH_REAL_D1_DATABASE_ID`.
3. From this directory, run:

   ```sh
   uv run pywrangler dev
   ```

4. Apply the initial schema to the local D1 instance for local testing:

   ```sh
   npx wrangler d1 execute ramein-db --local --file=../../backend/d1_migrations/0001_auth_core.sql
   ```

5. Deploy only this diagnostic Worker when ready:

   ```sh
   uv run pywrangler deploy
   ```

## Endpoints

- `GET /health` — runtime liveness only.
- `GET /ready` — verifies a D1 `SELECT 1`.
- `GET /api/schema-check` — lists installed table names and checks the six
  tables in migration 0001.

The smoke Worker is not a production API. Do not point the RAMEIN frontend at
it and do not switch the production Worker to this configuration.
