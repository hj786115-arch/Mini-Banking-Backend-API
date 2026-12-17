"""add tenant table

Revision ID: a85759ee561d
Revises: e3df196282b1
Create Date: 2026-12-14 14:35:39.909624

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a85759ee561d'
down_revision: Union[str, Sequence[str], None] = 'e3df196282b1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Retained as a no-op; this revision must not drop unrelated user data."""
    pass


def downgrade() -> None:
    """No schema change was made by this revision."""
    pass
