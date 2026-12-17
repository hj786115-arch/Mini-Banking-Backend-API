import unittest
from unittest.mock import patch

from app.services.email_service import send_otp_email


class EmailDeliveryTests(unittest.TestCase):
    @patch("app.services.email_service.settings")
    def test_console_delivery_does_not_require_smtp(self, settings_mock) -> None:
        settings_mock.EMAIL_MODE = "console"
        settings_mock.ENVIRONMENT = "development"

        self.assertTrue(
            send_otp_email(
                "user@example.com",
                "123456",
                purpose="signup",
            )
        )

    def test_invalid_otp_format_is_rejected(self) -> None:
        self.assertFalse(
            send_otp_email(
                "user@example.com",
                "not-an-otp",
                purpose="signup",
            )
        )


if __name__ == "__main__":
    unittest.main()
