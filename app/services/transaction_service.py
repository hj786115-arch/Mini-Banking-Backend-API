from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from typing import cast

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.models.admin_audit import AdminAuditLogDB
from app.models.account import BankAccountDB, MAX_ACCOUNT_BALANCE
from app.models.transaction import TransactionDB
from app.models.user import UserDB


MAX_TRANSFER_AMOUNT = Decimal("500000.00")
DAILY_TRANSFER_AMOUNT_LIMIT = Decimal("500000.00")
MAX_DAILY_TRANSFERS = 20
PAKISTAN_TIMEZONE = timezone(timedelta(hours=5), "PKT")


class IdempotencyConflict(ValueError):
    """Raised when an idempotency key is reused for different transfer data."""


class TransactionNotFound(ValueError):
    """Raised when a transaction is outside the caller's tenant or missing."""


class ReversalForbidden(ValueError):
    """Raised when the caller is not allowed to reverse the transaction."""


class ReversalConflict(ValueError):
    """Raised when a transaction cannot be reversed in its current state."""


def _today_in_utc() -> tuple[datetime, datetime]:
    local_now = datetime.now(PAKISTAN_TIMEZONE)
    local_start = datetime.combine(
        local_now.date(),
        time.min,
        tzinfo=PAKISTAN_TIMEZONE,
    )
    local_end = local_start + timedelta(days=1)
    return (
        local_start.astimezone(timezone.utc),
        local_end.astimezone(timezone.utc),
    )


def _find_existing_transfer(
    db: Session,
    tenant_id: int,
    user_id: int,
    idempotency_key: str,
) -> TransactionDB | None:
    return cast(
        TransactionDB | None,
        db.query(TransactionDB)
        .filter(
            TransactionDB.tenant_id == tenant_id,
            TransactionDB.initiated_by_user_id == user_id,
            TransactionDB.idempotency_key == idempotency_key,
        )
        .first(),
    )


def _return_existing_or_conflict(
    transaction: TransactionDB,
    from_account_id: int,
    to_account_id: int,
    amount: Decimal,
) -> TransactionDB:
    existing_from_account_id = cast(
        int | None,
        getattr(transaction, "from_account_id"),
    )
    existing_to_account_id = cast(
        int | None,
        getattr(transaction, "to_account_id"),
    )
    existing_amount = cast(Decimal, getattr(transaction, "amount"))
    if (
        existing_from_account_id != from_account_id
        or existing_to_account_id != to_account_id
        or existing_amount != amount
    ):
        raise IdempotencyConflict(
            "Idempotency key was already used for a different transfer"
        )
    return transaction


