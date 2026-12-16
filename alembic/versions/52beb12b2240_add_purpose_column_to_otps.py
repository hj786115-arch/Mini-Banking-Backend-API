"""add purpose column to otps

Revision ID: 52beb12b2240
Revises: 81d485af1ece
Create Date: 2026-12-16 04:01:48.840218

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "52beb12b2240"
down_revision: Union[str, Sequence[str], None] = "81d485af1ece"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add purpose column to OTP table."""

    op.add_column(
        "otps",
        sa.Column(
            "purpose",
            sa.String(length=30),
            nullable=False,
            server_default="signup",
        ),
    )

    op.alter_column(
        "otps",
        "purpose",
        server_default=None,
    )


def downgrade() -> None:
    """Remove purpose column from OTP table."""

    op.drop_column("otps", "purpose")
