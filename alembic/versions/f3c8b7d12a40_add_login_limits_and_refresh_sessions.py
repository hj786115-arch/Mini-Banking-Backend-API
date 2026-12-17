"""Add persistent login limits and refresh-session identifiers."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f3c8b7d12a40"
down_revision: Union[str, Sequence[str], None] = "d4a0f7c29e31"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "refresh_tokens",
        sa.Column("session_id", sa.String(length=36), nullable=True),
    )
    op.create_index(
        "ix_refresh_tokens_session_id",
        "refresh_tokens",
        ["session_id"],
        unique=False,
    )

    # Tokens issued before session binding cannot be revoked individually.
    op.execute(
        sa.text(
            "UPDATE refresh_tokens SET is_revoked = true "
            "WHERE is_revoked = false"
        )
    )

    op.create_table(
        "login_attempts",
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "failed_attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "window_started_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "locked_until",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("key_hash"),
    )
    op.create_index(
        "ix_login_attempts_updated_at",
        "login_attempts",
        ["updated_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_login_attempts_updated_at",
        table_name="login_attempts",
    )
    op.drop_table("login_attempts")
    op.drop_index(
        "ix_refresh_tokens_session_id",
        table_name="refresh_tokens",
    )
    op.drop_column("refresh_tokens", "session_id")
