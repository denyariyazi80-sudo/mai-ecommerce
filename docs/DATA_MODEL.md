# MAI E-Commerce — Initial Data Model

This is a conceptual model for the MVP. It is not yet a migration or a claim that these tables already exist.

## Identity and access
- users: id, email, phone, password_hash, status, created_at
- roles: id, code, name
- user_roles: user_id, role_id
- buyer_profiles: user_id, display_name
- addresses: id, user_id, recipient_name, phone, address fields, is_default

## Seller and store
- seller_applications: id, user_id, legal_name, contact details, status, reviewed_by, reviewed_at
- stores: id, owner_user_id, name, slug, description, status
- store_members: store_id, user_id, permission

## Catalog and inventory
- categories: id, parent_id, name, slug, status
- products: id, store_id, category_id, name, slug, description, status
- product_variants: id, product_id, sku, attributes, price, weight, status
- product_media: id, product_id, object_key, alt_text, sort_order
- inventory: variant_id, available_quantity, reserved_quantity
- inventory_movements: id, variant_id, quantity_delta, reason, reference_id, created_at

## Cart and orders
- carts: id, buyer_user_id, status, updated_at
- cart_items: id, cart_id, variant_id, quantity
- orders: id, order_number, buyer_user_id, status, currency, subtotal, discount_total, shipping_total, grand_total, created_at
- order_items: id, order_id, store_id, product_name_snapshot, sku_snapshot, unit_price, quantity, line_total
- order_status_history: id, order_id, from_status, to_status, actor_user_id, note, created_at

## Payment and fulfillment
- payment_intents: id, order_id, provider, method, amount, status, provider_reference
- payment_events: id, payment_intent_id, event_type, provider_event_id, verified_at
- shipments: id, order_id, provider, service, tracking_number, status
- tracking_events: id, shipment_id, event_code, description, occurred_at

## Affiliate and loyalty (post-MVP)
- affiliate_profiles: user_id, status, referral_code
- affiliate_clicks: id, affiliate_user_id, product_id, clicked_at
- affiliate_attributions: id, affiliate_user_id, order_id, attribution_status
- commission_ledger: id, affiliate_user_id, order_id, amount, status
- loyalty_accounts: user_id, points_balance
- loyalty_ledger: id, user_id, points_delta, reason, reference_id, expires_at
- vouchers: id, code, discount_type, discount_value, starts_at, ends_at, usage_limit, status
- voucher_redemptions: id, voucher_id, user_id, order_id, redeemed_at

## Administration and audit
- moderation_cases: id, target_type, target_id, reason, status, reviewed_by
- audit_events: id, actor_user_id, action, resource_type, resource_id, metadata, created_at

## Data integrity requirements

- Use UUID or equivalent non-guessable identifiers for public-facing resources.
- Store monetary values as integer minor units (e.g. IDR rupiah as integer), never floating point.
- Store a snapshot of product name, SKU, and unit price on order items so historical orders remain accurate.
- Add database constraints for non-negative inventory and valid quantities.
- Use unique constraints for normalized email, store slug, product SKU within its defined scope, order number, and provider event identifiers.
- Keep an append-only ledger for inventory movements, payment events, loyalty points, commissions, and order status changes.
- Define retention, deletion, and export behavior for personal data before launch.
