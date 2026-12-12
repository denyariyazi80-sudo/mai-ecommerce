"""Merge production B2B RFQ and RAMEIN Academy migration heads."""

revision = "0033_merge_academy_rfq_heads"
down_revision = ("0032_academy_b2b_hub", "0032_b2b_rfq_quotations")
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Schema changes are applied by the two parent revisions.
    pass


def downgrade() -> None:
    # Keep this merge revision schema-neutral.
    pass