def transfer_money(
    db: Session,
    from_account_id: int,
    to_account_id: int,
    amount: Decimal,
    tenant_id: int,
    user_id: int,
    idempotency_key: str,
) -> TransactionDB:
    """Core money-transfer logic."""

    # Rule 1: Source and destination accounts cannot be the same
    if from_account_id == to_account_id:
        raise ValueError("Cannot transfer to same account")

    if not idempotency_key or len(idempotency_key) > 128:
        raise ValueError("A valid idempotency key is required")

    # Rule 2: Amount must be valid and greater than zero
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Amount must be greater than 0")

    # Rule 3: Bank accounts support two decimal places
    if amount.quantize(Decimal("0.01")) != amount:
        raise ValueError("Amount cannot have more than 2 decimal places")

    existing_transaction = _find_existing_transfer(
        db,
        tenant_id,
        user_id,
        idempotency_key,
    )
    if existing_transaction is not None:
        return _return_existing_or_conflict(
            existing_transaction,
            from_account_id,
            to_account_id,
            amount,
        )

    if amount > MAX_TRANSFER_AMOUNT:
        raise ValueError("Per-transfer limit exceeded")

    try:
        # Serialize this user's transfers so parallel requests cannot bypass
        # their daily amount or count limits using separate source accounts.
        user = cast(
            UserDB | None,
            db.query(UserDB)
            .filter(
                UserDB.id == user_id,
                UserDB.tenant_id == tenant_id,
            )
            .with_for_update()
            .first(),
        )
        if user is None:
            raise ValueError("User not found")

        # Rule 4: Lock both accounts in a consistent order
        accounts = cast(
            list[BankAccountDB],
            db.query(BankAccountDB)
            .filter(BankAccountDB.id.in_([from_account_id, to_account_id]))
            .order_by(BankAccountDB.id.asc())
            .with_for_update()
            .all(),
        )

        # Build account lookup after acquiring database locks
        account_map = {cast(int, account.id): account for account in accounts}

        from_account = account_map.get(from_account_id)
        to_account = account_map.get(to_account_id)

        if from_account is None or to_account is None:
            raise ValueError("Account not found")

        existing_transaction = _find_existing_transfer(
            db,
            tenant_id,
            user_id,
            idempotency_key,
        )
        if existing_transaction is not None:
            return _return_existing_or_conflict(
                existing_transaction,
                from_account_id,
                to_account_id,
                amount,
            )

        # Rule 5: Sender account must belong to current user
        if cast(int, from_account.user_id) != user_id:
            raise ValueError("You can only transfer from your own account")

        # Rule 6: Both accounts must belong to the same tenant
        if (
            cast(int, from_account.tenant_id) != tenant_id
            or cast(int, to_account.tenant_id) != tenant_id
        ):
            raise ValueError("Both accounts must belong to your tenant")

        if (
            cast(bool, getattr(from_account, "is_frozen"))
            or cast(bool, getattr(to_account, "is_frozen"))
        ):
            raise ValueError("Frozen accounts cannot be used in transfers")

        day_start, next_day_start = _today_in_utc()
        source_account = aliased(BankAccountDB)
        daily_count, daily_total = (
            db.query(
                func.count(TransactionDB.id),
                func.coalesce(
                    func.sum(TransactionDB.amount),
                    Decimal("0.00"),
                ),
            )
            .join(
                source_account,
                TransactionDB.from_account_id == source_account.id,
            )
            .filter(
                TransactionDB.tenant_id == tenant_id,
                func.coalesce(
                    TransactionDB.initiated_by_user_id,
                    source_account.user_id,
                )
                == user_id,
                TransactionDB.transaction_type == "transfer",
                TransactionDB.status.in_(("success", "reversed")),
                TransactionDB.created_at >= day_start,
                TransactionDB.created_at < next_day_start,
            )
            .one()
        )

        if cast(int, daily_count) >= MAX_DAILY_TRANSFERS:
            raise ValueError("Daily transfer count limit exceeded")

        if cast(Decimal, daily_total) + amount > DAILY_TRANSFER_AMOUNT_LIMIT:
            raise ValueError("Daily transfer amount limit exceeded")

        # Rule 7: Read balances after acquiring locks
        from_balance = cast(Decimal, from_account.balance)
        to_balance = cast(Decimal, to_account.balance)

        if (
            not from_balance.is_finite()
            or not to_balance.is_finite()
            or from_balance < 0
            or to_balance < 0
        ):
            raise ValueError("Invalid account balance")

        # Rule 8: Sender must have sufficient balance
        if from_balance < amount:
            raise ValueError("Insufficient balance")

        # Rule 9: Prevent destination balance overflow
        if to_balance + amount > MAX_ACCOUNT_BALANCE:
            raise ValueError("Destination account balance limit exceeded")

        # Rule 10: Update both account balances
        setattr(
            from_account,
            "balance",
            from_balance - amount,
        )

        setattr(
            to_account,
            "balance",
            to_balance + amount,
        )

        # Rule 11: Create transaction record
        transaction = TransactionDB(
            from_account_id=from_account_id,
            to_account_id=to_account_id,
            amount=amount,
            transaction_type="transfer",
            status="success",
            tenant_id=tenant_id,
            initiated_by_user_id=user_id,
            idempotency_key=idempotency_key,
            fee=Decimal("0.00"),
            from_branch_id=from_account.branch_id,
            to_branch_id=to_account.branch_id,
        )

        db.add(transaction)

        # Rule 12: Flush pending changes before committing
        db.flush()

        # Rule 13: Commit balances and transaction atomically
        db.commit()

        # No refresh after commit:
        # A refresh failure must not make a committed transfer
        # appear to have failed.
        return transaction

    except IntegrityError as exc:
        db.rollback()
        existing_transaction = _find_existing_transfer(
            db,
            tenant_id,
            user_id,
            idempotency_key,
        )
        if existing_transaction is not None:
            return _return_existing_or_conflict(
                existing_transaction,
                from_account_id,
                to_account_id,
                amount,
            )
        raise RuntimeError(
            "Transfer could not be completed. Please try again."
        ) from exc

    except ValueError:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()

        raise RuntimeError(
            "Transfer could not be completed. Please try again."
        ) from exc


