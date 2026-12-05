"""${message}"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = ${up_revision!r}
down_revision = ${down_revision!r}
branch_labels = ${branch_labels!r}
depends_on = ${depends_on!r}


def upgrade() -> None:
    ${'pass' if not upgrades else upgrades}


def downgrade() -> None:
    ${'pass' if not downgrades else downgrades}
