"""add transaction payment metadata and webhook idempotency

Revision ID: db682f56b5fb
Revises: a2a19ac78656
Create Date: 2026-12-17 02:11:35.488694

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "db682f56b5fb"
down_revision: Union[str, Sequence[str], None] = "a2a19ac78656"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add transaction payment metadata and webhook idempotency."""

    # 1. Add sender and receiver branch information
    op.add_column(
        "transactions",
        sa.Column("from_branch_id", sa.Integer(), nullable=True),
    )

    op.add_column(
        "transactions",
        sa.Column("to_branch_id", sa.Integer(), nullable=True),
    )

    # 2. Add payment channel
    op.add_column(
        "transactions",
        sa.Column("payment_channel", sa.String(), nullable=True),
    )

    # 3. Add source currency
    # Existing transactions will receive PKR automatically.
    op.add_column(
        "transactions",
        sa.Column(
            "currency",
            sa.String(length=3),
            server_default="PKR",
            nullable=False,
        ),
    )

    # 4. Add international payment fields
    op.add_column(
        "transactions",
        sa.Column(
            "destination_amount",
            sa.Numeric(precision=18, scale=2),
            nullable=True,
        ),
    )

    op.add_column(
        "transactions",
        sa.Column(
            "destination_currency",
            sa.String(length=3),
            nullable=True,
        ),
    )

    op.add_column(
        "transactions",
        sa.Column(
            "exchange_rate",
            sa.Numeric(precision=18, scale=8),
            nullable=True,
        ),
    )

    # 5. Add transfer fee
    op.add_column(
        "transactions",
        sa.Column(
            "fee",
            sa.Numeric(precision=18, scale=2),
            server_default="0",
            nullable=False,
        ),
    )

    # 6. Add payment purpose
    op.add_column(
        "transactions",
        sa.Column(
            "payment_purpose",
            sa.String(length=140),
            nullable=True,
        ),
    )

    # 7. Add external payment reference
    op.add_column(
        "transactions",
        sa.Column(
            "external_reference",
            sa.String(),
            nullable=True,
        ),
    )

    # 8. Add provider identity and event ID
    op.add_column(
        "transactions",
        sa.Column(
            "provider_name",
            sa.String(length=50),
            nullable=True,
        ),
    )

    op.add_column(
        "transactions",
        sa.Column(
            "provider_event_id",
            sa.String(length=150),
            nullable=True,
        ),
    )

    # 9. Increase amount precision
    # This widens the existing Numeric(12, 2) column.
    op.alter_column(
        "transactions",
        "amount",
        existing_type=sa.NUMERIC(precision=12, scale=2),
        type_=sa.Numeric(precision=18, scale=2),
        existing_nullable=False,
    )

    # 10. External reference index
    op.create_index(
        "ix_transactions_external_reference",
        "transactions",
        ["external_reference"],
        unique=False,
    )

    # 11. Prevent duplicate provider events
    op.create_unique_constraint(
        "uq_transaction_provider_event",
        "transactions",
        ["provider_name", "provider_event_id"],
    )

    # 12. Named foreign key for sender branch
    op.create_foreign_key(
        "fk_transactions_from_branch_id_branches",
        "transactions",
        "branches",
        ["from_branch_id"],
        ["id"],
    )

    # 13. Named foreign key for receiver branch
    op.create_foreign_key(
        "fk_transactions_to_branch_id_branches",
        "transactions",
        "branches",
        ["to_branch_id"],
        ["id"],
    )


def downgrade() -> None:
    """Remove transaction payment metadata."""

    # 1. Remove branch foreign keys
    op.drop_constraint(
        "fk_transactions_to_branch_id_branches",
        "transactions",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_transactions_from_branch_id_branches",
        "transactions",
        type_="foreignkey",
    )

    # 2. Remove webhook uniqueness constraint
    op.drop_constraint(
        "uq_transaction_provider_event",
        "transactions",
        type_="unique",
    )

    # 3. Remove external reference index
    op.drop_index(
        "ix_transactions_external_reference",
        table_name="transactions",
    )

    # 4. Restore original amount precision
    op.alter_column(
        "transactions",
        "amount",
        existing_type=sa.Numeric(precision=18, scale=2),
        type_=sa.NUMERIC(precision=12, scale=2),
        existing_nullable=False,
    )

    # 5. Remove added columns
    op.drop_column("transactions", "provider_event_id")
    op.drop_column("transactions", "provider_name")
    op.drop_column("transactions", "external_reference")
    op.drop_column("transactions", "payment_purpose")
    op.drop_column("transactions", "fee")
    op.drop_column("transactions", "exchange_rate")
    op.drop_column("transactions", "destination_currency")
    op.drop_column("transactions", "destination_amount")
    op.drop_column("transactions", "currency")
    op.drop_column("transactions", "payment_channel")
    op.drop_column("transactions", "to_branch_id")
    op.drop_column("transactions", "from_branch_id")
