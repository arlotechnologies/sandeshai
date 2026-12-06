"""Public open/click tracking endpoints. No auth: every URL carries an HMAC-signed token."""

import logging
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.email_events import record_engagement
from app.utils.tracking import pixel_bytes, read_token

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/t", tags=["Tracking"])

_NO_CACHE = {"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache"}


@router.get("/o/{token}")
async def open_pixel(token: str, request: Request, db: AsyncSession = Depends(get_db)):
    """1x1 transparent GIF. Always answers with the image so a bad token reveals nothing."""
    parsed = read_token(token[:-4] if token.endswith(".gif") else token)
    if parsed:
        try:
            from uuid import UUID
            await record_engagement(db, UUID(parsed[0]), "opened", user_agent=request.headers.get("user-agent", ""))
        except Exception:
            logger.exception("open tracking failed")
    return Response(content=pixel_bytes(), media_type="image/gif", headers=_NO_CACHE)


@router.get("/c/{token}")
async def click_redirect(token: str, request: Request, db: AsyncSession = Depends(get_db)):
    """Record the click, then redirect to the URL that was signed into the token (never a caller-supplied one)."""
    parsed = read_token(token)
    if not parsed or not parsed[2] or urlparse(parsed[2]).scheme not in ("http", "https"):
        raise HTTPException(status_code=404, detail="Link not found")
    email_id, _ws, url = parsed
    try:
        from uuid import UUID
        await record_engagement(db, UUID(email_id), "clicked", url=url, user_agent=request.headers.get("user-agent", ""))
    except Exception:
        logger.exception("click tracking failed")  # never strand the recipient on an error page
    return RedirectResponse(url, status_code=302, headers=_NO_CACHE)
