"""Add compensating transaction links and transaction audit targets."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e87f19c4b302"
down_revision: Union[str, Sequence[str], None] = "b8d5f30a7c12"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_AUDIT_TARGET_CHECK = (
    "(target_user_id IS NOT NULL AND target_account_id IS NULL "
    "AND target_transaction_id IS NULL) "
    "OR (target_user_id IS NULL AND target_account_id IS NOT NULL "
    "AND target_transaction_id IS NULL) "
    "OR (target_user_id IS NULL AND target_account_id IS NULL "
    "AND target_transaction_id IS NOT NULL)"
)


def upgrade() -> None:
    op.add_column(
        "transactions",
        sa.Column("reversal_of_transaction_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_transactions_reversal_original",
        "transactions",
        "transactions",
        ["reversal_of_transaction_id"],
        ["id"],
    )
    op.create_unique_constraint(
        "uq_transactions_single_reversal",
        "transactions",
        ["reversal_of_transaction_id"],
    )
    op.create_check_constraint(
        "ck_transactions_reversal_type",
        "transactions",
        "reversal_of_transaction_id IS NULL "
        "OR transaction_type = 'reversal'",
    )

    op.drop_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        type_="check",
    )
    op.add_column(
        "admin_audit_logs",
        sa.Column("target_transaction_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_admin_audit_target_transaction",
        "admin_audit_logs",
        "transactions",
        ["target_transaction_id"],
        ["id"],
    )
    op.create_check_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        _AUDIT_TARGET_CHECK,
    )


def downgrade() -> None:
    bind = op.get_bind()
    reversal_count = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM transactions "
            "WHERE reversal_of_transaction_id IS NOT NULL"
        )
    ).scalar_one()
    transaction_audit_count = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM admin_audit_logs "
            "WHERE target_transaction_id IS NOT NULL"
        )
    ).scalar_one()
    if reversal_count or transaction_audit_count:
        raise RuntimeError(
            "Cannot downgrade while transaction reversal records exist."
        )

    op.drop_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        type_="check",
    )
    op.drop_constraint(
        "fk_admin_audit_target_transaction",
        "admin_audit_logs",
        type_="foreignkey",
    )
    op.drop_column("admin_audit_logs", "target_transaction_id")
    op.create_check_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        "(target_user_id IS NOT NULL AND target_account_id IS NULL) "
        "OR (target_user_id IS NULL AND target_account_id IS NOT NULL)",
    )

    op.drop_constraint(
        "ck_transactions_reversal_type",
        "transactions",
        type_="check",
    )
    op.drop_constraint(
        "uq_transactions_single_reversal",
        "transactions",
        type_="unique",
    )
    op.drop_constraint(
        "fk_transactions_reversal_original",
        "transactions",
        type_="foreignkey",
    )
    op.drop_column("transactions", "reversal_of_transaction_id")
