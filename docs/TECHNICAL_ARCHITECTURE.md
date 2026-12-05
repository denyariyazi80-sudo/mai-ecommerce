# MAI E-Commerce — Technical Architecture

## 1. Architecture decision

Use a modular monolith for the first release. This keeps deployment and operations manageable while preserving clear boundaries that can be extracted into services if scale later requires it.

## 2. Application stack

### Frontend
- React 18
- Vite
- TypeScript (strict mode)
- Tailwind CSS
- React Router for page navigation
- TanStack Query for server-state caching
- React Hook Form and Zod for form validation
- Lucide React for icons

### Backend
- Python 3.12+
- FastAPI
- SQLAlchemy 2
- Alembic migrations
- Pydantic validation
- PostgreSQL in shared/staging/production environments
- SQLite only for isolated local tests where appropriate

### Operations
- GitHub as source control and CI.
- Vercel for the frontend when deployment is intentionally approved.
- Backend hosting and managed PostgreSQL to be selected after cost, region, backup, and free-tier review.
- Object storage for product images; do not store uploaded image binaries in the relational database.

## 3. Logical modules

1. Identity & Access — accounts, sessions, roles, permissions.
2. Buyer — profile, addresses, favorites.
3. Seller — applications, stores, seller membership.
4. Catalog — categories, products, variants, media.
5. Inventory — stock records and stock movements.
6. Cart — buyer cart and cart items.
7. Orders — order snapshots, line items, status history.
8. Payments — provider-neutral payment intents and payment events.
9. Fulfillment — shipments, carrier references, tracking events.
10. Affiliate — attribution, commission ledger, payout batches.
11. Loyalty — points ledger, vouchers, missions, reward redemption.
12. Admin & Audit — moderation, policy configuration, audit events.

## 4. Security boundaries

- Authentication identifies the user; authorization checks role and resource ownership.
- Seller endpoints must scope every query to the authenticated seller/store.
- Admin permissions must be explicit and separately audited.
- Never accept product price, discount, shipping fee, commission, or order total as authoritative from the browser.
- Recalculate prices and validate stock on the server during checkout.
- Use idempotency keys for order/payment creation where retries are possible.
- Verify payment and shipping webhooks using provider signatures before processing.
- Store secrets only in deployment environment variables or a secret manager; never commit credentials.
- Avoid logging passwords, tokens, full payment details, or unnecessary personal data.

## 5. Suggested repository layout

```text
mai-ecommerce/
├── .github/workflows/
├── docs/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   ├── tests/
│   ├── alembic/
│   └── requirements.txt
├── src/
│   ├── app/
│   ├── components/
│   ├── features/
│   ├── pages/
│   ├── services/
│   └── types/
├── index.html
└── package.json
```

## 6. API conventions

- Prefix APIs with `/api/v1`.
- Use plural resource paths, e.g. `/products`, `/stores`, `/orders`.
- Return consistent JSON error structures.
- Validate request and response schemas.
- Use pagination for list endpoints.
- Keep provider-specific payment and shipping logic behind adapters.

## 7. Delivery sequence

1. Product and policy decisions.
2. Frontend route and component foundation.
3. Backend application, database, migrations, and health endpoint.
4. Identity and role-based access.
5. Seller/store and catalog.
6. Cart, checkout, and orders.
7. Admin moderation.
8. Payment and shipping provider adapters.
9. Affiliate and loyalty.
10. Security, test coverage, operational readiness, and deployment approval.

## 8. Deployment gate

No production deployment until:
- The product scope and critical policies are documented.
- Frontend and backend builds pass.
- Database migrations pass from an empty database.
- Authentication and role/ownership tests pass.
- Checkout and order tests pass.
- Secrets and environment variables are reviewed.
- Privacy, terms, refund, and seller policies are ready.
- Backup, monitoring, and incident response responsibilities are defined.
