# RAMEIN Account Registration and Seller Onboarding

## Account types
- Buyer: registers for shopping. No NIB, KBLI, legal entity type, or business address is requested.
- Seller applicant: provides personal account details plus store and business legal details. The initial account remains a buyer-role account while the application is pending. Admin can grant seller role only after seller legal profile review is marked verified.

## Personal registration fields
- Full name
- Email address
- Mobile / WhatsApp number
- Date of birth
- Gender selection, including “prefer not to say”
- Password

Date of birth and gender are personal data. Explain their purpose in the privacy notice, restrict staff access, retain only as long as necessary, and provide a correction/deletion process. Do not use gender for seller eligibility or discriminatory ranking. Phone verification is not yet implemented; do not display the phone as verified until an OTP flow is added.

## Seller-only fields
- Business/legal name
- Public store name
- Product categories
- NIB (13 digits), business entity type, KBLI code, business address
- Optional interest in RAMEIN Mall curated-store program
- Optional interest in homepage product advertising
- Optional interest in game/mission product promotion
- Optional interest in activities: bazaar, flash sale/campaign, live shopping, seasonal campaigns

Buyers are not asked for NIB. Seller applications are held pending until the admin manually reviews the NIB/legal profile through the established review process. Registration data is not an automatic government verification.

## Promotion and program preferences
The seller checkboxes record interest only. They are not an ad purchase, payment authorization, guaranteed placement, or automatic enrollment. Any paid promotion must later disclose pricing, schedule, eligibility, placement, targeting, performance reporting, cancellation and refund terms before the seller confirms.

“RAMEIN Mall” is a proposed curated seller program inspired by marketplace mall concepts, but it is RAMEIN's own program name and criteria must be published before launch.

## Current implementation boundaries
- Buyer and seller applicant registration are available in the frontend/API source.
- Seller NIB/legal profile is stored for manual review.
- Seller promotion preferences are stored with the seller application and shown to admin reviewers.
- OTP, email verification, paid ad booking, ad billing, homepage ad delivery, game ad placement, RAMEIN Mall curation workflow and event registration are not implemented by these preferences alone.


## Seller Center program preferences

Approved sellers can update their interest in RAMEIN Mall, homepage ads, game/mission promotions and event activities through `PUT /api/v1/seller/program-preferences`. Only accounts with the approved seller role can change these settings. The seller dashboard loads the current saved preferences and allows updates.

This endpoint stores program interest only. It does not reserve ad inventory, charge the seller, enroll them automatically, or publish product ads.
