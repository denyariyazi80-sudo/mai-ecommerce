from workers import Response, WorkerEntrypoint


class Default(WorkerEntrypoint):
    """Isolated smoke-test Worker; it does not serve production RAMEIN traffic."""

    async def fetch(self, request):
        path = request.url.split("?", 1)[0].rstrip("/") or "/"

        if request.method != "GET":
            return Response.json({"detail": "Method not allowed"}, status=405)

        if path == "/health":
            return Response.json({
                "status": "ok",
                "service": "ramein-d1-smoke",
                "runtime": "cloudflare-python-workers",
            })

        if path in ("/ready", "/api/d1-check"):
            try:
                result = await self.env.DB.prepare(
                    "SELECT 1 AS connected"
                ).first()
                connected = bool(result and result.get("connected") == 1)
                if not connected:
                    raise RuntimeError("D1 did not return the expected probe result")
                return Response.json({
                    "status": "ready",
                    "database": "connected",
                    "probe": "SELECT 1",
                })
            except Exception:
                # Do not return binding details, credentials, or raw platform errors.
                return Response.json({
                    "status": "not_ready",
                    "database": "unavailable",
                }, status=503)

        if path == "/api/schema-check":
            try:
                result = await self.env.DB.prepare(
                    "SELECT name FROM sqlite_master "
                    "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                    "ORDER BY name"
                ).all()
                rows = result.results if hasattr(result, "results") else []
                names = [row.get("name") for row in rows]
                return Response.json({
                    "status": "ok",
                    "tables": names,
                    "auth_core_installed": all(
                        name in names for name in (
                            "users",
                            "password_reset_tokens",
                            "seller_applications",
                            "seller_legal_profiles",
                            "referral_codes",
                            "referral_attributions",
                        )
                    ),
                })
            except Exception:
                return Response.json({
                    "status": "not_ready",
                    "database": "unavailable",
                }, status=503)

        return Response.json({"detail": "Not found"}, status=404)
