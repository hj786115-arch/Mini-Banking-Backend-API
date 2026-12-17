import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.config.security import get_current_user
from app.config.settings import settings
from app.db.base import Base
from app.db.session import get_db
from app.models import (
    BranchDB,
    EmailOutboxDB,
    OTPDB,
    RefreshTokenDB,
    TenantDB,
    UserDB,
)
from app.schemas.auth import UserRegister
from app.services import auth_service
from app.services.email_service import process_pending_email_retries
from app.services.login_rate_limit import (
    EMAIL_MAX_ATTEMPTS,
    IP_MAX_ATTEMPTS,
    check_login_rate_limit,
    clear_email_login_failures,
    record_login_failure,
)
from app.services.otp_service import hash_otp
from app.config.security import hash_refresh_token
from app.main import app


class AuthLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        tenant = TenantDB(name="Test Bank", code="TEST")
        self.db.add(tenant)
        self.db.flush()
        branch = BranchDB(
            name="Test Branch",
            code="TEST-01",
            city="Test City",
            tenant_id=tenant.id,
        )
        self.db.add(branch)
        self.db.flush()
        self.user = UserDB(
            name="Test User",
            email="user@example.com",
            hashed_password="unused",
            role="user",
            is_verified=True,
            tenant_id=tenant.id,
            branch_id=branch.id,
        )
        self.db.add(self.user)
        self.db.commit()

    def tearDown(self) -> None:
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_refresh_rotation_replay_and_logout_revoke_session_access(self) -> None:
        initial = auth_service.create_user_token_pair(self.db, self.user)
        self.db.commit()
        original_record = (
            self.db.query(RefreshTokenDB)
            .filter(
                RefreshTokenDB.token_hash
                == hash_refresh_token(initial["refresh_token"])
            )
            .one()
        )

        rotated = auth_service.refresh_user_tokens(
            self.db,
            initial["refresh_token"],
        )
        rotated_record = (
            self.db.query(RefreshTokenDB)
            .filter(
                RefreshTokenDB.token_hash
                == hash_refresh_token(rotated["refresh_token"])
            )
            .one()
        )

        self.assertTrue(original_record.is_revoked)
        self.assertEqual(original_record.session_id, rotated_record.session_id)
        self.assertIs(
            get_current_user(initial["access_token"], self.db),
            self.user,
        )
        with self.assertRaises(ValueError):
            auth_service.refresh_user_tokens(
                self.db,
                initial["refresh_token"],
            )

        auth_service.logout_user(self.db, rotated["refresh_token"])
        with self.assertRaises(HTTPException) as error:
            get_current_user(rotated["access_token"], self.db)

        self.assertEqual(error.exception.status_code, 401)
        with self.assertRaises(ValueError):
            auth_service.refresh_user_tokens(
                self.db,
                rotated["refresh_token"],
            )

    def test_password_reset_revokes_every_refresh_and_access_session(self) -> None:
        first = auth_service.create_user_token_pair(self.db, self.user)
        second = auth_service.create_user_token_pair(self.db, self.user)
        self.db.add(
            OTPDB(
                user_id=self.user.id,
                otp_code=hash_otp("123456"),
                expires_at=(
                    datetime.now(timezone.utc)
                    + timedelta(minutes=5)
                ),
                is_used=False,
                purpose="password_reset",
                attempts=0,
            )
        )
        self.db.commit()

        with patch(
            "app.services.auth_service.get_password_hash",
            return_value="new-password-hash",
        ):
            auth_service.reset_user_password(
                self.db,
                "user@example.com",
                "123456",
                "new-password",
            )

        active_tokens = (
            self.db.query(RefreshTokenDB)
            .filter(
                RefreshTokenDB.user_id == self.user.id,
                RefreshTokenDB.is_revoked.is_(False),
            )
            .count()
        )
        self.assertEqual(active_tokens, 0)
        for token in (first, second):
            with self.assertRaises(HTTPException):
                get_current_user(token["access_token"], self.db)
            with self.assertRaises(ValueError):
                auth_service.refresh_user_tokens(
                    self.db,
                    token["refresh_token"],
                )

    def test_login_rate_limit_covers_email_and_ip_and_returns_retry_after(self) -> None:
        previous_overrides = app.dependency_overrides.copy()

        def override_get_db():
            yield self.db

        app.dependency_overrides[get_db] = override_get_db
        try:
            client = TestClient(app)
            headers = {"origin": settings.FRONTEND_URL}

            for _ in range(EMAIL_MAX_ATTEMPTS):
                response = client.post(
                    "/auth/login",
                    data={
                        "username": "blocked@example.com",
                        "password": "wrong",
                    },
                    headers=headers,
                )
                self.assertEqual(response.status_code, 401)

            blocked = client.post(
                "/auth/login",
                data={
                    "username": "blocked@example.com",
                    "password": "wrong",
                },
                headers=headers,
            )
            self.assertEqual(blocked.status_code, 429)
            self.assertGreater(int(blocked.headers["retry-after"]), 0)

            for attempt in range(IP_MAX_ATTEMPTS - EMAIL_MAX_ATTEMPTS):
                response = client.post(
                    "/auth/login",
                    data={
                        "username": f"other-{attempt}@example.com",
                        "password": "wrong",
                    },
                    headers=headers,
                )
                self.assertEqual(response.status_code, 401)

            ip_blocked = client.post(
                "/auth/login",
                data={
                    "username": "last@example.com",
                    "password": "wrong",
                },
                headers=headers,
            )
            self.assertEqual(ip_blocked.status_code, 429)
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous_overrides)

    def test_email_bucket_reset_does_not_clear_ip_bucket(self) -> None:
        for attempt in range(IP_MAX_ATTEMPTS):
            record_login_failure(
                self.db,
                f"ip-attempt-{attempt}@example.com",
                "192.0.2.25",
            )
            self.db.commit()

        clear_email_login_failures(self.db, "user@example.com")
        self.db.commit()

        self.assertIsNone(
            check_login_rate_limit(
                self.db,
                "user@example.com",
                "198.51.100.40",
            )
        )
        self.assertIsNotNone(
            check_login_rate_limit(
                self.db,
                "someone-else@example.com",
                "192.0.2.25",
            )
        )

    def test_registration_commit_failure_does_not_send_otp(self) -> None:
        user_data = UserRegister(
            name="New Applicant",
            email="commit-failure@example.com",
            password="SecurePass123!",
            branch_id=1,
        )

        def fail_before_commit(session: Session) -> None:
            self.assertIs(session, self.db)
            raise RuntimeError("Simulated commit failure")

        event.listen(self.db, "before_commit", fail_before_commit)
        try:
            with patch("app.services.auth_service.send_otp_email") as send_email:
                with self.assertRaises(RuntimeError):
                    auth_service.register_user(self.db, user_data)
                send_email.assert_not_called()
        finally:
            event.remove(self.db, "before_commit", fail_before_commit)

        self.assertIsNone(
            self.db.query(UserDB)
            .filter(UserDB.email == "commit-failure@example.com")
            .first()
        )

    def test_signup_email_failure_leaves_committed_user_and_otp(self) -> None:
        user_data = UserRegister(
            name="New Applicant",
            email="delivery-failure@example.com",
            password="SecurePass123!",
            branch_id=1,
        )

        def fail_after_checking_commit(
            email: str,
            otp_code: str,
            purpose: str,
        ) -> bool:
            with Session(self.engine) as verification_db:
                committed_user = (
                    verification_db.query(UserDB)
                    .filter(UserDB.email == email)
                    .first()
                )
                if committed_user is None:
                    raise AssertionError("User was not committed before email send")
                self.assertEqual(
                    verification_db.query(OTPDB)
                    .filter(
                        OTPDB.user_id == committed_user.id,
                        OTPDB.purpose == purpose,
                    )
                    .count(),
                    1,
                )
            self.assertEqual(len(otp_code), 6)
            return False

        with patch(
            "app.services.auth_service.send_otp_email",
            side_effect=fail_after_checking_commit,
        ):
            with self.assertRaisesRegex(
                auth_service.OtpEmailDeliveryPending,
                "queued for retry",
            ):
                auth_service.register_user(self.db, user_data)

        persisted_user = (
            self.db.query(UserDB)
            .filter(UserDB.email == user_data.email)
            .first()
        )
        if persisted_user is None:
            raise AssertionError("User registration did not persist")
        self.assertEqual(
            self.db.query(EmailOutboxDB)
            .filter(
                EmailOutboxDB.user_id == persisted_user.id,
                EmailOutboxDB.purpose == "signup",
                EmailOutboxDB.status == "pending",
            )
            .count(),
            1,
        )

    def test_email_retry_does_not_send_signup_otp_to_verified_user(self) -> None:
        outbox_item = EmailOutboxDB(
            user_id=self.user.id,
            receiver_email=self.user.email,
            purpose="signup",
            status="pending",
            attempts=0,
            next_attempt_at=datetime.now(timezone.utc),
        )
        self.db.add(outbox_item)
        self.db.commit()

        with patch("app.services.email_service.send_otp_email") as send_email:
            sent_count = process_pending_email_retries(self.db)

        self.assertEqual(sent_count, 0)
        send_email.assert_not_called()
        self.db.refresh(outbox_item)
        self.assertEqual(outbox_item.status, "failed")
        self.assertEqual(
            outbox_item.last_error_type,
            "AccountAlreadyVerified",
        )


if __name__ == "__main__":
    unittest.main()
