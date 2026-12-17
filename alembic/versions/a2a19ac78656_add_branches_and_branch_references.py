"""add branches and branch references

Revision ID: a2a19ac78656
Revises: 52beb12b2240
Create Date: 2026-12-17 01:20:30.663975

"""

from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a2a19ac78656"
down_revision: Union[str, Sequence[str], None] = "52beb12b2240"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create branches and assign existing records."""

    # 1. Create branches table
    op.create_table(
        "branches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("city", sa.String(), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_branches_tenant_id_tenants",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "code",
            name="uq_branches_tenant_code",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "name",
            name="uq_branches_tenant_name",
        ),
    )

    op.create_index(
        "ix_branches_id",
        "branches",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_branches_tenant_id",
        "branches",
        ["tenant_id"],
        unique=False,
    )

    # 2. Add nullable branch_id to bank_accounts
    op.add_column(
        "bank_accounts",
        sa.Column("branch_id", sa.Integer(), nullable=True),
    )

    op.create_index(
        "ix_bank_accounts_branch_id",
        "bank_accounts",
        ["branch_id"],
        unique=False,
    )

    op.create_foreign_key(
        "fk_bank_accounts_branch_id_branches",
        "bank_accounts",
        "branches",
        ["branch_id"],
        ["id"],
    )

    # 3. Add nullable branch_id to users
    op.add_column(
        "users",
        sa.Column("branch_id", sa.Integer(), nullable=True),
    )

    op.create_index(
        "ix_users_branch_id",
        "users",
        ["branch_id"],
        unique=False,
    )

    op.create_foreign_key(
        "fk_users_branch_id_branches",
        "users",
        "branches",
        ["branch_id"],
        ["id"],
    )

    # 4. Get database connection
    bind = op.get_bind()
    tenant_id = 1

    # 5. Work identically in online and offline migration generation.
    # Offline SQL cannot receive data from scalar_one_or_none().
    tenant_exists: int | None
    if context.is_offline_mode():
        tenant_exists = tenant_id
    else:
        tenant_result = bind.execute(
            sa.text(
                "SELECT id FROM tenants WHERE id = :tenant_id"
            ),
            {"tenant_id": tenant_id},
        )
        tenant_exists = tenant_result.scalar_one_or_none()

    if tenant_exists is not None:
        op.execute(
            sa.text(
                """
                INSERT INTO branches (name, code, city, tenant_id)
                VALUES ('Main Branch', 'MB-01', 'Islamabad', :tenant_id)
                ON CONFLICT (tenant_id, code) DO NOTHING
                """
            ).bindparams(tenant_id=tenant_id)
        )
        op.execute(
            sa.text(
                """
                INSERT INTO branches (name, code, city, tenant_id)
                VALUES ('Lahore Branch', 'LHR-01', 'Lahore', :tenant_id)
                ON CONFLICT (tenant_id, code) DO NOTHING
                """
            ).bindparams(tenant_id=tenant_id)
        )
        op.execute(
            sa.text(
                """
                INSERT INTO branches (name, code, city, tenant_id)
                VALUES ('Karachi Branch', 'KHI-01', 'Karachi', :tenant_id)
                ON CONFLICT (tenant_id, code) DO NOTHING
                """
            ).bindparams(tenant_id=tenant_id)
        )

        op.execute(
            sa.text(
                """
                UPDATE users
                SET branch_id = (
                    SELECT id FROM branches
                    WHERE tenant_id = :tenant_id AND code = 'MB-01'
                )
                WHERE tenant_id = :tenant_id
                """
            ).bindparams(tenant_id=tenant_id)
        )
        op.execute(
            sa.text(
                """
                UPDATE bank_accounts
                SET branch_id = (
                    SELECT id FROM branches
                    WHERE tenant_id = :tenant_id AND code = 'MB-01'
                )
                WHERE tenant_id = :tenant_id
                """
            ).bindparams(tenant_id=tenant_id)
        )
        op.execute(
            sa.text(
                "UPDATE tenants SET name = 'ORVIAN BANK' "
                "WHERE id = :tenant_id"
            ).bindparams(tenant_id=tenant_id)
        )


def downgrade() -> None:
    """Remove branch references and restore original tenant name."""

    # Restore original tenant name
    bind = op.get_bind()

    bind.execute(
        sa.text(
            """
            UPDATE tenants
            SET name = :name
            WHERE id = :tenant_id
            """
        ),
        {
            "name": "Main Branch",
            "tenant_id": 1,
        },
    )

    # Remove users branch reference
    op.drop_constraint(
        "fk_users_branch_id_branches",
        "users",
        type_="foreignkey",
    )

    op.drop_index(
        "ix_users_branch_id",
        table_name="users",
    )

    op.drop_column(
        "users",
        "branch_id",
    )

    # Remove accounts branch reference
    op.drop_constraint(
        "fk_bank_accounts_branch_id_branches",
        "bank_accounts",
        type_="foreignkey",
    )

    op.drop_index(
        "ix_bank_accounts_branch_id",
        table_name="bank_accounts",
    )

    op.drop_column(
        "bank_accounts",
        "branch_id",
    )

    # Remove branches table
    op.drop_index(
        "ix_branches_tenant_id",
        table_name="branches",
    )

    op.drop_index(
        "ix_branches_id",
        table_name="branches",
    )

    op.drop_table("branches")
