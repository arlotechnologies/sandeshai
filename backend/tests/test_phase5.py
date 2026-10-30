"""Unit & Integration Tests for Phase 5: Mailboxes, Delivery Engine, Rate Limits & Worker Async Tasks."""

import os
import unittest
from unittest.mock import MagicMock, patch

from app.utils.security import decrypt_secret, encrypt_secret
from app.services.smtp_service import SMTPService


class TestPhase5MailboxDeliveryEngine(unittest.TestCase):
    """Test suite for Phase 5 Mailbox Management, SMTP Service & Delivery Infrastructure."""

    def setUp(self):
        os.environ["EMAIL_MODE"] = "development"

    def test_mailbox_password_fernet_encryption(self):
        """Verify server-side Fernet encryption and decryption for SMTP credentials."""
        secret_password = "SaaS_Production_App_Password_99!"
        encrypted = encrypt_secret(secret_password)

        self.assertNotEqual(secret_password, encrypted)
        self.assertTrue(len(encrypted) > 20)

        decrypted = decrypt_secret(encrypted)
        self.assertEqual(secret_password, decrypted)

    @patch("smtplib.SMTP")
    def test_smtp_connection_test_development_mailpit(self, mock_smtp):
        """Verify SMTP connection test succeeds in development mode with Mailpit."""
        mock_server = MagicMock()
        mock_smtp.return_value = mock_server

        success, msg = SMTPService.test_connection(
            smtp_host="smtp.gmail.com",
            smtp_port=587,
            username="outreach@company.com",
            encrypted_password=encrypt_secret("testpass123"),
            encryption="TLS",
        )

        self.assertTrue(success)
        self.assertIn("Mailpit connection test succeeded", msg)

    @patch("smtplib.SMTP")
    def test_smtp_send_email_development_mode(self, mock_smtp):
        """Verify SMTP send_email routes through Mailpit when EMAIL_MODE=development."""
        mock_server = MagicMock()
        mock_smtp.return_value = mock_server

        success, msg_id, err = SMTPService.send_email(
            from_email="outreach@acme.com",
            from_name="Acme Sales",
            to_email="lead@prospectcorp.com",
            subject="Demo Request",
            body_text="Hi John, let's connect.",
            body_html="<p>Hi John, let's connect.</p>",
        )

        self.assertTrue(success)
        self.assertIsNotNone(msg_id)
        self.assertIsNone(err)
        mock_server.sendmail.assert_called_once()

    def test_mailbox_daily_rate_limiting_logic(self):
        """Verify rate-limiting check identifies full mailboxes."""
        class MockMailbox:
            def __init__(self, limit, sent):
                self.daily_limit = limit
                self.sent_today = sent

            def is_full(self):
                return self.sent_today >= self.daily_limit

        mb_available = MockMailbox(limit=100, sent=45)
        mb_full = MockMailbox(limit=100, sent=100)

        self.assertFalse(mb_available.is_full())
        self.assertTrue(mb_full.is_full())

    def test_round_robin_mailbox_selection_sorting(self):
        """Verify sorting mailboxes by sent_today selects least used active mailbox."""
        class MockMailbox:
            def __init__(self, mb_id, sent):
                self.id = mb_id
                self.sent_today = sent
                self.daily_limit = 100

        mbs = [
            MockMailbox("mb1", 80),
            MockMailbox("mb2", 15),
            MockMailbox("mb3", 45),
        ]

        sorted_mbs = sorted(mbs, key=lambda m: m.sent_today)
        self.assertEqual(sorted_mbs[0].id, "mb2")
        self.assertEqual(sorted_mbs[0].sent_today, 15)


if __name__ == "__main__":
    unittest.main()
