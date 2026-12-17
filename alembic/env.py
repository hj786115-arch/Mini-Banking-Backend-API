import os
import sys

from dotenv import load_dotenv
from logging.config import fileConfig

from sqlalchemy import create_engine, pool
from alembic import context


# ==========================================================
# 1. LOAD ENVIRONMENT
# ==========================================================
load_dotenv()


# ==========================================================
# 2. ADD PROJECT ROOT
# ==========================================================
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ==========================================================
# 3. IMPORT DATABASE BASE
# ==========================================================
from app.db.base import Base


# ==========================================================
# 4. IMPORT ALL MODELS
# ==========================================================
from app.models.tenant import TenantDB
from app.models.branch import BranchDB
from app.models.user import UserDB
from app.models.account import BankAccountDB
from app.models.transaction import TransactionDB
from app.models.otp import OTPDB
from app.models.refresh_token import RefreshTokenDB
from app.models.login_attempt import LoginAttemptDB
from app.models.admin_audit import AdminAuditLogDB
from app.models.email_outbox import EmailOutboxDB


# ==========================================================
# 5. DATABASE URL
# ==========================================================
from app.db.session import DATABASE_URL


config = context.config


if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# ==========================================================
# 6. ALEMBIC METADATA
# ==========================================================
target_metadata = Base.metadata


if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is not configured")


# ==========================================================
# 7. OFFLINE MIGRATIONS
# ==========================================================
def run_migrations_offline() -> None:
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


# ==========================================================
# 8. ONLINE MIGRATIONS
# ==========================================================
def run_migrations_online() -> None:
    connectable = create_engine(
        DATABASE_URL,
        poolclass=pool.NullPool,
        pool_pre_ping=True,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


# ==========================================================
# 9. RUN MIGRATIONS
# ==========================================================
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
