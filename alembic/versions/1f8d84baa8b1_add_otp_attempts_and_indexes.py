"""add otp attempts and indexes

Revision ID: 1f8d84baa8b1
Revises: c4a7d2e91f60
Create Date: 2026-12-17 04:23:50.534403

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "1f8d84baa8b1"
down_revision: Union[str, Sequence[str], None] = "c4a7d2e91f60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # Backfill existing rows before tightening their nullability.
    op.execute(
        sa.text(
            "UPDATE otps SET is_used = false WHERE is_used IS NULL"
        )
    )
    op.execute(
        sa.text(
            "UPDATE otps SET created_at = CURRENT_TIMESTAMP "
            "WHERE created_at IS NULL"
        )
    )

    # Add OTP failed-attempt counter.
    op.add_column(
        "otps",
        sa.Column(
            "attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )

    # Enforce NOT NULL after confirming existing data.
    op.alter_column(
        "otps",
        "is_used",
        existing_type=sa.BOOLEAN(),
        nullable=False,
    )

    op.alter_column(
        "otps",
        "created_at",
        existing_type=postgresql.TIMESTAMP(timezone=True),
        nullable=False,
    )

    # Composite index also supports lookups by user_id.
    op.create_index(
        "ix_otps_user_purpose_used_created",
        "otps",
        ["user_id", "purpose", "is_used", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index(
        "ix_otps_user_purpose_used_created",
        table_name="otps",
    )

    op.alter_column(
        "otps",
        "created_at",
        existing_type=postgresql.TIMESTAMP(timezone=True),
        nullable=True,
    )

    op.alter_column(
        "otps",
        "is_used",
        existing_type=sa.BOOLEAN(),
        nullable=True,
    )

    op.drop_column("otps", "attempts")
