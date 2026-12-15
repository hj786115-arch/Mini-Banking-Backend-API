from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, cast

from app.db.session import get_db
from app.models.user import UserDB
from app.models.transaction import TransactionDB
from app.schemas.transaction import TransferRequest, TransactionResponse
from app.config.security import get_current_user, get_current_admin
from app.services.transaction_service import transfer_money

router = APIRouter(prefix="/transactions", tags=["Transactions"])


# ==========================================
# 1. POST /transactions/transfer
# ==========================================
@router.post("/transfer", response_model=TransactionResponse, status_code=201)
def transfer(
    request: TransferRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    transaction = transfer_money(
        db=db,
        from_account_id=request.from_account_id,
        to_account_id=request.to_account_id,
        amount=request.amount,
        tenant_id=cast(int, current_user.tenant_id),
        user_id=cast(int, current_user.id),
    )
    return transaction


# ==========================================
# 2. GET /transactions/me
# ==========================================
@router.get("/me", response_model=List[TransactionResponse])
def get_my_transactions(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    # Transactions in which one of the current user's accounts is involved
    from app.models.account import BankAccountDB

    my_account_ids = [
        a.id
        for a in db.query(BankAccountDB)
        .filter(BankAccountDB.user_id == current_user.id)
        .all()
    ]

    transactions = (
        db.query(TransactionDB)
        .filter(
            (TransactionDB.from_account_id.in_(my_account_ids))
            | (TransactionDB.to_account_id.in_(my_account_ids))
        )
        .order_by(TransactionDB.created_at.desc())
        .all()
    )

    return transactions


# ==========================================
# 3. GET /transactions/all (Admin Only)
# ==========================================
@router.get("/all", response_model=List[TransactionResponse])
def get_all_tenant_transactions(
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),
):
    # An admin can view transactions only for their own tenant
    transactions = (
        db.query(TransactionDB)
        .filter(TransactionDB.tenant_id == current_admin.tenant_id)
        .order_by(TransactionDB.created_at.desc())
        .all()
    )
    return transactions
