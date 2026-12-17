"""Hash stored OTPs and remove the duplicate legacy user OTP column."""

import base64
import binascii
import hashlib
import secrets
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


revision: str = "d4a0f7c29e31"
down_revision: Union[str, Sequence[str], None] = "1f8d84baa8b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SALT_BYTES = 16
_HASH_BYTES = 32


def _hash_otp(otp_code: str) -> str:
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.scrypt(
        otp_code.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_HASH_BYTES,
    )
    return "scrypt${}${}${}${}${}".format(
        _SCRYPT_N,
        _SCRYPT_R,
        _SCRYPT_P,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def _is_supported_otp_hash(value: str) -> bool:
    try:
        algorithm, n, r, p, salt_value, digest_value = value.split("$")
        salt = base64.b64decode(salt_value, validate=True)
        digest = base64.b64decode(digest_value, validate=True)
        return (
            algorithm == "scrypt"
            and int(n) == _SCRYPT_N
            and int(r) == _SCRYPT_R
            and int(p) == _SCRYPT_P
            and len(salt) == _SALT_BYTES
            and len(digest) == _HASH_BYTES
        )
    except (ValueError, TypeError, binascii.Error):
        return False


def upgrade() -> None:
    """Hash plaintext OTPs before removing the unused legacy user column."""
    if context.is_offline_mode():
        raise RuntimeError(
            "This migration hashes OTP values with per-row random salts and "
            "cannot be safely rendered offline."
        )

    bind = op.get_bind()
    rows = bind.execute(
        sa.text("SELECT id, otp_code FROM otps")
    ).all()

    for row in rows:
        if row.otp_code is None:
            raise RuntimeError(
                f"OTP record {row.id} has no code; migration stopped."
            )
        otp_code = str(row.otp_code)
        if otp_code.startswith("scrypt$"):
            if not _is_supported_otp_hash(otp_code):
                raise RuntimeError(
                    f"OTP record {row.id} has an unsupported hash; migration stopped."
                )
            continue
        bind.execute(
            sa.text("UPDATE otps SET otp_code = :otp_hash WHERE id = :id"),
            {"otp_hash": _hash_otp(otp_code), "id": row.id},
        )

    op.drop_column("users", "otp_code")


def downgrade() -> None:
    """Invalidate hashed OTPs before restoring the nullable legacy field."""
    op.execute(sa.text("UPDATE otps SET is_used = true"))
    op.add_column(
        "users",
        sa.Column("otp_code", sa.String(), nullable=True),
    )
