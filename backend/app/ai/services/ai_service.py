"""Central AI Service Manager — Provider resolution, caching, and usage logging."""

import hashlib
import json
import logging
import time
from typing import Any, Dict, Optional, Type
from uuid import UUID
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.ai.providers.base import AIProvider
from app.ai.providers.groq import GroqProvider
from app.config import get_settings
from app.models.models import AIGeneration

logger = logging.getLogger(__name__)


class AIServiceManager:
    """Central AI Orchestrator executing server-side AI requests via Groq."""

    def __init__(self, provider: Optional[AIProvider] = None):
        self.provider = provider or GroqProvider()
        self.settings = get_settings()

    @staticmethod
    def generate_input_hash(data: Dict[str, Any]) -> str:
        """Create a deterministic SHA-256 fingerprint hash of input payload."""
        serialized = json.dumps(data, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    async def execute_task(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        task_type: str,
        prompt: str,
        response_schema: Type[BaseModel],
        system_prompt: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        prompt_version: Optional[str] = None,
        input_data: Optional[Dict[str, Any]] = None,
    ) -> BaseModel:
        """
        Execute AI task through GroqProvider with Pydantic output validation and operational logging.
        """
        start_time = time.time()
        input_hash = self.generate_input_hash(input_data or {"prompt": prompt})
        model_name = self.settings.groq_model or "llama-3.3-70b-versatile"

        try:
            result = await self.provider.generate_json(
                prompt=prompt,
                response_schema=response_schema,
                system_prompt=system_prompt,
                model=model_name,
            )
            latency = int((time.time() - start_time) * 1000)

            # Log operational metadata
            log_entry = AIGeneration(
                workspace_id=workspace_id,
                user_id=user_id,
                task_type=task_type,
                entity_type=entity_type,
                entity_id=entity_id,
                provider="groq",
                model=model_name,
                prompt_version=prompt_version,
                input_hash=input_hash,
                status="SUCCESS",
                latency_ms=latency,
            )
            db.add(log_entry)
            await db.commit()

            return result

        except Exception as e:
            latency = int((time.time() - start_time) * 1000)
            logger.error(f"AI task {task_type} failed: {e}")

            log_entry = AIGeneration(
                workspace_id=workspace_id,
                user_id=user_id,
                task_type=task_type,
                entity_type=entity_type,
                entity_id=entity_id,
                provider="groq",
                model=model_name,
                prompt_version=prompt_version,
                input_hash=input_hash,
                status="FAILED",
                latency_ms=latency,
            )
            db.add(log_entry)
            await db.commit()

            raise e
