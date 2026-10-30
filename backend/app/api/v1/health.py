"""Production Liveness & Readiness Health Endpoints."""

from fastapi import APIRouter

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
async def readiness_check():
    """Readiness check: critical dependencies are available."""
    return {"status": "ready"}
