# RAMEIN Logistics & Experience Center — Technical Implementation Plan

Status: feature implementation and admin operations UI are present on this isolated feature branch. CI at commit ea215dff8ee03a1c29dca66533ccfeedddf4abc5 passed backend tests, migration upgrade, frontend build, Worker routing/dry-run, and container validation. Production release remains gated by verified live database backup, controlled migration window, deployment smoke tests, and partner credentials for carrier APIs.
Branch: feature/ramein-logistics-review-center

## Goals and safety boundaries

Build a multi-courier shipping layer and verified post-purchase reviews without changing the existing checkout, payment, COD, seller payout, or order-state behavior until each migration and test is ready.

Initial operating assumptions:
- Operator/legal contracting entity: PT Perseorangan Mai Solution Hub.
- Initial volume: fewer than 100 parcels/month.
- Initial operational focus: Bandung Raya; nationwide expansion later.
- No courier is considered integrated until credentials, commercial approval, sandbox tests, and production approval exist.
- No courier credentials or API secrets may be stored in the browser or committed to Git.

## Existing code discovered

- FastAPI application: backend/app/main.py.
- SQLAlchemy core models: backend/app/models.py.
- Order and seller shipment records already exist: Order, OrderItem, SellerOrder.
- Seller can currently save courier_name and tracking_number using PATCH /api/v1/seller/orders/{seller_order_id}/shipment.
- Seller can mark an order shipped only after courier and tracking number are present.
- Buyer product review API already exists in backend/app/api/reviews.py. It requires a completed SellerOrder and authenticates the buyer.
- Buyer point ledger exists in backend/app/reward_models.py and is append-only with a uniqueness guard on (user_id, source_type, source_id, entry_type).
- Frontend is React + TypeScript in src/App.tsx and uses same-origin /api/v1 requests through the Cloudflare Worker.

## Workstream A — Logistics Center

### Data model (new Alembic migration required)
1. courier_providers
   - id, code (unique), display_name, integration_type (manual|aggregator|direct_api)
   - enabled, sandbox_enabled, production_enabled, created_at, updated_at
   - Never store secrets in this table.
2. shipment_quotes
   - id, seller_order_id, courier_code, service_code, service_name
   - origin/destination postal codes, weight_grams, price_idr, etd_text
   - expires_at, provider_quote_id, created_at
3. shipments
   - id, seller_order_id (unique for initial one-parcel-per-seller-order flow)
   - courier_code, service_code, service_name, tracking_number
   - status (draft|quoted|booked|picked_up|in_transit|delivered|failed|returned|cancelled)
   - shipping_cost_idr, provider_order_id, label_url, booked_at, shipped_at, delivered_at
   - provider_payload_reference (opaque reference only; avoid storing sensitive payloads)
4. shipment_events
   - id, shipment_id, provider_event_id (nullable), status, description, event_time, raw_event_json
   - unique provider_event_id per provider where available; idempotent webhook ingestion.
5. courier_webhook_events
   - id, provider_code, event_key (unique), received_at, processed_at, processing_status
   - Persist deduplication key and minimal diagnostic data; redact secrets and personal data.

### Provider adapter contract
Define a provider-neutral interface:
- get_rates(shipment_request) -> normalized service quotes
- create_shipment(quote_id, shipment_request) -> AWB, label and provider reference
- cancel_shipment(provider_reference) -> normalized result
- track_shipment(tracking_number) -> normalized tracking events
- verify_webhook(headers, body) -> verified event or reject

Implement ManualCourierAdapter first (current seller enters courier and AWB). Add AggregatorAdapter only after contract/account and credentials. Direct JNE/J&T adapters are separate implementations and must not leak provider-specific fields into checkout.

### API surface (all under /api/v1)
- GET /logistics/providers — enabled courier options safe for clients.
- POST /logistics/quotes — authenticated buyer/seller context; validate addresses and package data.
- POST /seller/orders/{seller_order_id}/shipments — seller books shipment from a valid quote or records manual shipment.
- GET /orders/{order_number}/shipments — only owning buyer; normalized tracking.
- GET /seller/shipments — only seller's own shipments.
- GET /admin/logistics/shipments — admin only, filters and operational summary.
- POST /logistics/webhooks/{provider_code} — provider signature verification, idempotent event ingestion.
- POST /admin/logistics/providers and PATCH /admin/logistics/providers/{provider_id} — admin-only provider configuration without exposing secrets.

### State rules
- Booking a shipment does not mark an order paid.
- Courier events do not change payment or seller settlement state.
- A verified delivered event may mark a seller-order delivered/awaiting buyer confirmation, but must not auto-release funds unless existing settlement policy explicitly allows it.
- Preserve current buyer confirmation / order completion rules.
- Duplicate webhook events must be safe and idempotent.
- Manual tracking remains available if an API provider is unavailable.

## Workstream B — Experience & Review Center

### Data model (new Alembic migration required)
1. seller_reviews
   - id, seller_order_id, order_id, store_id, buyer_user_id
   - rating (1..5), comment, created_at, moderation_status
   - unique (seller_order_id, buyer_user_id)
2. delivery_reviews
   - id, seller_order_id, shipment_id nullable, buyer_user_id
   - courier_code, rating (1..5), punctuality_rating, handling_rating, courier_attitude_rating
   - comment, created_at, moderation_status
   - unique (seller_order_id, buyer_user_id)
3. Extend product review workflow safely:
   - retain existing ProductReview table and existing API compatibility.
   - add optional order_item_id / review scope only via a forward migration after assessing legacy data.
   - do not change existing unique(user_id, product_id) constraint in-place without a migration plan.

