"""Add account freeze state."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c9630b1a824e"
down_revision: Union[str, Sequence[str], None] = "a47de91c53b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "bank_accounts",
        sa.Column(
            "is_frozen",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("bank_accounts", "is_frozen")
