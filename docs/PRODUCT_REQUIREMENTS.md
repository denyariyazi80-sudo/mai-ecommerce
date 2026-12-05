# MAI E-Commerce — Product Requirements

## 1. Product vision

MAI E-Commerce is a buyer-first, multi-seller marketplace and social-commerce platform operated by MAI Solution Hub. It helps Indonesian buyers discover products from multiple independent sellers and gives sellers practical tools to manage their digital storefronts.

The product must create reasons for buyers to return, not only provide a place to complete transactions.

## 2. User roles

### Guest
- Browse the marketplace, categories, product details, and public seller storefronts.
- Search and filter products.
- Register or sign in to transact, save favorites, and participate in rewards.

### Buyer
- Manage profile, contact details, and delivery addresses.
- Maintain a cart and place orders.
- View order status and shipment tracking.
- Save favorite products and stores.
- Earn and redeem points and eligible vouchers.
- Participate in missions and engagement activities.

### Seller
- Apply for seller access and complete profile verification.
- Create and manage a store.
- Create, edit, archive, and manage product inventory.
- Receive and process orders.
- Update fulfillment status and provide shipment information.
- View sales summaries and order history.

### Affiliate creator
- Apply for affiliate access.
- Browse eligible products and generate tracking links.
- View clicks, attributed orders, and commission status.
- See payout eligibility and history.

### Marketplace administrator
- Review seller applications and product listings.
- Manage users, categories, orders, refunds/disputes, campaigns, and platform configuration.
- Review audit events and operational reports.
- Suspend accounts or listings under documented policy.

## 3. Buyer-first experience

The primary navigation should make these destinations easy to reach:
- Home
- Categories
- Search
- Cart
- Account

The home page should prioritize product discovery, clear seller identity, transparent prices, delivery expectations, and trust information.

Engagement features (points, missions, vouchers, and games) must support shopping and retention without misleading users about reward value or making purchases a condition for chance-based rewards.

## 4. MVP scope

### MVP — required
1. Responsive marketplace storefront.
2. Product category and product listing pages.
3. Product detail page with seller information.
4. Guest browsing and account registration/sign-in.
5. Buyer profile and delivery address management.
6. Seller application and seller dashboard.
7. Seller product and inventory management.
8. Cart and checkout flow.
9. Order creation and buyer/seller order views.
10. Admin access and basic moderation.
11. Order status history and basic operational reporting.

### Post-MVP — staged
- Payment gateway integration for QRIS, bank transfer, and supported e-wallets.
- COD eligibility, confirmation, and risk controls.
- Shipping aggregator or carrier integrations and tracking webhooks.
- Affiliate attribution, commission ledger, and payouts.
- Loyalty points, vouchers, missions, and games.
- Native Android/iOS applications after web/PWA validation.

## 5. Business rules to validate before implementation

- Seller onboarding requirements and required business documents.
- Marketplace commission and seller fee policy.
- Refund, cancellation, dispute, and return policy.
- COD eligibility, service areas, order limits, and failed-delivery handling.
- Payment provider, settlement timing, and refund support.
- Shipping provider coverage, rates, and tracking capabilities.
- Affiliate attribution window, commission basis, reversals, and payout threshold.
- Points issuance, expiry, redemption value, and fraud prevention.

Do not hard-code unconfirmed business policies. Store configurable values and document the final decision before enabling the relevant feature.

## 6. Non-functional requirements

- Mobile-first responsive design.
- Role-based access control on every protected API.
- Secure password hashing and session/token handling.
- Input validation and server-side price/stock verification.
- Audit trail for sensitive seller, order, and admin actions.
- Privacy-conscious collection and retention of personal data.
- Accessible labels, keyboard navigation, and readable contrast.
- Automated checks for build, critical business rules, and permissions.

## 7. MVP acceptance criteria

- A guest can discover products and open a product detail page.
- A buyer can register, maintain an address, add available items to cart, and submit an order.
- A seller can manage only their own store, products, inventory, and assigned orders.
- An administrator can review seller applications and moderate listings.
- The server recalculates totals and validates stock; client-supplied totals are never trusted.
- An order records a durable status history.
- Payment and shipping integrations remain disabled until provider contracts, credentials, and test environments are configured.
