import hashlib
import hmac
import json
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from typing import cast
from time import time
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.config.security import get_current_admin, get_current_user
from app.config.settings import settings
from app.db.session import get_db
from app.models import BranchDB, TenantDB, UserDB
from app.models.admin_audit import AdminAuditLogDB
from app.models.account import BankAccountDB
from app.models.transaction import TransactionDB
from app.schemas.transaction import TransactionResponse
from app.services import account_service
from app.services.transaction_service import (
    IdempotencyConflict,
    transfer_money,
)
from app.main import app


class AccountTransactionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant = TenantDB(name="Test Bank", code="TEST")
        self.db.add(self.tenant)
        self.db.flush()
        self.tenant_id = cast(int, getattr(self.tenant, "id"))
        self.branch = BranchDB(
            name="Test Branch",
            code="TEST-01",
            city="Test City",
            tenant_id=self.tenant_id,
        )
        self.db.add(self.branch)
        self.db.flush()
        self.branch_id = cast(int, getattr(self.branch, "id"))
        self.user = UserDB(
            name="Test User",
            email="user@example.com",
            hashed_password="unused",
            role="user",
            is_verified=True,
            tenant_id=self.tenant_id,
            branch_id=self.branch_id,
        )
        self.db.add(self.user)
        self.db.flush()
        self.admin = UserDB(
            name="Test Admin",
            email="admin@example.com",
            hashed_password="unused",
            role="admin",
            is_verified=True,
            tenant_id=self.tenant_id,
            branch_id=self.branch_id,
        )
        self.db.add(self.admin)
        self.db.flush()
        self.user_id = cast(int, getattr(self.user, "id"))
        self.source = self._account("100000000001", Decimal("100.00"))
        self.destination = self._account("100000000002", Decimal("5.00"))
        self.source_id = cast(int, getattr(self.source, "id"))
        self.destination_id = cast(int, getattr(self.destination, "id"))
        self.db.commit()

    def tearDown(self) -> None:
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def _account(self, number: str, balance: Decimal) -> BankAccountDB:
        account = BankAccountDB(
            account_number=number,
            account_type="savings",
            balance=balance,
            user_id=self.user_id,
            tenant_id=self.tenant_id,
            branch_id=self.branch_id,
        )
        self.db.add(account)
        self.db.flush()
        return account

    def test_transfer_retry_with_same_key_does_not_debit_twice(self) -> None:
        first = transfer_money(
            self.db,
            self.source_id,
            self.destination_id,
            Decimal("10.00"),
            self.tenant_id,
            self.user_id,
            "request-key-00000001",
        )
        retry = transfer_money(
            self.db,
            self.source_id,
            self.destination_id,
            Decimal("10.00"),
            self.tenant_id,
            self.user_id,
            "request-key-00000001",
        )

        self.assertEqual(first.id, retry.id)
        self.assertEqual(self.source.balance, Decimal("90.00"))
        self.assertEqual(self.destination.balance, Decimal("15.00"))
        self.assertEqual(self.db.query(TransactionDB).count(), 1)

    def test_naive_transaction_created_at_is_serialized_as_utc(self) -> None:
        transaction = TransactionResponse.model_validate(
            {
                "id": 1,
                "from_account_id": 1,
                "to_account_id": 2,
                "amount": "10.00",
                "transaction_type": "transfer",
                "status": "success",
                "reversal_of_transaction_id": None,
                "tenant_id": 1,
                "from_branch_id": 1,
                "to_branch_id": 1,
                "payment_channel": "internal",
                "currency": "PKR",
                "external_reference": None,
                "fee": "0.00",
                "exchange_rate": None,
                "created_at": datetime(2026, 1, 1, 12, 0, 0),
            }
        )

        self.assertEqual(
            transaction.created_at.utcoffset(),
            timedelta(0),
        )

    def test_reusing_key_with_different_amount_is_rejected(self) -> None:
        transfer_money(
            self.db,
            self.source_id,
            self.destination_id,
            Decimal("10.00"),
            self.tenant_id,
            self.user_id,
            "request-key-00000002",
        )

        with self.assertRaises(IdempotencyConflict):
            transfer_money(
                self.db,
                self.source_id,
                self.destination_id,
                Decimal("20.00"),
                self.tenant_id,
                self.user_id,
                "request-key-00000002",
            )

        self.db.refresh(self.source)
        self.db.refresh(self.destination)
        self.assertEqual(self.source.balance, Decimal("90.00"))
        self.assertEqual(self.destination.balance, Decimal("15.00"))
        self.assertEqual(self.db.query(TransactionDB).count(), 1)

    def test_failed_transfer_rolls_back_both_balances(self) -> None:
        with self.assertRaisesRegex(ValueError, "Insufficient balance"):
            transfer_money(
                self.db,
                self.source_id,
                self.destination_id,
                Decimal("101.00"),
                self.tenant_id,
                self.user_id,
                "request-key-00000003",
            )

        self.db.refresh(self.source)
        self.db.refresh(self.destination)
        self.assertEqual(self.source.balance, Decimal("100.00"))
        self.assertEqual(self.destination.balance, Decimal("5.00"))
        self.assertEqual(self.db.query(TransactionDB).count(), 0)

    def test_transfer_cannot_cross_tenant_boundary(self) -> None:
        other_tenant = TenantDB(name="Other Bank", code="OTHER")
        self.db.add(other_tenant)
        self.db.flush()
        other_tenant_id = cast(int, getattr(other_tenant, "id"))
        other_branch = BranchDB(
            name="Other Branch",
            code="OTHER-01",
            city="Other City",
            tenant_id=other_tenant_id,
        )
        self.db.add(other_branch)
        self.db.flush()
        other_branch_id = cast(int, getattr(other_branch, "id"))
        other_user = UserDB(
            name="Other User",
            email="other@example.com",
            hashed_password="unused",
            role="user",
            is_verified=True,
            tenant_id=other_tenant_id,
            branch_id=other_branch_id,
        )
        self.db.add(other_user)
        self.db.flush()
        other_account = BankAccountDB(
            account_number="100000000003",
            account_type="savings",
            balance=Decimal("10.00"),
            user_id=cast(int, getattr(other_user, "id")),
            tenant_id=other_tenant_id,
            branch_id=other_branch_id,
        )
        self.db.add(other_account)
        self.db.commit()

        with self.assertRaisesRegex(ValueError, "tenant"):
            transfer_money(
                self.db,
                self.source_id,
                cast(int, getattr(other_account, "id")),
                Decimal("10.00"),
                self.tenant_id,
                self.user_id,
                "request-key-cross-tenant",
            )

        self.db.refresh(self.source)
        self.db.refresh(other_account)
        self.assertEqual(self.source.balance, Decimal("100.00"))
        self.assertEqual(other_account.balance, Decimal("10.00"))
        self.assertEqual(self.db.query(TransactionDB).count(), 0)

    def test_user_account_list_is_tenant_scoped(self) -> None:
        other_tenant = TenantDB(name="Other Bank", code="OTHER")
        self.db.add(other_tenant)
        self.db.flush()
        other_branch = BranchDB(
            name="Other Branch",
            code="OTHER-01",
            city="Other City",
            tenant_id=cast(int, getattr(other_tenant, "id")),
        )
        self.db.add(other_branch)
        self.db.flush()
        mismatched_account = BankAccountDB(
            account_number="100000000004",
            account_type="savings",
            balance=Decimal("10.00"),
            user_id=self.user_id,
            tenant_id=cast(int, getattr(other_tenant, "id")),
            branch_id=cast(int, getattr(other_branch, "id")),
        )
        self.db.add(mismatched_account)
        self.db.commit()

        accounts = account_service.get_accounts_by_user(
            self.db,
            self.user_id,
            self.tenant_id,
        )

        self.assertEqual(
            {cast(int, getattr(account, "id")) for account in accounts},
            {self.source_id, self.destination_id},
        )

    def test_create_account_rejects_duplicate_type_but_allows_other_type(self) -> None:
        previous_overrides = app.dependency_overrides.copy()

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_current_user] = lambda: self.user
        try:
            client = TestClient(app)
            duplicate_response = client.post(
                "/accounts/create",
                json={"account_type": "savings"},
            )
            other_type_response = client.post(
                "/accounts/create",
                json={"account_type": "current"},
            )
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous_overrides)

        self.assertEqual(duplicate_response.status_code, 400)
        self.assertEqual(
            duplicate_response.json()["detail"],
            "Maximum 1 account per type (Current/Savings) is allowed.",
        )
        self.assertEqual(other_type_response.status_code, 201)
        self.assertEqual(other_type_response.json()["account_type"], "current")

    def test_amount_precision_and_non_finite_values_are_rejected(self) -> None:
        for invalid_amount in (
            Decimal("0"),
            Decimal("1.001"),
            Decimal("NaN"),
            Decimal("Infinity"),
        ):
            with self.subTest(amount=invalid_amount):
                with self.assertRaises(ValueError):
                    transfer_money(
                        self.db,
                        self.source_id,
                        self.destination_id,
                        invalid_amount,
                        self.tenant_id,
                        self.user_id,
                        f"invalid-amount-{invalid_amount}",
                    )

        self.db.refresh(self.source)
        self.db.refresh(self.destination)
        self.assertEqual(self.source.balance, Decimal("100.00"))
        self.assertEqual(self.destination.balance, Decimal("5.00"))
        self.assertEqual(self.db.query(TransactionDB).count(), 0)

    def test_account_number_collision_retry_is_bounded(self) -> None:
        self._account("100000000000", Decimal("0.00"))
        self.db.commit()

        with patch(
            "app.services.account_service.secrets.randbelow",
            return_value=0,
        ) as generate_digit:
            with self.assertRaisesRegex(RuntimeError, "unique account number"):
                account_service.create_account(
                    self.db,
                    self.user,
                    "savings",
                )

        self.assertEqual(
            generate_digit.call_count,
            account_service.MAX_ACCOUNT_NUMBER_ATTEMPTS * 10,
        )
        self.assertEqual(self.db.query(BankAccountDB).count(), 3)

    def test_freezing_account_blocks_internal_transfer(self) -> None:
        account_service.set_account_frozen(
            self.db,
            self.source_id,
            self.tenant_id,
            cast(int, getattr(self.admin, "id")),
            True,
        )

        with self.assertRaisesRegex(ValueError, "Frozen accounts"):
            transfer_money(
                self.db,
                self.source_id,
                self.destination_id,
                Decimal("10.00"),
                self.tenant_id,
                self.user_id,
                "request-key-frozen-01",
            )

        self.db.refresh(self.source)
        self.db.refresh(self.destination)
        self.assertTrue(self.source.is_frozen)
        self.assertEqual(self.source.balance, Decimal("100.00"))
        self.assertEqual(self.destination.balance, Decimal("5.00"))
        self.assertEqual(self.db.query(TransactionDB).count(), 0)

    def test_admin_freeze_route_is_tenant_scoped(self) -> None:
        other_tenant = TenantDB(name="Other Bank", code="OTHER")
        self.db.add(other_tenant)
        self.db.flush()
        other_tenant_id = cast(int, getattr(other_tenant, "id"))
        other_branch = BranchDB(
            name="Other Branch",
            code="OTHER-01",
            city="Other City",
            tenant_id=other_tenant_id,
        )
        self.db.add(other_branch)
        self.db.flush()
        other_branch_id = cast(int, getattr(other_branch, "id"))
        other_user = UserDB(
            name="Other User",
            email="other@example.com",
            hashed_password="unused",
            role="user",
            is_verified=True,
            tenant_id=other_tenant_id,
            branch_id=other_branch_id,
        )
        self.db.add(other_user)
        self.db.flush()
        other_account = BankAccountDB(
            account_number="100000000003",
            account_type="savings",
            balance=Decimal("10.00"),
            user_id=cast(int, getattr(other_user, "id")),
            tenant_id=other_tenant_id,
            branch_id=other_branch_id,
        )
        self.db.add(other_account)
        self.db.commit()

        previous_overrides = app.dependency_overrides.copy()

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_current_admin] = lambda: self.admin
        try:
            client = TestClient(app)
            own_response = client.patch(
                f"/accounts/{self.source_id}/status",
                json={"is_frozen": True},
            )
            cross_tenant_response = client.patch(
                f"/accounts/{cast(int, getattr(other_account, 'id'))}/status",
                json={"is_frozen": True},
            )
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous_overrides)

        self.assertEqual(own_response.status_code, 200)
        self.assertTrue(own_response.json()["is_frozen"])
        self.assertEqual(cross_tenant_response.status_code, 404)
        audit_logs = self.db.query(AdminAuditLogDB).all()
        self.assertEqual(len(audit_logs), 1)
        self.assertEqual(
            audit_logs[0].actor_user_id,
            cast(int, getattr(self.admin, "id")),
        )
        self.assertIsNone(audit_logs[0].target_user_id)
        self.assertEqual(audit_logs[0].target_account_id, self.source_id)
        self.assertEqual(audit_logs[0].action, "freeze_account")
        self.assertFalse(audit_logs[0].old_is_frozen)
        self.assertTrue(audit_logs[0].new_is_frozen)

    def test_frozen_account_rejects_signed_provider_deposit(self) -> None:
        account_service.set_account_frozen(
            self.db,
            self.destination_id,
            self.tenant_id,
            cast(int, getattr(self.admin, "id")),
            True,
        )
        timestamp = str(int(time()))
        body = json.dumps(
            {
                "account_id": self.destination_id,
                "amount": "1.00",
                "event": "deposit.success",
                "provider_event_id": "freeze-test-event-01",
            },
            separators=(",", ":"),
        ).encode("utf-8")
        signature = "sha256=" + hmac.new(
            b"freeze-test-secret",
            timestamp.encode("utf-8") + b"." + body,
            hashlib.sha256,
        ).hexdigest()
        previous_overrides = app.dependency_overrides.copy()

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        try:
            with patch.object(
                settings,
                "PAYMENT_WEBHOOK_SECRET",
                "freeze-test-secret",
            ):
                response = TestClient(app).post(
                    "/webhooks/deposit",
                    content=body,
                    headers={
                        "X-Provider-Timestamp": timestamp,
                        "X-Provider-Signature": signature,
                    },
                )
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous_overrides)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.destination.balance, Decimal("5.00"))


if __name__ == "__main__":
    unittest.main()
