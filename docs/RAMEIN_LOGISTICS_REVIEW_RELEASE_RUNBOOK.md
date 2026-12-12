# RAMEIN Logistics & Experience Review — Release Runbook

## Release state

- Feature branch: `feature/ramein-logistics-review-center`
- Pull request: #18
- CI at feature head `ea215dff8ee03a1c29dca66533ccfeedddf4abc5`: backend tests, Alembic upgrade, frontend production build, Cloudflare Worker routing/dry-run, Docker Compose validation, and backend/frontend container builds passed.
- This runbook does not authorize a production deployment. The live RAMEIN Worker and live database remain unchanged by this feature branch.

## What is operational now (after the feature is released)

1. Seller records the courier, service, AWB, and optional shipping cost against the seller order.
2. Seller uses the existing order workflow to mark the order as shipped after courier and AWB are saved.
3. The shipment record follows dispatch and buyer delivery confirmation states.
4. Buyer sees shipment and AWB information and can open the internal tracking timeline.
5. After the seller order is completed/delivered, buyer can submit product, seller, and delivery feedback.
6. Admin can enable/disable manual courier choices, inspect shipment records, and hide/republish seller and delivery reviews.

## Important limitations

- JNE, J&T Express, SiCepat, and Pos Indonesia are currently manual AWB-entry choices, not API-connected carriers.
- No live rate calculation, booking, pickup, shipping label, carrier webhook, or carrier event synchronization is enabled.
- The buyer tracking page can show courier and AWB immediately. Detailed scan events appear only when trusted event ingestion is implemented and configured.
- No review bonus points are granted. Do not promise reward points for reviews until the points policy, abuse controls, and ledger idempotency are approved.
- Shipping cost entered by the seller is recorded as information only; it does not recalculate checkout totals or collect additional money.
- Courier delivery status does not itself release seller funds. Existing buyer confirmation and settlement policy remain authoritative.

## Required release sequence

1. Review PR #18 and confirm the base branch has not moved incompatibly.
2. Before merge/deploy, create and verify a restorable backup of the production database. Record the current Alembic revision and confirm the production database URL/target.
3. Apply the migration in a controlled release window. Do not point a local or CI database command at production.
4. Deploy the matching backend and frontend/Worker release together; do not expose frontend calls before the API version is live.
5. Smoke-test: public marketplace home/catalog; buyer login and own-order tracking; seller login and own-store shipment recording; buyer confirmation and review eligibility; admin-only provider and moderation screens.
6. Confirm checkout, Midtrans, bank transfer, COD, seller settlement, and reward ledger behavior remain unchanged.
7. Monitor API errors and shipment writes. Keep the prior deployment and verified database backup available for rollback.

## Rollback

- Roll back the application/Worker deployment first if a regression is detected.
- Do not automatically downgrade migration 0034 on a live database. The migration contains new operational records; assess data retention and schema dependencies before any downgrade.
- Never delete shipment or review records as part of an application rollback.
- If migration fails, stop release, preserve logs, restore only from a verified backup under the database recovery procedure, and do not continue with a partial schema.

## Partner API activation checklist

For each courier/aggregator, obtain written commercial approval and official sandbox/production credentials; store secrets only in server-side secret management; implement and test rate quote, booking, cancellation, label, tracking, webhook signature verification, idempotency, retries, and reconciliation; then enable production integration via a separately reviewed release. Keep manual AWB entry as fallback.
