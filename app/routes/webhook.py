import hashlib
import hmac
import logging
import time

from decimal import Decimal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    Header,
)

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError

from app.db.session import get_db

from app.models.account import BankAccountDB, MAX_ACCOUNT_BALANCE
from app.models.transaction import TransactionDB
from app.models.branch import BranchDB

from app.schemas.transaction import (
    DepositWebhookRequest,
    TransactionResponse,
)

from app.config.settings import settings


router = APIRouter(
    prefix="/webhooks",
    tags=["Webhooks"],
)

logger = logging.getLogger(__name__)


# ==========================================================
# 1. VERIFY PAYMENT PROVIDER SIGNATURE
# ==========================================================
def verify_webhook_signature(
    payload_body: bytes,
    signature: str,
    timestamp: str,
) -> None:
    """
    Verifies the provider's HMAC-SHA256 signature.

    Signing format:
    timestamp + "." + raw_request_body

    Expected signature:
    sha256=<hexadecimal_digest>
    """

    secret = settings.PAYMENT_WEBHOOK_SECRET

    if not secret:
        raise HTTPException(
            status_code=503,
            detail="Payment webhook is not configured",
        )

    # Validate timestamp format
    try:
        request_timestamp = int(timestamp)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook timestamp",
        )

    # Reject old or future requests outside the allowed window
    current_timestamp = int(time.time())

    webhook_tolerance_seconds = getattr(
        settings,
        "PAYMENT_WEBHOOK_TOLERANCE_SECONDS",
        300,
    )

    if abs(current_timestamp - request_timestamp) > webhook_tolerance_seconds:
        raise HTTPException(
            status_code=401,
            detail="Webhook timestamp expired",
        )

    # Build the signed message
    signed_message = timestamp.encode("utf-8") + b"." + payload_body

    # Calculate expected signature
    expected_digest = hmac.new(
        secret.encode("utf-8"),
        signed_message,
        hashlib.sha256,
    ).hexdigest()

    expected_signature = f"sha256={expected_digest}"

    # Constant-time comparison
    if not hmac.compare_digest(
        expected_signature,
        signature.strip(),
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook signature",
        )


# ==========================================================
# 2. CHECK DUPLICATE PROVIDER EVENT
# ==========================================================
def find_existing_event(
    db: Session,
    provider_name: str,
    provider_event_id: str,
    account_id: int,
    amount: Decimal,
) -> TransactionDB | None:
    """
    Checks whether the provider event has already been processed.

    Same event with matching data is treated as an idempotent retry.
    Reusing the same event ID with different data is rejected.
    """

    existing_transaction = (
        db.query(TransactionDB)
        .filter(
            TransactionDB.provider_name == provider_name,
            TransactionDB.provider_event_id == provider_event_id,
        )
        .first()
    )

    if existing_transaction is None:
        return None

    if (
        getattr(existing_transaction, "to_account_id") != account_id
        or getattr(existing_transaction, "amount") != amount
        or getattr(existing_transaction, "transaction_type") != "deposit"
        or getattr(existing_transaction, "status") != "success"
    ):
        raise HTTPException(
            status_code=409,
            detail="Provider event ID was already used with different data",
        )

    return existing_transaction


