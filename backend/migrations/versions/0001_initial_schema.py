"""Initial MAI E-Commerce schema baseline.

This baseline creates the current ORM schema for a fresh database. Future
schema changes should use explicit Alembic operations in new revisions.
"""
from alembic import op

from app.db import Base
from app import models  # noqa: F401

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, checkfirst=True)
