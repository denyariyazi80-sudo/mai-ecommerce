"""Cloudflare Python Worker entrypoint for the RAMEIN FastAPI application.

The documented ASGI adapter exposes Worker bindings on the FastAPI request scope.
"""
from workers import asgi

from app.main import app

Default = asgi.entrypoint(app)
