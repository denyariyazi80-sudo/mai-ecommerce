import sqlite3
from pathlib import Path

import pytest


MIGRATION = Path(__file__).resolve().parents[1] / "d1_migrations" / "0001_auth_core.sql"


@pytest.fixture()
def d1_schema():
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(MIGRATION.read_text(encoding="utf-8"))
    yield connection
    connection.close()


def test_auth_core_tables_exist(d1_schema):
    names = {
        row[0]
        for row in d1_schema.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    assert {
        "users",
        "password_reset_tokens",
        "seller_applications",
        "seller_legal_profiles",
        "referral_codes",
        "referral_attributions",
    }.issubset(names)


def test_user_email_and_username_are_unique_case_insensitively(d1_schema):
    d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("buyer@example.test", "buyer_one", "Buyer One", "hash"),
    )
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
            ("BUYER@example.test", "buyer_two", "Buyer Two", "hash"),
        )
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
            ("other@example.test", "BUYER_ONE", "Buyer Two", "hash"),
        )


def test_seller_legal_profile_requires_valid_nib_length(d1_schema):
    cursor = d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("seller@example.test", "seller_one", "Seller One", "hash"),
    )
    user_id = cursor.lastrowid
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            """INSERT INTO seller_legal_profiles
               (user_id, nib_number, business_entity_type, kbli_code, business_address)
               VALUES (?, ?, ?, ?, ?)""",
            (user_id, "123", "perorangan", "12345", "Alamat usaha yang valid"),
        )


def test_referral_attribution_prevents_self_referral(d1_schema):
    cursor = d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("same@example.test", "same_user", "Same User", "hash"),
    )
    user_id = cursor.lastrowid
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            """INSERT INTO referral_attributions
               (referrer_user_id, referred_user_id, referral_code)
               VALUES (?, ?, ?)""",
            (user_id, user_id, "MAI1234567890"),
        )


def test_user_delete_cascades_auth_records(d1_schema):
    cursor = d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("buyer@example.test", "buyer_one", "Buyer One", "hash"),
    )
    user_id = cursor.lastrowid
    d1_schema.execute(
        "INSERT INTO password_reset_tokens(user_id, token_hash, expires_at) VALUES (?, ?, ?)",
        (user_id, "a" * 64, "2030-01-01T00:00:00Z"),
    )
    d1_schema.execute("DELETE FROM users WHERE id = ?", (user_id,))
    count = d1_schema.execute(
        "SELECT COUNT(*) FROM password_reset_tokens WHERE user_id = ?", (user_id,)
    ).fetchone()[0]
    assert count == 0