# ==========================================================
# 3. DEPOSIT WEBHOOK
# ==========================================================
@router.post(
    "/deposit",
    response_model=TransactionResponse,
    status_code=201,
)
async def deposit_webhook(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    # Provider authentication headers
    signature: str | None = Header(
        default=None,
        alias="X-Provider-Signature",
    ),
    timestamp: str | None = Header(
        default=None,
        alias="X-Provider-Timestamp",
    ),
):
    """
    Processes a verified external payment deposit.

    Only authenticated and verified provider events
    can credit a bank account.
    """

    # ------------------------------------------------------
    # 1. Check required security headers
    # ------------------------------------------------------
    if not signature or not timestamp:
        raise HTTPException(
            status_code=401,
            detail="Missing webhook authentication headers",
        )

    # ------------------------------------------------------
    # 2. Read original request body
    # ------------------------------------------------------
    raw_body = await request.body()

    # ------------------------------------------------------
    # 3. Verify provider signature
    # ------------------------------------------------------
    verify_webhook_signature(
        payload_body=raw_body,
        signature=signature,
        timestamp=timestamp,
    )

    # ------------------------------------------------------
    # 4. Validate request schema
    # ------------------------------------------------------
    try:
        payload = DepositWebhookRequest.model_validate_json(raw_body)

    except ValidationError:
        raise HTTPException(
            status_code=422,
            detail="Invalid webhook payload",
        )

    # ------------------------------------------------------
    # 5. Validate event type
    # ------------------------------------------------------
    if payload.event != "deposit.success":
        raise HTTPException(
            status_code=400,
            detail="Unsupported deposit event",
        )

    # ------------------------------------------------------
    # 6. Validate amount
    # ------------------------------------------------------
    if not payload.amount.is_finite() or payload.amount <= Decimal("0"):
        raise HTTPException(
            status_code=400,
            detail="Invalid deposit amount",
        )

    # ------------------------------------------------------
    # 7. Get trusted provider identity from backend config
    # ------------------------------------------------------
    provider_name = settings.PAYMENT_WEBHOOK_PROVIDER

    # ------------------------------------------------------
    # 8. Check whether event was already processed
    # ------------------------------------------------------
    existing_transaction = find_existing_event(
        db=db,
        provider_name=provider_name,
        provider_event_id=payload.provider_event_id,
        account_id=payload.account_id,
        amount=payload.amount,
    )

    if existing_transaction is not None:
        # Existing event is already processed.
        # Do not credit the account again.
        response.status_code = 200
        return existing_transaction

    # ------------------------------------------------------
    # 9. Lock the destination account
    # ------------------------------------------------------
    account = (
        db.query(BankAccountDB)
        .filter(
            BankAccountDB.id == payload.account_id,
            BankAccountDB.tenant_id == settings.DEFAULT_TENANT_ID,
        )
        .with_for_update()
        .first()
    )

    if account is None:
        raise HTTPException(
            status_code=404,
            detail="Account not found",
        )

    if bool(getattr(account, "is_frozen")):
        raise HTTPException(
            status_code=409,
            detail="Frozen accounts cannot receive deposits",
        )

    # ------------------------------------------------------
    # 10. Verify receiving branch
    # ------------------------------------------------------
    if account.branch_id is None:
        raise HTTPException(
            status_code=409,
            detail="Account is not assigned to a bank branch",
        )

    branch = (
        db.query(BranchDB)
        .filter(
            BranchDB.id == account.branch_id,
            BranchDB.tenant_id == account.tenant_id,
        )
        .first()
    )

    if branch is None:
        raise HTTPException(
            status_code=409,
            detail="Invalid account branch assignment",
        )

    # ------------------------------------------------------
    # 11. Check duplicate event again after locking account
    # ------------------------------------------------------
    existing_transaction = find_existing_event(
        db=db,
        provider_name=provider_name,
        provider_event_id=payload.provider_event_id,
        account_id=payload.account_id,
        amount=payload.amount,
    )

    if existing_transaction is not None:
        response.status_code = 200
        return existing_transaction

    # ------------------------------------------------------
    # 12. Credit account and save transaction atomically
    # ------------------------------------------------------
    try:
        current_balance = Decimal(str(account.balance or "0.00"))
        if (
            not current_balance.is_finite()
            or current_balance < 0
            or current_balance + payload.amount > MAX_ACCOUNT_BALANCE
        ):
            raise HTTPException(
                status_code=409,
                detail="Deposit would exceed the account balance limit",
            )

        setattr(account, "balance", current_balance + payload.amount)

        transaction = TransactionDB(
            from_account_id=None,
            to_account_id=account.id,
            amount=payload.amount,
            transaction_type="deposit",
            status="success",
            tenant_id=account.tenant_id,
            # Receiving branch
            from_branch_id=None,
            to_branch_id=account.branch_id,
            # Payment information
            payment_channel="provider_webhook",
            currency="PKR",
            # Provider information
            provider_name=provider_name,
            provider_event_id=payload.provider_event_id,
            external_reference=payload.provider_event_id,
            fee=Decimal("0.00"),
        )

        db.add(transaction)

        db.commit()
        db.refresh(transaction)

        logger.info(
            "Provider deposit processed successfully (transaction_id=%s)",
            transaction.id,
        )

        return transaction

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()

        # Another concurrent request may have inserted the same event.
        existing_transaction = find_existing_event(
            db=db,
            provider_name=provider_name,
            provider_event_id=payload.provider_event_id,
            account_id=payload.account_id,
            amount=payload.amount,
        )

        if existing_transaction is not None:
            response.status_code = 200
            return existing_transaction

        raise HTTPException(
            status_code=409,
            detail="Duplicate or conflicting provider event",
        )

    except Exception as exc:
        db.rollback()
        logger.error(
            "Provider deposit processing failed (error type=%s)",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=500,
            detail="Deposit processing failed",
        ) from exc
