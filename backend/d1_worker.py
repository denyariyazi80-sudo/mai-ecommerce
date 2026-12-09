"""Cloudflare Python Worker entrypoint for the isolated D1 staging API."""
from workers.asgi import entrypoint

from app.d1_main import app

on_fetch = entrypoint(app)
