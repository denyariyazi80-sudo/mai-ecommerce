# MAI E-Commerce — Seller Fee & Payout Policy

Status: product decision / implementation specification  
Last updated: 2026-12-06

## Seller pricing principles

- Seller account registration: free.
- Product listing: free.
- Mandatory monthly subscription: none.
- Proposed marketplace transaction fee: 1% of eligible completed merchandise value.
- Minimum seller withdrawal: IDR 25,000.
- Withdrawal requests may be submitted any time when the seller has sufficient available balance.
- MAI's own withdrawal fee target: IDR 0. Any fee imposed by a bank or licensed payment partner must be disclosed before the seller confirms a payout request.

The 1% fee is a configurable product decision, not a hard-coded assumption. It must be calculated from a clearly defined fee basis, disclosed to sellers before checkout/order acceptance, and reflected in the seller ledger. Taxes, payment processing costs, shipping, discounts, refunds, and optional advertising must be itemized separately.

## Funds flow and safeguarding

MAI must not treat its ordinary operating account as a seller-funds holding account by default. Customer payment funds and seller entitlements must be handled under an approved arrangement with a bank or licensed payment service provider (PJP), with the required separation from MAI operating funds.

The MAI application may maintain an accounting sub-ledger showing:
- pending seller entitlement;
- available seller entitlement;
- marketplace fee;
- refund/reversal;
- payout request and payout result.

The accounting ledger is not a bank account, deposit, e-money balance, or independent escrow facility. Actual funds custody, settlement, and disbursement depend on the bank/PJP agreement and applicable licensing requirements.

## Seller payout rules

1. Seller may request payout any time.
2. Minimum payout amount: IDR 25,000.
3. Only available balance may be withdrawn; pending order proceeds are not withdrawable.
4. Seller authorizes a request using a withdrawal PIN plus step-up verification where required.
5. Payout requests use idempotency keys and unique provider references.
6. A successful payout debits the seller available ledger exactly once.
7. A failed/reversed payout restores the amount exactly once.
8. Bank account changes require additional verification and an audit trail.
9. Every balance mutation is immutable and traceable; corrections use compensating ledger entries, never silent edits.

## Release gates before real-money payout

- Select and contract a bank/PJP partner that supports the marketplace settlement and disbursement model.
- Confirm the legal structure, merchant-of-record/marketplace role, settlement account arrangement, fund segregation, refund and dispute flow.
- Implement encrypted bank account storage, PIN hashing, rate limiting, OTP/step-up verification, payout idempotency, webhook signature verification, reconciliation, and immutable audit logs.
- Complete sandbox tests and financial reconciliation tests.
- Obtain legal/compliance review before accepting or holding customer funds.

## Current implementation boundary

The current codebase has seller legal profile review, encrypted seller payout bank account storage, a seller wallet balance/ledger, and idempotent payout request APIs. Wallet balances start at zero because payment capture and settlement are not integrated. Admin approval changes a request to `approved_pending_provider`; it does not initiate or confirm a bank transfer. Withdrawal PIN, OTP/step-up verification, payment provider credit events, actual disbursement, webhook signature verification, and reconciliation remain unimplemented. No real money must be accepted or disbursed through these placeholder features.
