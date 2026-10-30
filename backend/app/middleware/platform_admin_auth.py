"""Platform Operator Admin Authorization Middleware."""

import logging
from fastapi import Depends, HTTPException, status
from app.middleware.tenant import get_current_user_from_header
from app.models.models import User

logger = logging.getLogger(__name__)


async def require_platform_admin(
    user: User = Depends(get_current_user_from_header),
) -> User:
    """Verify authenticated user is a platform operator administrator."""
    if not getattr(user, "is_platform_admin", False):
        logger.warning(f"[PlatformAdminAuth] Unauthorized platform admin access attempt by user {user.id} ({user.email}).")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Platform Administrator privileges required.",
        )
    return user
