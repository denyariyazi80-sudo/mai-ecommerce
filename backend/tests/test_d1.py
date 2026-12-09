import asyncio
from types import SimpleNamespace

from app.d1 import D1Database, get_d1


class FakeStatement:
    def __init__(self, sql, params=()):
        self.sql = sql
        self.params = params

    def bind(self, *params):
        return FakeStatement(self.sql, params)

    async def all(self):
        return {"success": True, "results": [{"id": 7, "email": "buyer@example.test"}], "meta": {}}

    async def first(self, column=None):
        return {"id": 7} if column else {"id": 7, "email": "buyer@example.test"}

    async def run(self):
        return {"success": True, "results": [], "meta": {"changes": 1, "last_row_id": 7}}


class FakeBinding:
    def prepare(self, sql):
        return FakeStatement(sql)

    async def batch(self, statements):
        return [
            {"success": True, "results": [], "meta": {"changes": 1}},
            {"success": True, "results": [], "meta": {"changes": 1}},
        ]


def test_d1_all_and_parameters():
    db = D1Database(FakeBinding())
    rows = asyncio.run(db.all("SELECT id, email FROM users WHERE id = ?", (7,)))
    assert rows == [{"id": 7, "email": "buyer@example.test"}]


def test_d1_first_and_run():
    db = D1Database(FakeBinding())
    assert asyncio.run(db.first("SELECT id FROM users WHERE id = ?", (7,))) == {"id": 7, "email": "buyer@example.test"}
    result = asyncio.run(db.run("UPDATE users SET status = ? WHERE id = ?", ("active", 7)))
    assert result.success is True
    assert result.meta["last_row_id"] == 7


def test_d1_batch():
    db = D1Database(FakeBinding())
    results = asyncio.run(db.batch([
        ("INSERT INTO users(email) VALUES (?)", ("a@example.test",)),
        ("INSERT INTO users(email) VALUES (?)", ("b@example.test",)),
    ]))
    assert len(results) == 2
    assert all(item.success for item in results)


def test_get_d1_requires_worker_binding():
    request = SimpleNamespace(scope={"env": SimpleNamespace(DB=FakeBinding())})
    assert isinstance(asyncio.run(get_d1(request)), D1Database)