### Review eligibility and integrity
- Only the authenticated buyer who owns the order can review.
- SellerOrder must be delivered/completed (use canonical status mapping; do not accept seller-supplied arbitrary delivery claims).
- Product review must be tied to a product actually present in that seller order.
- Seller review: one per seller order.
- Delivery review: one per seller order/shipment.
- Rating 1..5; text moderation and report flow.
- Do not require a positive rating; no reward for high stars.
- Reward is issued only after all required review sections are valid and only once, using BuyerPointLedgerEntry with source_type='order_review' and source_id=<seller_order_id>. Use one ledger entry for the complete review bundle. Do not hard-code a reward amount until admin reward policy is configured.
- Reviews never block order completion or buyer access.

### API surface
- GET /reviews/eligible — buyer's completed orders with outstanding review sections.
- POST /seller-orders/{seller_order_id}/reviews — submit product, seller and delivery ratings in one atomic request.
- GET /products/{product_id}/reviews — preserve existing endpoint.
- GET /stores/{store_id}/reviews — public aggregate and approved reviews.
- GET /admin/reviews — admin moderation queue.
- PATCH /admin/reviews/{review_type}/{review_id} — hide/restore with audit note.

### Frontend placements
- Buyer order history/detail: show “Beri penilaian” after delivered/completed.
- Buyer order detail: show courier, AWB, and tracking timeline.
- Seller Center > Orders: select courier/manual shipping, enter package weight and pickup note, create/record AWB, print label if provider supports it.
- Seller Center > Store profile: show aggregate store rating and approved feedback.
- Product detail: show product rating and approved review list.
- Admin Center > Logistics: provider activation, shipment list, exception queue, webhook health.
- Admin Center > Reviews: moderation queue and rating analytics.
- Load logistics and review widgets independently; a failure must not break catalog, checkout, payment, or core dashboards.

## Rollout sequence

1. Add migration(s) with explicit current Alembic head(s); inspect all heads before writing migration. Do not guess down_revision.
2. Add models and API with role/ownership tests.
3. Add frontend components and connect them to existing request() helper.
4. Run backend pytest, Alembic upgrade/downgrade checks, frontend npm run build, and worker tests.
5. Deploy backend migration before frontend relying on new endpoints.
6. Initially enable ManualCourierAdapter only. Enable aggregator/direct API only after partner approval and credentials.
7. Pilot with a small group of sellers and real low-value test shipments; reconcile shipping cost and order status.
8. Monitor webhook retries, failed bookings, duplicate events, delivery exceptions, and review reward idempotency.

## Acceptance tests

- Existing checkout/payment/COD/refund/payout tests remain green.
- Buyer cannot view another buyer's shipment or submit another buyer's review.
- Seller cannot create shipment for another store's order.
- Product/seller/delivery review rejected before eligible delivery state.
- Duplicate review and duplicate reward requests cannot create duplicate rows/points.
- Invalid webhook signature is rejected; duplicate valid webhook is idempotent.
- Courier webhook cannot alter payment_status or release seller funds.
- If logistics API fails, manual tracking and order history still work.
- Frontend build and Cloudflare worker tests pass.

## Current implementation boundary

This branch now contains the initial ORM models, migration 0034, authenticated buyer review submission/eligibility APIs, seller manual courier/resi entry, buyer-owned shipment tracking API, and buyer/seller UI components. These changes are not yet merged or deployed. The review UI is available only when the API returns eligible completed seller-orders. Courier provider rows are seeded as manual-recording options; JNE/J&T are not connected to their live APIs. No rate shopping, automatic booking, label generation, live webhook tracking, shipping charge calculation, admin moderation dashboard, or review reward issuance is active yet. No production courier credentials or partner account have been activated. Seller dispatch and buyer delivery confirmation now synchronize the local shipment status without changing payment or settlement rules.


## Validation and deployment note

- Feature branch is isolated from main; the changes have not been merged or deployed to the production Worker.
- The GitHub Actions workflow currently returned no run record for the feature commits, so backend tests, migration execution, and frontend typecheck/build have not yet been independently confirmed by CI.
- Vercel reported a build-rate-limit failure for the preview deployment. This is an account/build quota response, not evidence of a source-code test failure; retry preview after the quota resets.
- Do not run production Alembic migration or deploy the Worker until CI is green and the database backup/rollback window is prepared.


## Release handoff

See `docs/RAMEIN_LOGISTICS_REVIEW_RELEASE_RUNBOOK.md` for the release sequence, operational limitations, smoke tests, and rollback rules. Do not apply migration 0034 to the live database from a development or CI environment. Keep the current production marketplace unchanged until a verified backup and controlled release window are available.


## Courier reputation — implemented on feature branch

Buyer delivery reviews are stored independently from seller experience reviews. The delivery score covers overall delivery experience, punctuality, package handling, and courier attitude. Admin moderation controls whether a delivery review is published or hidden.

The public aggregate endpoint `GET /api/v1/logistics/reviews/summary` groups published delivery reviews by the recorded courier display name and returns:
- published review count;
- average overall rating;
- average punctuality rating;
- average package-handling rating;
- average courier-attitude rating.

Only aggregate scores are exposed publicly; buyer identifiers and free-text comments are not included. Hidden reviews are excluded from public aggregates. The admin Logistics & Review Center also displays a separate average score and review count for each courier based on published reviews.

Limitations: grouping currently uses the courier display name recorded on the seller order, not a durable provider ID. Historical orders with missing or inconsistent courier names may appear as separate labels. This is a reputation/feedback feature, not proof of courier service quality and not a live carrier integration. Courier APIs, rate quotes, booking, labels, and webhook tracking remain outside this release.
