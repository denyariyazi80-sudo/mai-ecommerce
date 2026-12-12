# RAMEIN Payment Core, Held Balance & Settlement

## Approved product decisions

- Payment provider: Midtrans.
- Seller proceeds: held in the RAMEIN internal seller ledger until the order is paid and delivery is completed/confirmed.
- Supported checkout choices remain bank transfer, QRIS, e-wallet, and COD.
- Do not break or replace existing cart, checkout, order, refund, reward, affiliate, COD, or seller-wallet routes.

## Current implementation boundary

Midtrans Snap session creation and signed notification verification already exist. The current application records verified payments and seller proceeds in its own database ledger. That internal pending balance is an accounting control; it is **not** proof that the underlying money is held in escrow by Midtrans or in a segregated account.

Before describing the product as escrow, enabling automatic seller payouts, or moving production funds, RAMEIN must obtain a written commercial/technical arrangement with a licensed payment provider that explicitly supports the marketplace fund flow, beneficiary onboarding, delayed settlement/hold, refunds, and seller disbursement. Confirm the applicable Indonesian regulatory and contractual requirements with the provider and qualified counsel. Do not route buyer funds through a personal or ordinary operating account as a workaround.

## Transaction state flow

1. Checkout creates an unpaid order.
2. Midtrans Snap creates a payment session for non-COD methods.
3. The server verifies Midtrans notifications using the server-key signature and checks order number and amount.
4. Only a verified successful payment marks the order paid and creates seller pending proceeds plus marketplace fee ledger entries.
5. Seller processes and ships the order; courier and tracking data are retained.
6. Buyer confirms delivery. Seller proceeds become available only when both the order is paid and the order is completed.
7. Seller requests payout from the existing seller wallet flow. Admin/provider disbursement remains controlled and auditable until a supported provider payout API is configured.
8. Refunds and disputes use the existing refund/case workflow and must reconcile the seller ledger.

COD is a separate collection flow: delivery/courier collection is reconciled first; only verified COD remittance marks the order paid. If delivery was already confirmed, the same paid-and-completed settlement gate applies.

## Safety invariants

- Payment notification signature must be valid.
- Notification amount must equal the immutable order total.
- A payment callback cannot create duplicate seller proceeds.
- Unpaid or incomplete orders cannot release seller proceeds.
- Repeated release calls cannot credit the seller twice.
- Seller pending balance is an internal liability, not cash held by RAMEIN.
- No production payment is enabled merely because environment variables are present; run end-to-end sandbox tests and provider onboarding first.

## Production configuration checklist

- Midtrans merchant account activated and production keys stored only as server secrets.
- QRIS, bank transfer/VA, and selected e-wallet channels activated in the merchant dashboard.
- Notification URL configured to the public API endpoint and tested for signature validation/retries.
- Payment expiry, cancellation, refund, and duplicate-notification cases tested.
- Provider-approved marketplace settlement/hold/payout capability confirmed in writing.
- Seller identity/beneficiary onboarding and payout account verification completed.
- Reconciliation report compares Midtrans transactions, RAMEIN orders, marketplace ledger, refunds, COD remittances, and bank/provider settlement reports.
- Production smoke tests run against the deployed RAMEIN Worker and Neon database without altering existing data.

## This implementation increment

- Seller release is guarded by persisted order state: payment must be paid and delivery completed.
- COD remittance updates and refreshes payment state before creating/releasing accounting entries, avoiding stale ORM state.
- A regression test verifies unpaid completed orders remain held and release is idempotent after payment is verified.


## CI coverage
The `feature/midtrans-held-settlement` branch runs the same backend, frontend, Worker-routing, and deployment-configuration checks as the mainline CI workflow.
