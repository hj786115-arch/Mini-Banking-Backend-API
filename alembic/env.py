import os
import sys
from dotenv import load_dotenv
from logging.config import fileConfig
from sqlalchemy import create_engine, pool
from alembic import context

# 1. .env load karo
load_dotenv()

# 2. Root folder ko sys.path mein add karo
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# 3. Apne SAARE models import karo (OTPDB aur TransactionDB bhi!)
from app.db.base import Base
from app.models.user import UserDB
from app.models.account import BankAccountDB
from app.models.tenant import TenantDB
from app.models.transaction import TransactionDB  # <-- Yeh add kiya
from app.models.otp import OTPDB  # <-- Yeh add kiya
from app.db.session import DATABASE_URL

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 4. Tables detect karne ke liye
target_metadata = Base.metadata

if DATABASE_URL is None:
    raise RuntimeError("DATABASE_URL environment variable is not configured")


def run_migrations_offline() -> None:
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    assert DATABASE_URL is not None
    # pool_pre_ping=True add kiya taake Neon ki dead connection fix ho
    connectable = create_engine(
        DATABASE_URL,
        poolclass=pool.NullPool,
        pool_pre_ping=True,  # <-- Yeh add kiya
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
