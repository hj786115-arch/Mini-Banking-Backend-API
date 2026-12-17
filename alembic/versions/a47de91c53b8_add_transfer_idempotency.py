"""Add user-scoped idempotency keys to internal transfers."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a47de91c53b8"
down_revision: Union[str, Sequence[str], None] = "f3c8b7d12a40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "transactions",
        sa.Column("initiated_by_user_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "transactions",
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
    )
    op.create_foreign_key(
        "fk_transactions_initiated_by_user_id_users",
        "transactions",
        "users",
        ["initiated_by_user_id"],
        ["id"],
    )
    op.create_unique_constraint(
        "uq_transactions_transfer_idempotency",
        "transactions",
        ["tenant_id", "initiated_by_user_id", "idempotency_key"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_transactions_transfer_idempotency",
        "transactions",
        type_="unique",
    )
    op.drop_constraint(
        "fk_transactions_initiated_by_user_id_users",
        "transactions",
        type_="foreignkey",
    )
    op.drop_column("transactions", "idempotency_key")
    op.drop_column("transactions", "initiated_by_user_id")
