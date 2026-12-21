"""Production Liveness & Readiness Health Endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check():
    """Health check endpoint required for platform infrastructure monitoring."""
    return {"status": "healthy"}


@router.get("/health/live")
async def liveness_check():
    """Liveness check: process is running and responding."""
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness_check(db: AsyncSession = Depends(get_db)):
    """Readiness check: verify live database connectivity."""
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database not ready: {exc}",
        )
    return {"status": "ready", "database": "ok"}
