"""Read-only preflight for rehearsing migrations on a staging database."""

import os
import sys

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.exc import SQLAlchemyError


SOURCE_REVISION = "1f8d84baa8b1"
TARGET_REVISION = "f6e3a91b42cd"
REQUIRED_TABLES = {
    "alembic_version",
    "otps",
    "users",
    "refresh_tokens",
    "transactions",
    "bank_accounts",
    "admin_audit_logs",
}
PENDING_TABLES = {
    "login_attempts",
    "email_outbox",
}
NEW_COLUMNS = {
    ("refresh_tokens", "session_id"),
    ("transactions", "idempotency_key"),
    ("transactions", "initiated_by_user_id"),
    ("bank_accounts", "is_frozen"),
    ("admin_audit_logs", "target_account_id"),
    ("admin_audit_logs", "old_is_frozen"),
    ("admin_audit_logs", "new_is_frozen"),
    ("admin_audit_logs", "target_transaction_id"),
    ("admin_audit_logs", "target_branch_id"),
    ("transactions", "reversal_of_transaction_id"),
}
REQUIRED_CONFIRMATIONS = {
    "STAGING_BACKUP_VERIFIED": "a recent staging backup is available",
    "STAGING_TARGET_CONFIRMED": "the database target is an isolated staging clone",
}


def _enabled(name: str) -> bool:
    return os.getenv(name, "").strip().lower() == "true"


def _columns(connection: Connection) -> set[tuple[str, str]]:
    rows = connection.execute(
        text(
            "SELECT table_name, column_name "
            "FROM information_schema.columns "
            "WHERE table_schema = current_schema()"
        )
    ).all()
    return {(row.table_name, row.column_name) for row in rows}


def _print_count(label: str, count: int) -> None:
    print(f"{label}: {count}")


def _run_read_only_preflight() -> int:
    load_dotenv()
    if os.getenv("ENVIRONMENT", "").strip().lower() != "staging":
        print("Blocked: ENVIRONMENT must be set to staging.")
        return 2

    missing_confirmations = [
        message
        for name, message in REQUIRED_CONFIRMATIONS.items()
        if not _enabled(name)
    ]
    if missing_confirmations:
        print("Blocked: confirm staging readiness before connecting:")
        for message in missing_confirmations:
            print(f"- Confirm that {message}.")
        return 2

    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        print("Blocked: DATABASE_URL is not configured.")
        return 2

    url = make_url(database_url)
    if url.get_backend_name() != "postgresql":
        print("Blocked: migration preflight requires PostgreSQL.")
        return 2
    expected_host = os.getenv("STAGING_DATABASE_HOST", "").strip()
    expected_database = os.getenv("STAGING_DATABASE_NAME", "").strip()
    if (
        not expected_host
        or not expected_database
        or url.host != expected_host
        or url.database != expected_database
    ):
        print(
            "Blocked: DATABASE_URL does not match the explicitly pinned "
            "staging host and database."
        )
        return 2

    engine = create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))

            existing_tables = set(
                connection.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = current_schema()"
                    )
                ).scalars()
            )
            missing_tables = sorted(REQUIRED_TABLES - existing_tables)
            if missing_tables:
                print("Blocked: expected migration source tables are missing:")
                for table in missing_tables:
                    print(f"- {table}")
                return 2

            revisions = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalars().all()
            columns = _columns(connection)
            missing_legacy_columns = sorted(
                {
                    ("users", "otp_code"),
                    ("otps", "otp_code"),
                }
                - columns
            )
            if missing_legacy_columns:
                print("Blocked: source schema differs from the expected revision.")
                for table, column in missing_legacy_columns:
                    print(f"- Missing expected column {table}.{column}")
                return 2

            counts = connection.execute(
                text(
                    "SELECT "
                    "(SELECT COUNT(*) FROM otps) AS otp_total, "
                    "(SELECT COUNT(*) FROM otps "
                    " WHERE otp_code LIKE 'scrypt$%') AS otp_hashed, "
                    "(SELECT COUNT(*) FROM otps "
                    " WHERE otp_code NOT LIKE 'scrypt$%') AS otp_plaintext, "
                    "(SELECT COUNT(*) FROM otps "
                    " WHERE otp_code IS NULL) AS otp_null, "
                    "(SELECT COUNT(*) FROM users "
                    " WHERE otp_code IS NOT NULL) AS legacy_otp_present, "
                    "(SELECT COUNT(*) FROM refresh_tokens "
                    " WHERE is_revoked = false) AS active_refresh_tokens"
                )
            ).mappings().one()

            print("Read-only staging migration preflight")
            print("Applied revision:", ", ".join(revisions) or "<none>")
            print("Expected source revision:", SOURCE_REVISION)
            print("Code target revision:", TARGET_REVISION)
            _print_count("OTP rows", counts["otp_total"])
            _print_count("OTP rows already using scrypt format", counts["otp_hashed"])
            _print_count("OTP rows needing hashing", counts["otp_plaintext"])
            _print_count("OTP rows with NULL codes", counts["otp_null"])
            _print_count(
                "Legacy users.otp_code values removed with the column",
                counts["legacy_otp_present"],
            )
            _print_count(
                "Active refresh tokens that the session migration will revoke",
                counts["active_refresh_tokens"],
            )

            blocked: list[str] = []
            if revisions != [SOURCE_REVISION]:
                blocked.append(
                    "database revision must be exactly the expected source revision"
                )
            unexpected_columns = sorted(NEW_COLUMNS & columns)
            if unexpected_columns:
                blocked.append(
                    "new-code columns already exist before their migrations"
                )
            unexpected_tables = sorted(PENDING_TABLES & existing_tables)
            if unexpected_tables:
                blocked.append(
                    "new-code tables already exist before their migrations: "
                    + ", ".join(unexpected_tables)
                )
            if counts["otp_null"]:
                blocked.append("OTP rows with NULL codes must be resolved")
            if (
                counts["legacy_otp_present"]
                and not _enabled("STAGING_LEGACY_OTP_INVALIDATION_CONFIRMED")
            ):
                blocked.append(
                    "confirm legacy OTP invalidation with "
                    "STAGING_LEGACY_OTP_INVALIDATION_CONFIRMED=true"
                )
            if (
                counts["active_refresh_tokens"]
                and not _enabled("STAGING_SESSION_REVOCATION_CONFIRMED")
            ):
                blocked.append(
                    "confirm refresh-token revocation with "
                    "STAGING_SESSION_REVOCATION_CONFIRMED=true"
                )

            if blocked:
                print("Preflight blocked:")
                for reason in blocked:
                    print(f"- {reason}")
                return 2

            print("Preflight ready. No migrations were applied.")
            return 0
    except SQLAlchemyError as exc:
        print(f"Blocked: read-only database check failed ({type(exc).__name__}).")
        return 2
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(_run_read_only_preflight())
