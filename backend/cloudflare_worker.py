"""Cloudflare Python Workers entrypoint for the RAMEIN FastAPI application.

This is an isolated deployment entrypoint. The existing JavaScript frontend Worker
and its production configuration remain unchanged until the backend adapter,
Hyperdrive binding, and R2 storage have passed integration tests.
"""
from workers import asgi

from app.main import app

# Cloudflare's ASGI adapter hosts the existing FastAPI application.
Default = asgi.entrypoint(app)
