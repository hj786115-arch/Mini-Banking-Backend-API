"""add purpose to otp

Revision ID: 81d485af1ece
Revises: db79eac288d8
Create Date: 2026-12-16 03:32:17.772276

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "81d485af1ece"
down_revision: Union[str, Sequence[str], None] = "db79eac288d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
