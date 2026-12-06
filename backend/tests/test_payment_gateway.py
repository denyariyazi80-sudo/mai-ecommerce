import hashlib

from app.api.payment_gateway import _verify_notification
from app.core.config import settings


def test_midtrans_notification_signature_is_verified(monkeypatch):
    server_key = "sandbox-secret"
    monkeypatch.setattr(settings, "midtrans_server_key", server_key)
    payload = {
        "order_id": "MAI-ORDER123",
        "status_code": "200",
        "gross_amount": "125000.00",
    }
    payload["signature_key"] = hashlib.sha512(
        f"{payload['order_id']}{payload['status_code']}{payload['gross_amount']}{server_key}".encode()
    ).hexdigest()
    assert _verify_notification(payload) is True


def test_midtrans_notification_rejects_tampered_amount(monkeypatch):
    server_key = "sandbox-secret"
    monkeypatch.setattr(settings, "midtrans_server_key", server_key)
    payload = {
        "order_id": "MAI-ORDER123",
        "status_code": "200",
        "gross_amount": "125000.00",
    }
    payload["signature_key"] = hashlib.sha512(
        f"{payload['order_id']}{payload['status_code']}{payload['gross_amount']}{server_key}".encode()
    ).hexdigest()
    payload["gross_amount"] = "1.00"
    assert _verify_notification(payload) is False


def test_midtrans_notification_rejects_missing_server_key(monkeypatch):
    monkeypatch.setattr(settings, "midtrans_server_key", None)
    assert _verify_notification({"order_id": "x"}) is False
