from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.account import BankAccountDB
from app.models.transaction import TransactionDB
from app.schemas.transaction import DepositWebhookRequest, TransactionResponse

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post("/deposit", response_model=TransactionResponse, status_code=201)
def deposit_webhook(payload: DepositWebhookRequest, db: Session = Depends(get_db)):

    # Log the incoming event value for debugging
    print(f"Received webhook event: {payload.event}")

    # Handle only the deposit.success event
    if payload.event != "deposit.success":
        raise HTTPException(
            status_code=400, detail=f"Unsupported event type: {payload.event}"
        )

    # Validate the deposit amount
    if payload.amount <= Decimal("0"):
        raise HTTPException(
            status_code=400, detail="Deposit amount must be greater than zero"
        )

    # Find the account
    account = (
        db.query(BankAccountDB).filter(BankAccountDB.id == payload.account_id).first()
    )

    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")

    try:
        # Add to the balance
        setattr(account, "balance", getattr(account, "balance") + payload.amount)

        # Create the transaction record
        transaction = TransactionDB(
            from_account_id=None,
            to_account_id=account.id,
            amount=payload.amount,
            transaction_type="deposit",
            status="success",
            tenant_id=account.tenant_id,
        )

        db.add(transaction)
        db.commit()
        db.refresh(transaction)

        # Mock Email Notification
        print(
            f"\n📧 [MOCK EMAIL] Deposit of {payload.amount} PKR successful "
            f"for account {account.account_number}\n"
        )

        return transaction

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Deposit failed: {str(e)}")
