"""AI Provider Factory Module — Groq Cloud Inference Routing."""

from typing import Optional
from app.ai.providers.groq import GroqProvider


class AIProviderFactory:
    """Factory for server-side AI Providers (Groq)."""

    @staticmethod
    def get_provider(api_key: Optional[str] = None, model: Optional[str] = None) -> GroqProvider:
        """Instantiate configured Groq provider."""
        return GroqProvider(api_key=api_key, default_model=model)

    @staticmethod
    async def get_health_status():
        """Get AI engine health status (Groq)."""
        provider = GroqProvider()
        return await provider.health_check()
