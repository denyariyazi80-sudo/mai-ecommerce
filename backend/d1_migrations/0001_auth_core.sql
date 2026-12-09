-- RAMEIN Cloudflare D1 migration 0001: authentication and seller onboarding.
-- SQLite/D1-compatible. Apply with:
-- npx wrangler d1 execute ramein-db --remote --file=backend/d1_migrations/0001_auth_core.sql
-- This migration is additive and does not modify the existing SQLAlchemy schema.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    birth_date TEXT,
    gender TEXT NOT NULL DEFAULT 'prefer_not_to_say'
        CHECK (gender IN ('male', 'female', 'prefer_not_to_say')),
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'buyer',
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS ix_users_email ON users(email);
CREATE INDEX IF NOT EXISTS ix_users_username ON users(username);

CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    used_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_password_reset_tokens_user_id ON password_reset_tokens(user_id);
CREATE INDEX IF NOT EXISTS ix_password_reset_tokens_token_hash ON password_reset_tokens(token_hash);

CREATE TABLE IF NOT EXISTS seller_applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    business_name TEXT NOT NULL,
    contact_phone TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    store_name TEXT NOT NULL DEFAULT '',
    product_categories TEXT NOT NULL DEFAULT '',
    mall_opt_in INTEGER NOT NULL DEFAULT 0 CHECK (mall_opt_in IN (0, 1)),
    homepage_ads_opt_in INTEGER NOT NULL DEFAULT 0 CHECK (homepage_ads_opt_in IN (0, 1)),
    game_promotion_opt_in INTEGER NOT NULL DEFAULT 0 CHECK (game_promotion_opt_in IN (0, 1)),
    event_interests TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_seller_applications_user_id ON seller_applications(user_id);

CREATE TABLE IF NOT EXISTS seller_legal_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    nib_number TEXT NOT NULL UNIQUE CHECK (length(nib_number) = 13),
    business_entity_type TEXT NOT NULL,
    kbli_code TEXT NOT NULL,
    business_address TEXT NOT NULL,
    legal_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (legal_status IN ('pending_review', 'verified', 'rejected')),
    verification_note TEXT,
    reviewed_by_user_id INTEGER REFERENCES users(id),
    submitted_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_seller_legal_profiles_user_id ON seller_legal_profiles(user_id);

CREATE TABLE IF NOT EXISTS referral_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    code TEXT NOT NULL UNIQUE,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_referral_codes_code ON referral_codes(code);

CREATE TABLE IF NOT EXISTS referral_attributions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    referrer_user_id INTEGER NOT NULL REFERENCES users(id),
    referred_user_id INTEGER NOT NULL UNIQUE REFERENCES users(id),
    referral_code TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (referrer_user_id <> referred_user_id)
);
CREATE INDEX IF NOT EXISTS ix_referral_attributions_referrer_user_id
    ON referral_attributions(referrer_user_id);
CREATE INDEX IF NOT EXISTS ix_referral_attributions_referred_user_id
    ON referral_attributions(referred_user_id);
