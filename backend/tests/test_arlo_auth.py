"""Unit tests for Arlo Auth backend verification, JWKS key rotation, Server API, /me fallback,
tenant provisioning, middleware integration, and /auth/config + /auth/arlo/sync routes.
"""

import base64
import json
import os
import tempfile
import time
import unittest
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models.models import Organization, OrganizationMember, User, Workspace
from app.services.arlo_auth_service import ArloAuthError, ArloAuthService


def _b64u_int(val: int) -> str:
    b = val.to_bytes((val.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _gen_rsa_jwk(kid: str):
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub_nums = priv.public_key().public_numbers()
    pem = priv.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    jwk = {"kty": "RSA", "kid": kid, "use": "sig", "alg": "RS256", "n": _b64u_int(pub_nums.n), "e": _b64u_int(pub_nums.e)}
    return pem, jwk


class ArloAuthTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp.name}", connect_args={"timeout": 60})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

        self.settings = get_settings()
        self._saved = (
            self.settings.auth_provider,
            self.settings.arlo_api_url,
            self.settings.arlo_client_id,
            self.settings.arlo_secret_key,
            self.settings.arlo_jwks_verify,
        )
        self.settings.auth_provider = "both"
        self.settings.arlo_api_url = "https://auth.example.test"
        self.settings.arlo_client_id = "arlo_pub_test123"
        self.settings.arlo_secret_key = ""
        self.settings.arlo_jwks_verify = True
        ArloAuthService.clear_jwks_cache()

        async def override_db():
            async with self.maker() as s:
                yield s

        app.dependency_overrides[get_db] = override_db
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        app.dependency_overrides.pop(get_db, None)
        ArloAuthService.clear_jwks_cache()
        (
            self.settings.auth_provider,
            self.settings.arlo_api_url,
            self.settings.arlo_client_id,
            self.settings.arlo_secret_key,
            self.settings.arlo_jwks_verify,
        ) = self._saved
        await self.engine.dispose()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def _sign_rs256(self, pem, kid="k1", sub="arlo_u_1", sid="sid_1", iss=None, aud=None, typ="at+jwt", extra=None):
        now = int(time.time())
        payload = {
            "sub": sub,
            "sid": sid,
            "jti": uuid.uuid4().hex,
            "iss": iss or ArloAuthService.issuer(),
            "aud": aud or self.settings.arlo_client_id,
            "iat": now,
            "nbf": now,
            "exp": now + 900,
            **(extra or {}),
        }
        return jwt.encode(payload, pem, algorithm="RS256", headers={"kid": kid, "typ": typ})

    async def test_auth_config_does_not_leak_secret_key(self):
        self.settings.arlo_secret_key = "arlo_sk_topsecret"
        r = await self.client.get("/api/v1/auth/config")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertTrue(body["arlo_enabled"])
        self.assertEqual(body["arlo_client_id"], "arlo_pub_test123")
        self.assertNotIn("topsecret", json.dumps(body))

    async def test_rs256_jwks_verification_rotation_and_sync_provisioning(self):
        pem1, jwk1 = _gen_rsa_jwk("kid-1")
        pem2, jwk2 = _gen_rsa_jwk("kid-2")
        fetch_calls = {"n": 0}

        async def fake_fetch(force_refresh=False):
            fetch_calls["n"] += 1
            return {"kid-1": jwk1} if not force_refresh else {"kid-1": jwk1, "kid-2": jwk2}

        tok1 = self._sign_rs256(pem1, kid="kid-1", sub="arlo_user_42")
        tok_rotated = self._sign_rs256(pem2, kid="kid-2", sub="arlo_user_42")
        tok_bad_aud = self._sign_rs256(pem1, kid="kid-1", aud="wrong_client")
        tok_bad_iss = self._sign_rs256(pem1, kid="kid-1", iss="https://evil.test/env")

        with patch.object(ArloAuthService, "_fetch_jwks", side_effect=fake_fetch), \
             patch.object(ArloAuthService, "fetch_me", new=AsyncMock(return_value={"id": "arlo_user_42", "email": "alice@arlo.test", "email_verified": True, "name": "Alice"})):
            # 1. Valid sync provisions User + Org + Workspace
            r1 = await self.client.post("/api/v1/auth/arlo/sync", headers={"Authorization": f"Bearer {tok1}"})
            self.assertEqual(r1.status_code, 200, r1.text)
            d1 = r1.json()
            self.assertEqual(d1["user"]["email"], "alice@arlo.test")
            self.assertEqual(d1["user"]["auth_provider"], "arlo")
            self.assertIsNotNone(d1["organization_id"])
            self.assertIsNotNone(d1["workspace_id"])

            # 2. Key rotation (unknown kid-2 triggers forced JWKS refresh once) + idempotent lookup by external_auth_id
            r2 = await self.client.post("/api/v1/auth/arlo/sync", headers={"Authorization": f"Bearer {tok_rotated}"})
            self.assertEqual(r2.status_code, 200, r2.text)
            self.assertEqual(r2.json()["workspace_id"], d1["workspace_id"])
            self.assertGreaterEqual(fetch_calls["n"], 2)

            # 3. Wrong audience / issuer must fail with 401
            self.assertEqual((await self.client.post("/api/v1/auth/arlo/sync", headers={"Authorization": f"Bearer {tok_bad_aud}"})).status_code, 401)
            self.assertEqual((await self.client.post("/api/v1/auth/arlo/sync", headers={"Authorization": f"Bearer {tok_bad_iss}"})).status_code, 401)

        async with self.maker() as db:
            self.assertEqual((await db.execute(select(func.count(User.id)))).scalar(), 1)
            self.assertEqual((await db.execute(select(func.count(Organization.id)))).scalar(), 1)
            self.assertEqual((await db.execute(select(func.count(OrganizationMember.id)))).scalar(), 1)
            self.assertEqual((await db.execute(select(func.count(Workspace.id)))).scalar(), 1)

    async def test_server_api_verification_and_revocation(self):
        self.settings.arlo_secret_key = "arlo_sk_live"
        tok = jwt.encode({"sub": "u99", "exp": int(time.time()) + 600}, "hs512-secret", algorithm="HS512")

        mock_resp_active = MagicMock(status_code=200)
        mock_resp_active.json.return_value = {"active": True, "claims": {"sub": "u99", "email": "s@arlo.test", "email_verified": True}}
        mock_resp_revoked = MagicMock(status_code=200)
        mock_resp_revoked.json.return_value = {"active": False, "reason": "session_inactive"}

        with patch("app.services.arlo_auth_service.httpx.AsyncClient.post", new=AsyncMock(return_value=mock_resp_active)):
            ident = await ArloAuthService.verify_access_token(tok, check_revocation=True)
            self.assertEqual((ident["sub"], ident["email"]), ("u99", "s@arlo.test"))

        with patch("app.services.arlo_auth_service.httpx.AsyncClient.post", new=AsyncMock(return_value=mock_resp_revoked)):
            with self.assertRaises(ArloAuthError):
                await ArloAuthService.verify_access_token(tok, check_revocation=True)

    async def test_hs512_falls_back_to_me_endpoint(self):
        tok = jwt.encode({"sub": "u77", "exp": int(time.time()) + 600}, "hs512-secret", algorithm="HS512")
        with patch.object(ArloAuthService, "fetch_me", new=AsyncMock(return_value={"id": "u77", "email": "bob@arlo.test", "email_verified": True, "name": "Bob"})):
            ident = await ArloAuthService.verify_access_token(tok)
            self.assertEqual((ident["sub"], ident["email"], ident["name"]), ("u77", "bob@arlo.test", "Bob"))


if __name__ == "__main__":
    unittest.main()
