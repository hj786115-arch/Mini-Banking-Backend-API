import secrets
from decimal import Decimal
from typing import cast

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.admin_audit import AdminAuditLogDB
from app.models.account import BankAccountDB
from app.models.user import UserDB
from app.models.branch import BranchDB


MAX_ACCOUNT_NUMBER_ATTEMPTS = 5


# ==========================================================
# 1. GENERATE A UNIQUE ACCOUNT NUMBER
# ==========================================================
def generate_account_number() -> str:
    """
    Generates one 12-digit account number candidate.
    The database uniqueness constraint handles collisions.
    """
    return "10" + "".join(str(secrets.randbelow(10)) for _ in range(10))


# ==========================================================
# 2. CREATE A NEW BANK ACCOUNT
# ==========================================================
def create_account(
    db: Session,
    user: UserDB,
    account_type: str,
) -> BankAccountDB:
    """
    Creates a bank account using the authenticated user's
    tenant and assigned branch.

    Tenant ID and branch ID are obtained from the database user,
    not from frontend request data.
    """

    # 1. Validate account type
    if account_type not in ("savings", "current"):
        raise ValueError("Invalid account type")

    # 2. Verify that user has a tenant assigned
    if user.tenant_id is None:
        raise ValueError("User is not assigned to a bank tenant")

    # 3. Verify that user has a branch assigned
    if user.branch_id is None:
        raise ValueError("User is not assigned to a bank branch")

    # 4. Verify that the user's branch belongs to their tenant
    selected_branch = cast(
        BranchDB | None,
        db.query(BranchDB)
        .filter(
            BranchDB.id == user.branch_id,
            BranchDB.tenant_id == user.tenant_id,
        )
        .first(),
    )

    if selected_branch is None:
        raise ValueError(
            "User's assigned branch is invalid or does not belong to their bank"
        )

    # 5. Generate and insert account with collision retry
    for attempt in range(MAX_ACCOUNT_NUMBER_ATTEMPTS):
        account_number = generate_account_number()

        new_account = BankAccountDB(
            account_number=account_number,
            account_type=account_type,
            balance=Decimal("0.00"),
            user_id=user.id,
            tenant_id=user.tenant_id,
            branch_id=selected_branch.id,
        )

        try:
            db.add(new_account)
            db.commit()
            db.refresh(new_account)

            return new_account

        except IntegrityError as exc:
            db.rollback()

            # Check whether the failure was an account number collision
            existing_account = (
                db.query(BankAccountDB.id)
                .filter(BankAccountDB.account_number == account_number)
                .first()
            )

            if existing_account is not None:
                # Retry only when the generated account number collided
                if attempt < MAX_ACCOUNT_NUMBER_ATTEMPTS - 1:
                    continue

                raise RuntimeError(
                    "Unable to generate a unique account number. Please try again."
                ) from exc

            # Other integrity errors must not be treated as number collisions
            raise RuntimeError(
                "Account creation failed due to a database constraint."
            ) from exc

        except Exception as exc:
            db.rollback()

            raise RuntimeError(
                "Unable to create bank account. Please try again."
            ) from exc

    raise RuntimeError("Unable to generate a unique account number. Please try again.")


# ==========================================================
# 3. GET ALL ACCOUNTS FOR A USER
# ==========================================================
def get_accounts_by_user(
    db: Session,
    user_id: int,
    tenant_id: int,
) -> list[BankAccountDB]:
    """
    Returns only the accounts owned by the specified user.
    """

    return cast(
        list[BankAccountDB],
        db.query(BankAccountDB)
        .filter(
            BankAccountDB.user_id == user_id,
            BankAccountDB.tenant_id == tenant_id,
        )
        .order_by(BankAccountDB.id.desc())
        .all(),
    )


# ==========================================================
# 4. GET ALL ACCOUNTS FOR A TENANT - ADMIN ONLY
# ==========================================================
def get_accounts_by_tenant(
    db: Session,
    tenant_id: int,
) -> list[BankAccountDB]:
    """
    Returns accounts belonging to a tenant
    across all its branches.

    Admin authorization must be enforced by the route.
    """

    return cast(
        list[BankAccountDB],
        db.query(BankAccountDB)
        .filter(
            BankAccountDB.tenant_id == tenant_id,
        )
        .order_by(BankAccountDB.id.desc())
        .all(),
    )


# ==========================================================
# 5. GET A SINGLE ACCOUNT BY ID
# ==========================================================
def get_account_by_id(
    db: Session,
    account_id: int,
) -> BankAccountDB | None:
    """
    Finds an account by ID and returns None if it does not exist.

    IMPORTANT:
    The calling route must verify account ownership
    or authorized admin access before returning account data.
    """

    return cast(
        BankAccountDB | None,
        db.query(BankAccountDB)
        .filter(
            BankAccountDB.id == account_id,
        )
        .first(),
    )


def set_account_frozen(
    db: Session,
    account_id: int,
    tenant_id: int,
    actor_user_id: int,
    is_frozen: bool,
) -> BankAccountDB | None:
    """Freeze or unfreeze an account and audit the change atomically."""
    try:
        account = cast(
            BankAccountDB | None,
            db.query(BankAccountDB)
            .filter(
                BankAccountDB.id == account_id,
                BankAccountDB.tenant_id == tenant_id,
            )
            .with_for_update()
            .first(),
        )
        if account is None:
            db.rollback()
            return None

        old_is_frozen = cast(bool, getattr(account, "is_frozen"))
        if old_is_frozen == is_frozen:
            db.commit()
            return account

        setattr(account, "is_frozen", is_frozen)
        db.add(
            AdminAuditLogDB(
                actor_user_id=actor_user_id,
                target_user_id=None,
                target_account_id=account_id,
                tenant_id=tenant_id,
                action="freeze_account" if is_frozen else "unfreeze_account",
                old_role=None,
                new_role=None,
                old_is_frozen=old_is_frozen,
                new_is_frozen=is_frozen,
            )
        )
        db.commit()
        db.refresh(account)
        return account
    except Exception as exc:
        db.rollback()
        raise RuntimeError("Unable to update account status") from exc
