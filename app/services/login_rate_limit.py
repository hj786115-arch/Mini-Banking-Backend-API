import hashlib
import hmac
import math
from datetime import datetime, timedelta, timezone
from typing import cast

from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.models.login_attempt import LoginAttemptDB


LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_LOCKOUT = timedelta(minutes=15)
EMAIL_MAX_ATTEMPTS = 5
IP_MAX_ATTEMPTS = 20
STALE_BUCKET_AGE = timedelta(days=1)


class LoginRateLimitExceeded(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        super().__init__("Too many login attempts")


def _key_hash(scope: str, value: str) -> str:
    message = f"{scope}:{value}".encode("utf-8")
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()


def _keys(email: str, client_ip: str | None) -> list[tuple[str, int]]:
    keys = [
        (
            _key_hash("email", email.strip().casefold()),
            EMAIL_MAX_ATTEMPTS,
        )
    ]
    if client_ip:
        keys.append(
            (
                _key_hash("ip", client_ip.strip()),
                IP_MAX_ATTEMPTS,
            )
        )
    return keys


def check_login_rate_limit(
    db: Session,
    email: str,
    client_ip: str | None,
) -> int | None:
    now = datetime.now(timezone.utc)
    hashes = [key_hash for key_hash, _ in _keys(email, client_ip)]
    buckets = cast(
        list[LoginAttemptDB],
        db.query(LoginAttemptDB)
        .filter(LoginAttemptDB.key_hash.in_(hashes))
        .all(),
    )

    retry_after = 0
    for bucket in buckets:
        locked_until = cast(
            datetime | None,
            getattr(bucket, "locked_until"),
        )
        if locked_until is None:
            continue
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            retry_after = max(
                retry_after,
                math.ceil((locked_until - now).total_seconds()),
            )

    return retry_after or None


def record_login_failure(
    db: Session,
    email: str,
    client_ip: str | None,
) -> None:
    now = datetime.now(timezone.utc)
    cutoff = now - LOGIN_WINDOW
    dialect = db.get_bind().dialect.name

    if dialect == "postgresql":
        insert = postgresql_insert
    elif dialect == "sqlite":
        insert = sqlite_insert
    else:
        raise RuntimeError(
            f"Login rate limiting does not support database dialect {dialect!r}"
        )

    db.query(LoginAttemptDB).filter(
        LoginAttemptDB.updated_at < now - STALE_BUCKET_AGE
    ).delete(synchronize_session=False)

    for key_hash, max_attempts in _keys(email, client_ip):
        statement = insert(LoginAttemptDB).values(
            key_hash=key_hash,
            failed_attempts=1,
            window_started_at=now,
            locked_until=None,
            updated_at=now,
        )
        expired_window = LoginAttemptDB.window_started_at <= cutoff
        attempts_after_failure = LoginAttemptDB.failed_attempts + 1
        statement = statement.on_conflict_do_update(
            index_elements=[LoginAttemptDB.key_hash],
            set_={
                "failed_attempts": case(
                    (expired_window, 1),
                    else_=attempts_after_failure,
                ),
                "window_started_at": case(
                    (expired_window, now),
                    else_=LoginAttemptDB.window_started_at,
                ),
                "locked_until": case(
                    (expired_window, None),
                    (
                        attempts_after_failure >= max_attempts,
                        now + LOGIN_LOCKOUT,
                    ),
                    else_=LoginAttemptDB.locked_until,
                ),
                "updated_at": now,
            },
        )
        db.execute(statement)


def clear_email_login_failures(db: Session, email: str) -> None:
    db.query(LoginAttemptDB).filter(
        LoginAttemptDB.key_hash == _key_hash(
            "email",
            email.strip().casefold(),
        )
    ).update(
        {
            "failed_attempts": 0,
            "window_started_at": datetime.now(timezone.utc),
            "locked_until": None,
            "updated_at": datetime.now(timezone.utc),
        },
        synchronize_session=False,
    )
