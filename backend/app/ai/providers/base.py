"""Abstract AI Provider base interface for multi-tenant AI Outreach SaaS."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type
from pydantic import BaseModel


class AIProvider(ABC):
    """Abstract AI Provider base class."""

    @abstractmethod
    async def generate_text(self, prompt: str, system_prompt: Optional[str] = None, model: Optional[str] = None) -> str:
        """Generate unstructured raw text response."""
        pass

    @abstractmethod
    async def generate_json(
        self,
        prompt: str,
        response_schema: Type[BaseModel],
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
    ) -> BaseModel:
        """Generate structured response validated against a Pydantic schema."""
        pass

    @abstractmethod
    async def health_check(self) -> Dict[str, Any]:
        """Perform health check and return provider status info."""
        pass

    @abstractmethod
    async def list_models(self) -> List[str]:
        """List available models for this provider."""
        pass
