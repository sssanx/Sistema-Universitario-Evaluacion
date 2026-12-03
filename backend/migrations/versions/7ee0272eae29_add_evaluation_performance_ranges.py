"""add evaluation performance ranges"""

from alembic import op
import sqlalchemy as sa


revision = "7ee0272eae29"
down_revision = "e19736e50c1b"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "evaluation_periods",
        sa.Column(
            "performance_ranges",
            sa.Text(),
            nullable=True,
        ),
    )


def downgrade():
    op.drop_column(
        "evaluation_periods",
        "performance_ranges",
    )