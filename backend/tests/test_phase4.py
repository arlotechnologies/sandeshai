"""Unit & Integration Tests for Phase 4: Security, Unsubscribe, Mailbox Testing & Scheduler."""

import unittest
from app.utils.security import decrypt_secret, encrypt_secret
from app.utils.unsubscribe import generate_unsubscribe_token, verify_unsubscribe_token
from app.services.scheduler import CampaignSchedulerEngine


class TestPhase4Engine(unittest.TestCase):
    """Test suite for security encryption, unsubscribe token validation, and template rendering."""

    def test_fernet_credential_encryption(self):
        """Verify server-side Fernet encryption and decryption of SMTP passwords."""
        plain_password = "SuperSecretAppPassword123!"
        encrypted = encrypt_secret(plain_password)

        self.assertNotEqual(plain_password, encrypted)
        self.assertTrue(len(encrypted) > 20)

        decrypted = decrypt_secret(encrypted)
        self.assertEqual(plain_password, decrypted)

    def test_unsubscribe_token_tamper_proofing(self):
        """Verify HMAC-SHA256 signed unsubscribe tokens."""
        ws_id = "00000000-0000-0000-0000-000000000001"
        lead_id = "00000000-0000-0000-0000-000000000002"
        email = "prospect@targetcorp.com"

        token = generate_unsubscribe_token(ws_id, lead_id, email)
        self.assertIn(".", token)

        # Verify valid token
        res = verify_unsubscribe_token(token)
        self.assertIsNotNone(res)
        res_ws, res_lead, res_email = res
        self.assertEqual(res_ws, ws_id)
        self.assertEqual(res_lead, lead_id)
        self.assertEqual(res_email, email)

        # Verify tampered token fails
        tampered_token = token[:-2] + "xx"
        tampered_res = verify_unsubscribe_token(tampered_token)
        self.assertIsNone(tampered_res)

    def test_template_variable_substitution(self):
        """Verify safe template variable substitution with fallback values."""

        class MockLead:
            first_name = "Sarah"
            last_name = "Connor"
            full_name = "Sarah Connor"
            company_name = "Cyberdyne Systems"
            job_title = "VP of Operations"

        lead = MockLead()
        template = "Hi {{first_name}},\n\nSaw your role as {{job_title}} at {{company}}.\n\nBest,\n{{workspace_name}}"

        rendered = CampaignSchedulerEngine.render_template_variables(template, lead, workspace_name="Growth SaaS")

        self.assertIn("Hi Sarah", rendered)
        self.assertIn("VP of Operations", rendered)
        self.assertIn("Cyberdyne Systems", rendered)
        self.assertIn("Growth SaaS", rendered)
        self.assertNotIn("{{", rendered)


if __name__ == "__main__":
    unittest.main()
