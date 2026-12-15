import random
from decimal import Decimal
from typing import cast
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models.account import BankAccountDB
from app.models.transaction import TransactionDB


def transfer_money(
    db: Session,
    from_account_id: int,
    to_account_id: int,
    amount: Decimal,
    tenant_id: int,
    user_id: int,
) -> TransactionDB:
    """Core money-transfer logic."""

    # Rule 1: The destination account cannot be the same as the source account
    if from_account_id == to_account_id:
        raise HTTPException(status_code=400, detail="Cannot transfer to same account")

    # Rule 2: Amount must be greater than zero (verified by Pydantic and checked again for safety)
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than 0")

    # Find the sender and receiver accounts
    from_account = (
        db.query(BankAccountDB).filter(BankAccountDB.id == from_account_id).first()
    )
    to_account = (
        db.query(BankAccountDB).filter(BankAccountDB.id == to_account_id).first()
    )

    if not from_account or not to_account:
        raise HTTPException(status_code=404, detail="Account not found")

    # Rule 3: The sender account must belong to the current user
    if cast(int, from_account.user_id) != user_id:
        raise HTTPException(
            status_code=403, detail="You can only transfer from your own account"
        )

    # Rule 4: Both accounts must belong to the same tenant
    if (
        cast(int, from_account.tenant_id) != tenant_id
        or cast(int, to_account.tenant_id) != tenant_id
    ):
        raise HTTPException(
            status_code=403, detail="Both accounts must belong to your tenant"
        )

    # Rule 5: The sender must have sufficient balance
    from_balance = cast(Decimal, from_account.balance)
    if from_balance < amount:
        raise HTTPException(status_code=400, detail="Insufficient balance")

    # Deduct from sender, add to receiver (atomic transaction)
    try:
        to_balance = cast(Decimal, to_account.balance)
        setattr(from_account, "balance", from_balance - amount)
        setattr(to_account, "balance", to_balance + amount)

        transaction = TransactionDB(
            from_account_id=from_account_id,
            to_account_id=to_account_id,
            amount=amount,
            transaction_type="transfer",
            status="success",
            tenant_id=tenant_id,
        )
        db.add(transaction)
        db.commit()
        db.refresh(transaction)

        # Mock email notification
        print(f"\n📧 [MOCK EMAIL] Your transfer of {amount} PKR was successful\n")

        return transaction
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Transfer failed: {str(e)}")
