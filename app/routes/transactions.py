import logging
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, aliased

from app.db.session import get_db

from app.models.user import UserDB
from app.models.account import BankAccountDB
from app.models.transaction import TransactionDB

from app.schemas.transaction import (
    TransferRequest,
    TransactionResponse,
)

from app.config.security import (
    get_current_user,
    get_current_admin,
)

from app.services.transaction_service import (
    IdempotencyConflict,
    ReversalConflict,
    ReversalForbidden,
    TransactionNotFound,
    reverse_transfer,
    transfer_money,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/transactions",
    tags=["Transactions"],
)


# ==========================================
# 1. POST /transactions/transfer
# ==========================================
@router.post(
    "/transfer",
    response_model=TransactionResponse,
    status_code=201,
)
def transfer(
    request: TransferRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key", min_length=16, max_length=128),
    ],
):
    """
    Transfer money between ORVIAN BANK accounts.

    Same-bank cross-branch transfers are supported.
    Sender must own the source account.
    Transfers are limited to PKR 500,000 each and per user per PKT day,
    with a maximum of 20 successful transfers per day. Internal transfers
    currently have no fee.
    """

    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to a valid tenant",
        )

    destination_account_id = request.to_account_id
    if request.to_account_number is not None:
        destination_account_id = cast(
            int | None,
            db.query(BankAccountDB.id)
            .filter(
                BankAccountDB.account_number == request.to_account_number,
                BankAccountDB.tenant_id == current_user.tenant_id,
            )
            .scalar(),
        )
        if destination_account_id is None:
            raise HTTPException(
                status_code=404,
                detail="Account not found",
            )

    if destination_account_id is None:
        raise HTTPException(
            status_code=422,
            detail="A destination account is required",
        )

    try:
        transaction = transfer_money(
            db=db,
            from_account_id=request.from_account_id,
            to_account_id=destination_account_id,
            amount=request.amount,
            tenant_id=cast(int, current_user.tenant_id),
            user_id=cast(int, current_user.id),
            idempotency_key=idempotency_key,
        )

    except IdempotencyConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        message = str(exc)

        if message == "Account not found":
            raise HTTPException(
                status_code=404,
                detail=message,
            ) from exc

        if message in (
            "You can only transfer from your own account",
            "Both accounts must belong to your tenant",
        ):
            raise HTTPException(
                status_code=403,
                detail=message,
            ) from exc

        if message == "Frozen accounts cannot be used in transfers":
            raise HTTPException(
                status_code=409,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=400,
            detail=message,
        ) from exc

    except RuntimeError as exc:
        logger.exception(
            "Transaction transfer failed for user_id=%s",
            current_user.id,
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process the transfer at this time",
        ) from exc

    return transaction


@router.post(
    "/{transaction_id}/reverse",
    response_model=TransactionResponse,
)
def reverse_transaction(
    transaction_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
):
    """Reverse a transfer as its sender within 24 hours or as a tenant admin."""
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to a valid tenant",
        )

    try:
        return reverse_transfer(
            db=db,
            transaction_id=transaction_id,
            tenant_id=cast(int, current_user.tenant_id),
            actor_user_id=cast(int, current_user.id),
            actor_role=cast(str, current_user.role),
        )
    except TransactionNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except ReversalForbidden as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc
    except ReversalConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        logger.exception(
            "Transaction reversal failed for actor_user_id=%s",
            current_user.id,
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to reverse the transaction at this time",
        ) from exc


# ==========================================
# 2. GET /transactions/me
# ==========================================
@router.get(
    "/me",
    response_model=list[TransactionResponse],
)
def get_my_transactions(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """
    Returns only transactions involving accounts
    owned by the currently authenticated user.
    """

    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to a valid tenant",
        )

    sender_account = aliased(BankAccountDB)
    receiver_account = aliased(BankAccountDB)

    transactions = cast(
        list[TransactionDB],
        db.query(TransactionDB)
        .outerjoin(
            sender_account,
            TransactionDB.from_account_id == sender_account.id,
        )
        .outerjoin(
            receiver_account,
            TransactionDB.to_account_id == receiver_account.id,
        )
        .filter(TransactionDB.tenant_id == current_user.tenant_id)
        .filter(
            or_(
                sender_account.user_id == current_user.id,
                receiver_account.user_id == current_user.id,
            )
        )
        .order_by(
            TransactionDB.created_at.desc(),
            TransactionDB.id.desc(),
        )
        .limit(limit)
        .offset(offset)
        .all(),
    )

    return transactions


# ==========================================
# 3. GET /transactions/all
# ADMIN ONLY
# ==========================================
@router.get(
    "/all",
    response_model=list[TransactionResponse],
)
def get_all_tenant_transactions(
    db: Annotated[Session, Depends(get_db)],
    current_admin: Annotated[UserDB, Depends(get_current_admin)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """
    Admin can view transactions across all branches
    belonging to their own tenant.
    """

    if current_admin.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Admin is not assigned to a valid tenant",
        )

    transactions = cast(
        list[TransactionDB],
        db.query(TransactionDB)
        .filter(TransactionDB.tenant_id == current_admin.tenant_id)
        .order_by(
            TransactionDB.created_at.desc(),
            TransactionDB.id.desc(),
        )
        .limit(limit)
        .offset(offset)
        .all(),
    )

    return transactions


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
)
def get_transaction_details(
    transaction_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
):
    """Return one transaction to its owner or a same-tenant admin."""
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to a valid tenant",
        )

    query = db.query(TransactionDB).filter(
        TransactionDB.id == transaction_id,
        TransactionDB.tenant_id == current_user.tenant_id,
    )

    if cast(str, current_user.role) != "admin":
        sender_account = aliased(BankAccountDB)
        receiver_account = aliased(BankAccountDB)
        query = (
            query.outerjoin(
                sender_account,
                TransactionDB.from_account_id == sender_account.id,
            )
            .outerjoin(
                receiver_account,
                TransactionDB.to_account_id == receiver_account.id,
            )
            .filter(
                or_(
                    sender_account.user_id == current_user.id,
                    receiver_account.user_id == current_user.id,
                )
            )
        )

    transaction = cast(TransactionDB | None, query.first())
    if transaction is None:
        raise HTTPException(
            status_code=404,
            detail="Transaction not found",
        )

    return transaction