def reverse_transfer(
    db: Session,
    transaction_id: int,
    tenant_id: int,
    actor_user_id: int,
    actor_role: str,
) -> TransactionDB:
    """Reverse a successful internal transfer with one compensating entry."""
    try:
        original = cast(
            TransactionDB | None,
            db.query(TransactionDB)
            .filter(
                TransactionDB.id == transaction_id,
                TransactionDB.tenant_id == tenant_id,
            )
            .with_for_update()
            .first(),
        )
        if original is None:
            raise TransactionNotFound("Transaction not found")

        if cast(str, original.transaction_type) != "transfer":
            raise ReversalConflict(
                "Only internal transfers can be reversed"
            )

        from_account_id = cast(int | None, original.from_account_id)
        to_account_id = cast(int | None, original.to_account_id)
        if from_account_id is None or to_account_id is None:
            raise ReversalConflict("Transaction accounts are unavailable")

        accounts = cast(
            list[BankAccountDB],
            db.query(BankAccountDB)
            .filter(
                BankAccountDB.id.in_([from_account_id, to_account_id]),
                BankAccountDB.tenant_id == tenant_id,
            )
            .order_by(BankAccountDB.id.asc())
            .with_for_update()
            .all(),
        )
        account_map = {cast(int, account.id): account for account in accounts}
        from_account = account_map.get(from_account_id)
        to_account = account_map.get(to_account_id)
        if from_account is None or to_account is None:
            raise ReversalConflict("Transaction accounts are unavailable")

        initiator_id = cast(int | None, original.initiated_by_user_id)
        sender_user_id = (
            initiator_id
            if initiator_id is not None
            else cast(int, from_account.user_id)
        )
        if actor_role != "admin" and actor_user_id != sender_user_id:
            raise ReversalForbidden(
                "Only the transfer owner or a tenant admin can reverse it"
            )

        existing_reversal = cast(
            TransactionDB | None,
            db.query(TransactionDB)
            .filter(
                TransactionDB.reversal_of_transaction_id == original.id,
                TransactionDB.tenant_id == tenant_id,
            )
            .first(),
        )
        if cast(str, original.status) == "reversed":
            if existing_reversal is None:
                raise ReversalConflict(
                    "Transaction is marked reversed without a reversal record"
                )
            db.commit()
            return existing_reversal
        if cast(str, original.status) != "success":
            raise ReversalConflict(
                "Only successful transfers can be reversed"
            )
        if existing_reversal is not None:
            raise ReversalConflict(
                "Transaction already has a reversal record"
            )

        if actor_role != "admin":
            created_at = cast(datetime | None, original.created_at)
            if created_at is None:
                raise ReversalConflict(
                    "Transaction timestamp is unavailable"
                )
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            if created_at > now or now - created_at > timedelta(hours=24):
                raise ReversalConflict(
                    "Sender reversals are allowed within 24 hours"
                )

        if (
            cast(int, from_account.tenant_id) != tenant_id
            or cast(int, to_account.tenant_id) != tenant_id
        ):
            raise ReversalConflict(
                "Transaction accounts do not belong to its tenant"
            )
        if (
            cast(bool, getattr(from_account, "is_frozen"))
            or cast(bool, getattr(to_account, "is_frozen"))
        ):
            raise ReversalConflict(
                "Frozen accounts cannot be used in reversals"
            )

        amount = cast(Decimal, original.amount)
        sender_balance = cast(Decimal, from_account.balance)
        recipient_balance = cast(Decimal, to_account.balance)
        if (
            not amount.is_finite()
            or amount <= 0
            or not sender_balance.is_finite()
            or not recipient_balance.is_finite()
            or sender_balance < 0
            or recipient_balance < amount
        ):
            raise ReversalConflict(
                "Recipient balance is insufficient to reverse this transfer"
            )

        if sender_balance + amount > MAX_ACCOUNT_BALANCE:
            raise ReversalConflict(
                "Reversal would exceed the sender account balance limit"
            )

        setattr(from_account, "balance", sender_balance + amount)
        setattr(to_account, "balance", recipient_balance - amount)
        setattr(original, "status", "reversed")

        reversal = TransactionDB(
            from_account_id=to_account_id,
            to_account_id=from_account_id,
            amount=amount,
            transaction_type="reversal",
            status="success",
            tenant_id=tenant_id,
            initiated_by_user_id=actor_user_id,
            reversal_of_transaction_id=cast(int, original.id),
            fee=Decimal("0.00"),
            from_branch_id=to_account.branch_id,
            to_branch_id=from_account.branch_id,
        )
        db.add(reversal)

        if actor_role == "admin":
            db.add(
                AdminAuditLogDB(
                    actor_user_id=actor_user_id,
                    target_user_id=None,
                    target_account_id=None,
                    target_transaction_id=cast(int, original.id),
                    tenant_id=tenant_id,
                    action="reverse_transaction",
                    old_role=None,
                    new_role=None,
                    old_is_frozen=None,
                    new_is_frozen=None,
                )
            )

        db.flush()
        db.commit()
        return reversal

    except (TransactionNotFound, ReversalForbidden, ReversalConflict):
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise RuntimeError("Transaction reversal failed") from exc
