"""Arlo Auth Backend Verification & Provisioning Service.

Implements the exact specification documented at https://auth.arlotechnologies.in/docs:
  * RS256 `at+jwt` access token verification via environment JWKS
    (`{ARLO_API_URL}/api/v1/environments/{ARLO_CLIENT_ID}/.well-known/jwks.json`),
    cached for 5 minutes with automatic single refetch on unknown `kid`.
  * Live session verification / HS512 fallback via Server API
    (`POST /api/v1/server/tokens/verify` with `ARLO_SECRET_KEY`) and/or `GET /api/v1/auth/me`.
  * Idempotent local `User` + default `Organization` + `Workspace` provisioning on first login.
"""

import logging
import time
import uuid
from typing import Any, Dict, Optional, Tuple

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.models import MemberRole, Organization, OrganizationMember, User, Workspace

logger = logging.getLogger(__name__)

JWKS_CACHE_TTL_SECONDS = 300.0
_jwks_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}


class ArloAuthError(Exception):
    """Raised when an Arlo Auth token cannot be verified."""


class ArloAuthService:
    """Verifies Arlo Auth access tokens and maps them to Sandesh AI tenant users."""

    @staticmethod
    def is_configured() -> bool:
        s = get_settings()
        return bool((s.arlo_api_url or "").strip() and (s.arlo_client_id or "").strip())

    @staticmethod
    def base_url() -> str:
        return (get_settings().arlo_api_url or "").strip().rstrip("/")

    @staticmethod
    def issuer() -> str:
        s = get_settings()
        return f"{ArloAuthService.base_url()}/api/v1/environments/{(s.arlo_client_id or '').strip()}"

    @staticmethod
    def jwks_url() -> str:
        return f"{ArloAuthService.issuer()}/.well-known/jwks.json"

    @staticmethod
    def clear_jwks_cache() -> None:
        _jwks_cache.clear()

    @classmethod
    async def _fetch_jwks(cls, force_refresh: bool = False) -> Dict[str, Any]:
        url = cls.jwks_url()
        now = time.monotonic()
        cached = _jwks_cache.get(url)
        if not force_refresh and cached and (now - cached[0]) < JWKS_CACHE_TTL_SECONDS:
            return cached[1]
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(url)
            if res.status_code != 200:
                raise ArloAuthError(f"Failed to fetch Arlo JWKS (HTTP {res.status_code})")
            jwks = res.json()
        keys_by_kid = {
            k["kid"]: k
            for k in (jwks.get("keys") or [])
            if isinstance(k, dict) and k.get("kid")
        }
        _jwks_cache[url] = (now, keys_by_kid)
        return keys_by_kid

    @classmethod
    async def _verify_rs256_jwks(cls, token: str, header: Dict[str, Any]) -> Dict[str, Any]:
        s = get_settings()
        kid = header.get("kid")
        if header.get("typ") not in (None, "at+jwt", "JWT"):
            raise ArloAuthError(f"Unexpected Arlo token typ: {header.get('typ')}")
        if not kid:
            raise ArloAuthError("Arlo RS256 token missing 'kid' header")

        keys = await cls._fetch_jwks(force_refresh=False)
        jwk = keys.get(kid)
        if jwk is None:
            # Key rotation: refetch once on unknown kid
            keys = await cls._fetch_jwks(force_refresh=True)
            jwk = keys.get(kid)
        if jwk is None:
            raise ArloAuthError("Signing key not found in Arlo JWKS")

        public_key = RSAAlgorithm.from_jwk(jwk)
        try:
            claims = jwt.decode(
                token,
                public_key,
                algorithms=["RS256"],
                issuer=cls.issuer(),
                audience=(s.arlo_client_id or "").strip(),
                leeway=30,
                options={"require": ["sub", "sid", "exp"]},
            )
            return claims
        except jwt.InvalidTokenError as exc:
            raise ArloAuthError(f"Invalid Arlo RS256 token: {exc}") from exc

    @classmethod
    async def verify_via_server_api(cls, token: str) -> Optional[Dict[str, Any]]:
        """Verify live session via POST /api/v1/server/tokens/verify (requires ARLO_SECRET_KEY)."""
        secret = (get_settings().arlo_secret_key or "").strip()
        if not secret:
            return None
        url = f"{cls.base_url()}/api/v1/server/tokens/verify"
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                url,
                headers={"Authorization": f"Bearer {secret}", "Content-Type": "application/json"},
                json={"token": token},
            )
            if res.status_code != 200:
                raise ArloAuthError(f"Arlo server token verify failed (HTTP {res.status_code})")
            data = res.json()
        if not data.get("active"):
            raise ArloAuthError(f"Arlo token inactive: {data.get('reason') or 'revoked'}")
        return data.get("claims") or {}

    @classmethod
    async def fetch_me(cls, token: str) -> Dict[str, Any]:
        """Resolve signed-in user directly from GET /api/v1/auth/me (checks live session revocation)."""
        url = f"{cls.base_url()}/api/v1/auth/me"
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(url, headers={"Authorization": f"Bearer {token}"})
            if res.status_code != 200:
                raise ArloAuthError(f"Arlo /me rejected token (HTTP {res.status_code})")
            data = res.json()
        if not isinstance(data, dict) or not (data.get("id") or data.get("sub")):
            raise ArloAuthError("Arlo /me returned unexpected payload")
        return data

    @classmethod
    async def verify_access_token(cls, token: str, check_revocation: bool = False) -> Dict[str, Any]:
        """Verify an Arlo Auth access token and return normalized identity `{sub, email, email_verified, name, sid}`."""
        if not cls.is_configured():
            raise ArloAuthError("Arlo Auth is not configured (set ARLO_API_URL and ARLO_CLIENT_ID).")

        try:
            header = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError as exc:
            raise ArloAuthError("Malformed JWT header") from exc

        alg = (header.get("alg") or "").upper()
        claims: Dict[str, Any] = {}

        if check_revocation and (get_settings().arlo_secret_key or "").strip():
            server_claims = await cls.verify_via_server_api(token)
            if server_claims is not None:
                claims = server_claims
        elif alg == "RS256" and get_settings().arlo_jwks_verify:
            claims = await cls._verify_rs256_jwks(token, header)
        elif (get_settings().arlo_secret_key or "").strip():
            server_claims = await cls.verify_via_server_api(token)
            if server_claims is not None:
                claims = server_claims
        else:
            # HS512 or no server key: ask Arlo /me directly (validates signature + live session)
            me = await cls.fetch_me(token)
            return {
                "sub": str(me.get("id") or me.get("sub")),
                "email": (me.get("email") or "").strip().lower(),
                "email_verified": bool(me.get("email_verified", False)),
                "name": me.get("name") or me.get("display_name") or "",
                "sid": me.get("session_id") or me.get("sid"),
            }

        sub = str(claims.get("sub") or claims.get("id") or "")
        email = (claims.get("email") or "").strip().lower()
        name = claims.get("name") or ""
        email_verified = bool(claims.get("email_verified", True))

        return {
            "sub": sub,
            "email": email,
            "email_verified": email_verified,
            "name": name,
            "sid": claims.get("sid"),
        }

    @classmethod
    async def get_or_provision_user(
        cls,
        db: AsyncSession,
        identity: Dict[str, Any],
        bearer_token: Optional[str] = None,
    ) -> User:
        """Look up existing local User by external_auth_id or email; auto-provision User + Org + Workspace if new."""
        sub = str(identity.get("sub") or "").strip()
        email = (identity.get("email") or "").strip().lower()

        user: Optional[User] = None
        if sub:
            user = (
                await db.execute(select(User).where(User.external_auth_id == sub))
            ).scalar_one_or_none()

        if not user and not email and bearer_token and cls.is_configured():
            # RS256 access tokens intentionally carry sub/sid without email; hydrate via /me once on first sight
            me = await cls.fetch_me(bearer_token)
            email = (me.get("email") or "").strip().lower()
            identity = {
                **identity,
                "email": email,
                "email_verified": bool(me.get("email_verified", True)),
                "name": me.get("name") or me.get("display_name") or identity.get("name") or "",
            }

        if not user and email:
            user = (
                await db.execute(select(User).where(func.lower(User.email) == email))
            ).scalar_one_or_none()

        if user:
            changed = False
            if sub and user.external_auth_id != sub:
                user.external_auth_id = sub
                changed = True
            if user.auth_provider != "arlo":
                user.auth_provider = "arlo"
                changed = True
            if identity.get("email_verified") and not user.is_verified:
                user.is_verified = True
                changed = True
            if changed:
                await db.commit()
                await db.refresh(user)
            return user

        if not email:
            raise ArloAuthError("Cannot provision user: Arlo identity has no email address.")

        display_name = (identity.get("name") or email.split("@")[0] or "User").strip()
        user = User(
            name=display_name,
            email=email,
            hashed_password=None,
            is_active=True,
            is_verified=bool(identity.get("email_verified", True)),
            auth_provider="arlo",
            external_auth_id=sub or None,
        )
        db.add(user)
        await db.flush()

        slug_base = display_name.lower().replace(" ", "-").replace(".", "-")[:32] or "workspace"
        org = Organization(
            name=f"{display_name}'s Team",
            slug=f"{slug_base}-{uuid.uuid4().hex[:6]}",
        )
        db.add(org)
        await db.flush()

        db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=MemberRole.OWNER))
        db.add(Workspace(organization_id=org.id, name="Primary Workspace", slug="primary"))
        await db.commit()
        await db.refresh(user)
        return user
