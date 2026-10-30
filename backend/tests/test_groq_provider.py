"""Unit tests for Groq AI Provider implementation & security isolation."""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from pydantic import BaseModel, Field

from app.ai.providers.groq import GroqProvider
from app.ai.provider import AIProviderFactory


class SampleSchema(BaseModel):
    summary: str = Field(..., description="Brief summary")
    score: int = Field(..., description="Fit score out of 100")


class TestGroqProvider(unittest.TestCase):
    """Test suite for Groq AI Provider integration."""

    def test_provider_initialization_defaults(self):
        """Verify default model configuration and settings resolution."""
        provider = GroqProvider(api_key="", default_model="llama-3.3-70b-versatile")
        self.assertFalse(provider.is_configured())
        self.assertEqual(provider.default_model, "llama-3.3-70b-versatile")

    def test_missing_api_key_raises_not_configured(self):
        """Verify provider raises AI_NOT_CONFIGURED error when GROQ_API_KEY is missing."""
        provider = GroqProvider(api_key="")

        async def _test():
            with self.assertRaises(ValueError) as ctx:
                await provider.generate_text("Test prompt")
            self.assertIn("AI_NOT_CONFIGURED", str(ctx.exception))

            with self.assertRaises(ValueError) as ctx2:
                await provider.generate_json("Test prompt", SampleSchema)
            self.assertIn("AI_NOT_CONFIGURED", str(ctx2.exception))

        asyncio.run(_test())

    def test_health_check_unconfigured(self):
        """Verify health check returns NOT_CONFIGURED when API key is missing."""
        provider = GroqProvider(api_key="")

        async def _test():
            res = await provider.health_check()
            self.assertEqual(res["provider"], "groq")
            self.assertEqual(res["status"], "NOT_CONFIGURED")
            self.assertFalse(res["api_key_set"])

        asyncio.run(_test())

    @patch("app.ai.providers.groq.AsyncGroq")
    def test_generate_text_mocked_success(self, mock_async_groq):
        """Verify text generation using mocked Groq client."""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="Mocked Groq Response text."))
        ]

        # Setup async return
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
        mock_async_groq.return_value = mock_client

        provider = GroqProvider(api_key="gsk_mock_test_key_12345")
        provider.client = mock_client

        async def _test():
            res = await provider.generate_text("Hello Groq")
            self.assertEqual(res, "Mocked Groq Response text.")
            mock_client.chat.completions.create.assert_called_once()

        asyncio.run(_test())

    @patch("app.ai.providers.groq.AsyncGroq")
    def test_generate_json_mocked_success(self, mock_async_groq):
        """Verify structured JSON output validation using mocked Groq client."""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content='{"summary": "High ICP fit", "score": 95}'))
        ]

        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
        mock_async_groq.return_value = mock_client

        provider = GroqProvider(api_key="gsk_mock_test_key_12345")
        provider.client = mock_client

        async def _test():
            result = await provider.generate_json("Analyze lead", response_schema=SampleSchema)
            self.assertIsInstance(result, SampleSchema)
            self.assertEqual(result.summary, "High ICP fit")
            self.assertEqual(result.score, 95)

        asyncio.run(_test())

    def test_factory_returns_groq(self):
        """Verify AIProviderFactory returns GroqProvider."""
        provider = AIProviderFactory.get_provider()
        self.assertIsInstance(provider, GroqProvider)
