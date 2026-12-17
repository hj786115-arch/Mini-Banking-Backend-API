"""Extend admin audit logs to include account freeze actions."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b8d5f30a7c12"
down_revision: Union[str, Sequence[str], None] = "c9630b1a824e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "admin_audit_logs",
        "target_user_id",
        existing_type=sa.Integer(),
        nullable=True,
    )
    op.alter_column(
        "admin_audit_logs",
        "old_role",
        existing_type=sa.String(length=20),
        nullable=True,
    )
    op.alter_column(
        "admin_audit_logs",
        "new_role",
        existing_type=sa.String(length=20),
        nullable=True,
    )
    op.add_column(
        "admin_audit_logs",
        sa.Column("target_account_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "admin_audit_logs",
        sa.Column("old_is_frozen", sa.Boolean(), nullable=True),
    )
    op.add_column(
        "admin_audit_logs",
        sa.Column("new_is_frozen", sa.Boolean(), nullable=True),
    )
    op.create_foreign_key(
        "fk_admin_audit_target_account",
        "admin_audit_logs",
        "bank_accounts",
        ["target_account_id"],
        ["id"],
    )
    op.create_check_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        "(target_user_id IS NOT NULL AND target_account_id IS NULL) "
        "OR (target_user_id IS NULL AND target_account_id IS NOT NULL)",
    )


def downgrade() -> None:
    bind = op.get_bind()
    account_audit_count = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM admin_audit_logs "
            "WHERE target_account_id IS NOT NULL"
        )
    ).scalar_one()
    if account_audit_count:
        raise RuntimeError(
            "Cannot downgrade while account audit records exist."
        )

    op.drop_constraint(
        "ck_admin_audit_exactly_one_target",
        "admin_audit_logs",
        type_="check",
    )
    op.drop_constraint(
        "fk_admin_audit_target_account",
        "admin_audit_logs",
        type_="foreignkey",
    )
    op.drop_column("admin_audit_logs", "new_is_frozen")
    op.drop_column("admin_audit_logs", "old_is_frozen")
    op.drop_column("admin_audit_logs", "target_account_id")
    op.alter_column(
        "admin_audit_logs",
        "target_user_id",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.alter_column(
        "admin_audit_logs",
        "old_role",
        existing_type=sa.String(length=20),
        nullable=False,
    )
    op.alter_column(
        "admin_audit_logs",
        "new_role",
        existing_type=sa.String(length=20),
        nullable=False,
    )
