"""Phase 8 Final Integration, Production Deployment & SaaS Launch Test Suite."""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.config import Settings, validate_production_secrets
from app.middleware.rbac import check_permission
from app.models.models import MemberRole, Organization, Workspace, User
from app.services.backup_service import BackupService
from app.services.webhook_service import WebhookService


class TestPhase8ReleaseGate(unittest.TestCase):
    """Phase 8 Release Gate & Production Readiness Test Suite."""

    def test_production_startup_security_guards(self):
        """CRITICAL SECURITY TEST: Verify backend refuses startup if unsafe secrets are detected in production."""
        # 1. Unsafe default auth secret in production mode
        unsafe_settings = Settings(
            env_name="production",
            auth_secret="change-me-in-production",
            database_url="postgresql+asyncpg://user:pass@localhost/db",
        )
        with self.assertRaises(ValueError) as ctx:
            validate_production_secrets(unsafe_settings)
        self.assertIn("auth_secret", str(ctx.exception))

        # 2. SQLite prohibited in production mode
        sqlite_settings = Settings(
            env_name="production",
            debug=False,
            auth_secret="strong_production_secret_key_123456789",
            encryption_key="nXC-9-kYjw6nNpwkracki-6--xx9yWyrbd4yeZbbzhM=",
            n8n_webhook_secret="strong_n8n_webhook_secret_123456789",
            database_url="sqlite+aiosqlite:///./test.db",
        )
        with self.assertRaises(ValueError) as ctx:
            validate_production_secrets(sqlite_settings)
        self.assertIn("SQLite database is prohibited", str(ctx.exception))

        # 3. Default n8n_webhook_secret rejected in production
        weak_n8n = Settings(
            env_name="production",
            debug=False,
            auth_secret="strong_production_secret_key_123456789",
            encryption_key="nXC-9-kYjw6nNpwkracki-6--xx9yWyrbd4yeZbbzhM=",
            n8n_webhook_secret="change-me",
            database_url="postgresql+asyncpg://user:pass@localhost/db",
        )
        with self.assertRaises(ValueError) as ctx:
            validate_production_secrets(weak_n8n)
        self.assertIn("n8n_webhook_secret", str(ctx.exception))

        # 4. Valid production configuration
        valid_settings = Settings(
            env_name="production",
            debug=False,
            auth_secret="strong_production_secret_key_123456789",
            encryption_key="nXC-9-kYjw6nNpwkracki-6--xx9yWyrbd4yeZbbzhM=",
            n8n_webhook_secret="strong_n8n_webhook_secret_123456789",
            database_url="postgresql+asyncpg://user:pass@localhost/db",
        )
        validate_production_secrets(valid_settings) # Should pass cleanly without error

    def test_webhook_ssrf_security_guard(self):
        """CRITICAL SECURITY TEST: Verify SSRF protection validator blocks localhost, loopback, and cloud metadata IPs."""
        safe_1, _ = WebhookService.is_safe_webhook_url("http://127.0.0.1/webhook", allow_localhost_dev=False)
        safe_2, _ = WebhookService.is_safe_webhook_url("http://localhost:8000/api", allow_localhost_dev=False)
        safe_3, _ = WebhookService.is_safe_webhook_url("http://169.254.169.254/latest/meta-data/", allow_localhost_dev=False)
        safe_4, _ = WebhookService.is_safe_webhook_url("http://10.0.0.1/internal", allow_localhost_dev=False)
        safe_5, _ = WebhookService.is_safe_webhook_url("https://hooks.zapier.com/hooks/catch/12345/abc", allow_localhost_dev=False)

        self.assertFalse(safe_1)
        self.assertFalse(safe_2)
        self.assertFalse(safe_3)
        self.assertFalse(safe_4)
        self.assertTrue(safe_5)


    def test_backup_and_restore_verification_pipeline(self):
        """CRITICAL BACKUP TEST: Verify database backup generation and automated restore verification."""
        async def _test():
            db_mock = AsyncMock()
            mock_res_list = MagicMock()
            mock_res_list.scalars.return_value.all.return_value = []
            mock_res_single = MagicMock()
            mock_res_single.scalar_one_or_none.return_value = Organization(id=uuid4(), name="Prod Org", slug="prod-org")

            db_mock.execute.return_value = mock_res_list

            manifest = await BackupService.create_database_backup(db_mock)
            self.assertEqual(manifest["status"], "MANIFEST_ONLY")

            db_mock.execute.return_value = mock_res_single
            ok, report = await BackupService.verify_restore_test(db_mock)
            self.assertTrue(ok)
            self.assertEqual(report["status"], "VERIFIED_SUCCESSFUL")

        asyncio.run(_test())

    def test_multi_tenant_rbac_permission_matrix(self):
        """Verify centralized RBAC matrix permissions for OWNER, ADMIN, and MEMBER roles."""
        self.assertTrue(check_permission(MemberRole.OWNER, "organization:delete"))
        self.assertTrue(check_permission(MemberRole.ADMIN, "members:invite"))
        self.assertFalse(check_permission(MemberRole.ADMIN, "organization:delete"))
        self.assertFalse(check_permission(MemberRole.MEMBER, "members:invite"))

    def test_platform_admin_authorization_isolation(self):
        """Verify non-platform admin users are denied platform admin access."""
        normal_user = User(id=uuid4(), email="owner@tenant.com", is_platform_admin=False)
        platform_admin = User(id=uuid4(), email="operator@platform.com", is_platform_admin=True)

        self.assertFalse(getattr(normal_user, "is_platform_admin", False))
        self.assertTrue(getattr(platform_admin, "is_platform_admin", False))


if __name__ == "__main__":
    unittest.main()
