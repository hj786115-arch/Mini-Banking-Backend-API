import unittest
from unittest.mock import MagicMock, patch

from pydantic import ValidationError

from app.schemas.auth import ResetPasswordRequest, UserRegister
from app.schemas.user import UserCreate
from app.services import auth_service
from app.services.otp_service import hash_otp, verify_otp_hash


class OTPHashTests(unittest.TestCase):
    def test_hash_verifies_only_matching_otp(self) -> None:
        otp_hash = hash_otp("123456")

        self.assertNotEqual(otp_hash, "123456")
        self.assertTrue(verify_otp_hash("123456", otp_hash))
        self.assertFalse(verify_otp_hash("654321", otp_hash))

    def test_hash_uses_a_unique_salt(self) -> None:
        first_hash = hash_otp("123456")
        second_hash = hash_otp("123456")

        self.assertNotEqual(first_hash, second_hash)
        self.assertTrue(verify_otp_hash("123456", second_hash))

    def test_malformed_or_legacy_plaintext_hash_is_rejected(self) -> None:
        self.assertFalse(verify_otp_hash("123456", "123456"))
        self.assertFalse(verify_otp_hash("123456", "invalid$scrypt$hash"))

    def test_reset_password_rejects_passwords_over_bcrypt_byte_limit(self) -> None:
        with self.assertRaisesRegex(ValidationError, "72 UTF-8 bytes"):
            ResetPasswordRequest(
                email="user@example.com",
                otp_code="123456",
                new_password="a" * 73,
            )

        with self.assertRaisesRegex(ValidationError, "72 UTF-8 bytes"):
            ResetPasswordRequest(
                email="user@example.com",
                otp_code="123456",
                new_password="é" * 37,
            )

    def test_user_schemas_reject_whitespace_only_names(self) -> None:
        with self.assertRaises(ValidationError):
            UserCreate(name="  ", email="user@example.com")

        with self.assertRaises(ValidationError):
            UserRegister(
                name="  ",
                email="user@example.com",
                password="SecurePass123!",
                branch_id=1,
            )

    def test_signup_verification_rolls_back_when_user_is_missing(self) -> None:
        db = MagicMock()

        with patch(
            "app.services.auth_service.get_user_by_email",
            return_value=None,
        ) as get_user:
            with self.assertRaisesRegex(ValueError, "User not found"):
                auth_service.verify_user(
                    db,
                    "missing@example.com",
                    "123456",
                )

        get_user.assert_called_once_with(db, "missing@example.com")

        db.rollback.assert_called_once_with()

    def test_password_reset_rolls_back_when_user_is_missing(self) -> None:
        db = MagicMock()
        query = db.query.return_value
        query.filter.return_value.with_for_update.return_value.first.return_value = None

        with self.assertRaisesRegex(ValueError, "Invalid email or OTP"):
            auth_service.reset_user_password(
                db,
                "missing@example.com",
                "123456",
                "NewPassword123!",
            )

        db.rollback.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
