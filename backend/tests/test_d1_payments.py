import asyncio
import json

from starlette.requests import Request

from app.d1 import D1Execution
from app.api import d1_payments


class AlreadyPaidDB:
    def __init__(self):
        self.run_calls = []

    async def first(self, sql, params=(), column=None):
        if "FROM orders WHERE order_number" in sql or "FROM orders WHERE id" in sql:
            return {
                "id": 7,
                "order_number": "RAMEIN-TEST123456",
                "user_id": 2,
                "status": "pending",
                "payment_status": "paid",
                "payment_method": "qris",
                "total_amount_idr": 50000,
            }
        raise AssertionError(f"Unexpected query: {sql}")

    async def run(self, sql, params=()):
        self.run_calls.append((sql, params))
        return D1Execution(success=True, results=[], meta={"changes": 0})


def test_duplicate_paid_midtrans_callback_retries_accounting(monkeypatch):
    db = AlreadyPaidDB()
    accounting_calls = []

    async def record_accounting(database, order):
        accounting_calls.append((database, order["id"]))

    monkeypatch.setattr(d1_payments, "_verify_notification", lambda payload: True)
    monkeypatch.setattr(d1_payments, "record_verified_order_payment", record_accounting)

    body = json.dumps({
        "order_id": "RAMEIN-TEST123456",
        "status_code": "200",
        "gross_amount": "50000.00",
        "signature_key": "verified-by-test",
        "transaction_status": "settlement",
    }).encode()

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    request = Request({
        "type": "http",
        "method": "POST",
        "path": "/payments/midtrans/notification",
        "headers": [(b"content-type", b"application/json")],
        "query_string": b"",
        "server": ("testserver", 80),
        "client": ("testclient", 123),
        "scheme": "http",
    }, receive)

    result = asyncio.run(d1_payments.midtrans_notification(request, db))

    assert result == {"status": "paid"}
    assert accounting_calls == [(db, 7)]
    assert len(db.run_calls) == 2
