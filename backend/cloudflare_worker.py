"""Cloudflare Python Worker entrypoint for the RAMEIN FastAPI application."""
from workers import WorkerEntrypoint, asgi

from app.main import app


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        # ASGI scope receives the Worker bindings as scope["env"].
        return await asgi.fetch(app, request, self.env)
