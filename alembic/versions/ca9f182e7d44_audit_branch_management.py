"""Add branch targets to admin audit records."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ca9f182e7d44"
down_revision: Union[str, Sequence[str], None] = "e87f19c4b302"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_AUDIT_TARGET_CHECK = (
    "(target_user_id IS NOT NULL AND target_account_id IS NULL "
    "AND target_transaction_id IS NULL AND target_branch_id IS NULL) "
    "OR (target_user_id IS NULL AND target_account_id IS NOT NULL "
    "AND target_transaction_id IS NULL AND target_branch_id IS NULL) "
    "OR (target_user_id IS NULL AND target_account_id IS NULL "
    "AND target_transaction_id IS NOT NULL AND target_branch_id IS NULL) "
    "OR (target_user_id IS NULL AND target_account_id IS NULL "
    "AND target_transaction_id IS NULL AND target_branch_id IS NOT NULL)"
)


def upgrade() -> None:
    op.drop_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        type_="check",
    )
    op.add_column(
        "admin_audit_logs",
        sa.Column("target_branch_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_admin_audit_target_branch",
        "admin_audit_logs",
        "branches",
        ["target_branch_id"],
        ["id"],
    )
    op.create_check_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        _AUDIT_TARGET_CHECK,
    )


def downgrade() -> None:
    bind = op.get_bind()
    branch_audit_count = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM admin_audit_logs "
            "WHERE target_branch_id IS NOT NULL"
        )
    ).scalar_one()
    if branch_audit_count:
        raise RuntimeError(
            "Cannot downgrade while branch audit records exist."
        )

    op.drop_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        type_="check",
    )
    op.drop_constraint(
        "fk_admin_audit_target_branch",
        "admin_audit_logs",
        type_="foreignkey",
    )
    op.drop_column("admin_audit_logs", "target_branch_id")
    op.create_check_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        "(target_user_id IS NOT NULL AND target_account_id IS NULL "
        "AND target_transaction_id IS NULL) "
        "OR (target_user_id IS NULL AND target_account_id IS NOT NULL "
        "AND target_transaction_id IS NULL) "
        "OR (target_user_id IS NULL AND target_account_id IS NULL "
        "AND target_transaction_id IS NOT NULL)",
    )
