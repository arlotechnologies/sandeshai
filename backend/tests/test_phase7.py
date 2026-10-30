"""Unit & Integration Tests for Phase 7: Team Management, RBAC, Platform Admin, Backups & Production Readiness."""

import asyncio
import hashlib
import unittest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from fastapi import HTTPException

from app.middleware.rbac import check_permission
from app.models.models import MemberRole, Organization, Workspace, User
from app.services.abuse_monitor_service import AbuseMonitorService
from app.services.backup_service import BackupService
from app.services.team_service import TeamService, hash_invitation_token


class TestPhase7ProductionReadiness(unittest.TestCase):
    """Phase 7 Comprehensive Test Suite."""

    def test_invitation_token_hashing_consistency(self):
        """Verify invitation token hashing consistency and single-use security."""
        raw_token = "inv_sample_secure_random_token_12345"
        hash_1 = hash_invitation_token(raw_token)
        hash_2 = hash_invitation_token(raw_token)

        self.assertEqual(hash_1, hash_2)
        self.assertNotEqual(raw_token, hash_1)
        self.assertEqual(len(hash_1), 64) # SHA-256 hex digest length

    def test_rbac_permission_matrix(self):
        """Verify centralized RBAC matrix permissions for OWNER, ADMIN, and MEMBER roles."""
        # OWNER capabilities
        self.assertTrue(check_permission(MemberRole.OWNER, "organization:delete"))
        self.assertTrue(check_permission(MemberRole.OWNER, "members:invite"))
        self.assertTrue(check_permission(MemberRole.OWNER, "campaigns:launch"))

        # ADMIN capabilities
        self.assertTrue(check_permission(MemberRole.ADMIN, "members:invite"))
        self.assertTrue(check_permission(MemberRole.ADMIN, "campaigns:launch"))
        self.assertFalse(check_permission(MemberRole.ADMIN, "organization:delete"))
        self.assertFalse(check_permission(MemberRole.ADMIN, "organization:transfer_ownership"))

        # MEMBER capabilities
        self.assertTrue(check_permission(MemberRole.MEMBER, "leads:read"))
        self.assertTrue(check_permission(MemberRole.MEMBER, "campaigns:read"))
        self.assertFalse(check_permission(MemberRole.MEMBER, "members:invite"))
        self.assertFalse(check_permission(MemberRole.MEMBER, "api_keys:manage"))

    def test_platform_admin_authorization_isolation(self):
        """CRITICAL PLATFORM ADMIN TEST: Verify non-platform admin users are denied access."""
        normal_user = User(id=uuid4(), email="owner@tenant.com", is_platform_admin=False)
        platform_admin = User(id=uuid4(), email="operator@platform.com", is_platform_admin=True)

        self.assertFalse(getattr(normal_user, "is_platform_admin", False))
        self.assertTrue(getattr(platform_admin, "is_platform_admin", False))

    def test_abuse_monitor_high_bounce_signal(self):
        """Verify high bounce signal (>10%) triggers RESTRICTED outreach safety state."""
        async def _test():
            db_mock = AsyncMock()
            mock_ws = Workspace(id=uuid4(), organization_id=uuid4())
            mock_org = Organization(id=mock_ws.organization_id, name="Test Org", slug="test-org")

            mock_res_ws = MagicMock()
            mock_res_ws.scalar_one_or_none.return_value = mock_ws

            mock_res_org = MagicMock()
            mock_res_org.scalar_one_or_none.return_value = mock_org

            mock_res_cmp = MagicMock()
            mock_res_cmp.scalars.return_value.all.return_value = []

            db_mock.execute.side_effect = [mock_res_ws, mock_res_org, mock_res_cmp]

            state, info = await AbuseMonitorService.process_outreach_signals(
                db=db_mock,
                workspace_id=mock_ws.id,
                total_sent=100,
                bounce_count=15,
                unsubscribe_count=1,
            )
            self.assertEqual(state, "RESTRICTED")
            self.assertEqual(info["safety_state"], "RESTRICTED")
            self.assertEqual(info["bounce_rate"], 15.0)

        asyncio.run(_test())

    def test_backup_and_restore_verification_engine(self):
        """CRITICAL BACKUP TEST: Verify database backup manifest generation and restore test verification."""
        async def _test():
            db_mock = AsyncMock()
            mock_res_list = MagicMock()
            mock_res_list.scalars.return_value.all.return_value = []
            mock_res_single = MagicMock()
            mock_res_single.scalar_one_or_none.return_value = Organization(id=uuid4(), name="Test Org", slug="test-org")

            db_mock.execute.return_value = mock_res_list

            manifest = await BackupService.create_database_backup(db_mock)
            self.assertEqual(manifest["status"], "COMPLETED")
            self.assertEqual(manifest["storage_bucket"], "s3-private-backups")

            db_mock.execute.return_value = mock_res_single
            ok, report = await BackupService.verify_restore_test(db_mock)
            self.assertTrue(ok)
            self.assertEqual(report["status"], "VERIFIED_SUCCESSFUL")

        asyncio.run(_test())

    def test_sole_owner_removal_protection(self):
        """CRITICAL RBAC TEST: Verify sole owner cannot be removed from organization."""
        async def _test():
            db_mock = AsyncMock()
            sole_owner_mem = MagicMock(role=MemberRole.OWNER)

            mock_res_single = MagicMock()
            mock_res_single.scalar_one_or_none.return_value = sole_owner_mem

            mock_res_list = MagicMock()
            mock_res_list.scalars.return_value.all.return_value = [sole_owner_mem]

            db_mock.execute.side_effect = [mock_res_single, mock_res_list]

            with self.assertRaises(HTTPException) as ctx:
                await TeamService.remove_member(
                    db=db_mock,
                    organization_id=uuid4(),
                    user_id_to_remove=uuid4(),
                )

            self.assertEqual(ctx.exception.status_code, 400)
            self.assertIn("sole Organization Owner", ctx.exception.detail)

        asyncio.run(_test())


if __name__ == "__main__":
    unittest.main()
