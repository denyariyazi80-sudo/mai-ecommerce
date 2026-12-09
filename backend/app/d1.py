"""Small, testable wrapper around the Cloudflare D1 Worker binding.

This module deliberately does not emulate SQLAlchemy. D1 is an async Worker
binding; API handlers must be async and use parameterized SQL explicitly.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from fastapi import HTTPException, Request


def _plain(value: Any) -> Any:
    """Convert Pyodide/JS proxy values to ordinary Python values when possible."""
    if value is None:
        return None
    converter = getattr(value, "to_py", None)
    if callable(converter):
        return _plain(converter())
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


@dataclass(frozen=True)
class D1Execution:
    success: bool
    results: list[dict[str, Any]]
    meta: dict[str, Any]


class D1Database:
    """Async facade over Cloudflare's self.env.DB binding."""

    def __init__(self, binding: Any):
        if binding is None:
            raise RuntimeError("Cloudflare D1 binding DB is not configured")
        self._binding = binding

    def _statement(self, sql: str, params: Sequence[Any] = ()) -> Any:
        if not isinstance(sql, str) or not sql.strip():
            raise ValueError("SQL statement must be a non-empty string")
        statement = self._binding.prepare(sql)
        if params:
            statement = statement.bind(*params)
        return statement

    async def all(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        result = await self._statement(sql, params).all()
        payload = _plain(result)
        if isinstance(payload, Mapping):
            rows = payload.get("results") or []
        else:
            rows = getattr(result, "results", [])
            rows = _plain(rows)
        return [dict(row) for row in (rows or [])]

    async def first(
        self, sql: str, params: Sequence[Any] = (), column: str | None = None
    ) -> dict[str, Any] | None:
        statement = self._statement(sql, params)
        row = await statement.first(column) if column else await statement.first()
        payload = _plain(row)
        return dict(payload) if isinstance(payload, Mapping) else None

    async def run(self, sql: str, params: Sequence[Any] = ()) -> D1Execution:
        result = await self._statement(sql, params).run()
        payload = _plain(result)
        if not isinstance(payload, Mapping):
            raise RuntimeError("Unexpected response from Cloudflare D1")
        return D1Execution(
            success=bool(payload.get("success", False)),
            results=[dict(row) for row in (payload.get("results") or [])],
            meta=dict(payload.get("meta") or {}),
        )

    async def batch(
        self, statements: Iterable[tuple[str, Sequence[Any]]]
    ) -> list[D1Execution]:
        prepared = [self._statement(sql, params) for sql, params in statements]
        if not prepared:
            return []
        results = await self._binding.batch(prepared)
        payload = _plain(results)
        executions: list[D1Execution] = []
        for item in payload:
            executions.append(
                D1Execution(
                    success=bool(item.get("success", False)),
                    results=[dict(row) for row in (item.get("results") or [])],
                    meta=dict(item.get("meta") or {}),
                )
            )
        return executions


async def get_d1(request: Request) -> D1Database:
    """FastAPI dependency for routes explicitly migrated to D1."""
    env = request.scope.get("env")
    binding = getattr(env, "DB", None) if env is not None else None
    if binding is None:
        raise HTTPException(
            status_code=503,
            detail="Database D1 belum dikonfigurasi pada Worker ini",
        )
    return D1Database(binding)
