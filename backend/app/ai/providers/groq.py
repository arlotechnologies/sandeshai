"""Groq Cloud AI Provider implementation for high-speed server-side inference."""

import json
import logging
import re
from typing import Any, Dict, List, Optional, Type
from pydantic import BaseModel, ValidationError

try:
    from groq import AsyncGroq, GroqError, RateLimitError, APIConnectionError, APIStatusError
    HAS_GROQ_SDK = True
except ImportError:
    HAS_GROQ_SDK = False

from app.ai.providers.base import AIProvider
from app.config import get_settings

logger = logging.getLogger(__name__)


class GroqProvider(AIProvider):
    """Groq AI Provider communicating securely with Groq Cloud API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        default_model: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.groq_api_key
        self.default_model = default_model or settings.groq_model or "llama-3.3-70b-versatile"
        self.timeout = timeout_seconds or settings.groq_timeout_seconds
        self.max_retries = settings.groq_max_retries

        if HAS_GROQ_SDK and self.api_key:
            self.client = AsyncGroq(
                api_key=self.api_key,
                timeout=self.timeout,
                max_retries=self.max_retries,
            )
        else:
            self.client = None

    def is_configured(self) -> bool:
        """Return True if GROQ_API_KEY is configured and SDK is installed."""
        return bool(self.client and self.api_key)

    async def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
    ) -> str:
        """Generate unstructured text response using Groq chat completions."""
        if not self.is_configured():
            logger.warning("[GroqProvider] GROQ_API_KEY not configured. Falling back to notice.")
            raise ValueError("AI_NOT_CONFIGURED: GROQ_API_KEY is missing in server environment.")

        target_model = model or self.default_model
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await self.client.chat.completions.create(
                model=target_model,
                messages=messages,
                temperature=0.7,
            )
            content = response.choices[0].message.content or ""
            return content.strip()
        except RateLimitError as e:
            logger.error(f"[GroqProvider] Rate limit reached: {e}")
            raise ValueError("AI_RATE_LIMITED: Groq API rate limit reached. Please try again shortly.") from e
        except Exception as e:
            logger.error(f"[GroqProvider] Groq API error: {e}")
            raise ValueError(f"AI_PROVIDER_ERROR: {str(e)}") from e

    async def chat_with_tools(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        model: Optional[str] = None,
        temperature: float = 0.2,
    ) -> Dict[str, Any]:
        """One chat-completion turn with native function calling.

        Returns {"content": str, "tool_calls": [{"id","name","arguments"}], "message": <assistant
        message dict ready to append to the conversation>}.
        """
        if not self.is_configured():
            raise ValueError("AI_NOT_CONFIGURED: GROQ_API_KEY is missing in server environment.")

        kwargs: Dict[str, Any] = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        try:
            response = await self.client.chat.completions.create(**kwargs)
        except RateLimitError as e:
            raise ValueError("AI_RATE_LIMITED: Groq API rate limit reached. Please try again shortly.") from e
        except Exception as e:
            logger.error(f"[GroqProvider] Tool-calling request failed: {e}")
            raise ValueError(f"AI_PROVIDER_ERROR: {str(e)}") from e

        msg = response.choices[0].message
        calls = [
            {"id": tc.id, "name": tc.function.name, "arguments": tc.function.arguments or "{}"}
            for tc in (msg.tool_calls or [])
        ]
        assistant_message: Dict[str, Any] = {"role": "assistant", "content": msg.content or ""}
        if calls:
            assistant_message["tool_calls"] = [
                {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}}
                for c in calls
            ]
        return {"content": (msg.content or "").strip(), "tool_calls": calls, "message": assistant_message}

    async def generate_json(
        self,
        prompt: str,
        response_schema: Type[BaseModel],
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
    ) -> BaseModel:
        """Generate structured response validated against a Pydantic schema."""
        if not self.is_configured():
            raise ValueError("AI_NOT_CONFIGURED: GROQ_API_KEY is missing in server environment.")

        target_model = model or self.default_model

        # Build schema instruction
        schema_json = json.dumps(response_schema.model_json_schema(), indent=2)
        json_instruction = (
            f"You MUST respond ONLY with valid JSON matching this exact JSON Schema:\n{schema_json}\n"
            "Do NOT include any markdown codeblock formatting, intro text, or extra explanation."
        )

        effective_system = (system_prompt + "\n\n" + json_instruction) if system_prompt else json_instruction
        messages = [
            {"role": "system", "content": effective_system},
            {"role": "user", "content": prompt},
        ]

        try:
            response = await self.client.chat.completions.create(
                model=target_model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.2,
            )
            raw_content = response.choices[0].message.content or "{}"
            
            # Clean markdown wrappers if present
            cleaned = re.sub(r"^```json\s*", "", raw_content.strip(), flags=re.IGNORECASE)
            cleaned = re.sub(r"\s*```$", "", cleaned)

            parsed_data = json.loads(cleaned)
            return response_schema.model_validate(parsed_data)
        except RateLimitError as e:
            logger.error(f"[GroqProvider] Rate limit reached during JSON generation: {e}")
            raise ValueError("AI_RATE_LIMITED: Groq API rate limit reached. Please try again shortly.") from e
        except (json.JSONDecodeError, ValidationError) as e:
            logger.error(f"[GroqProvider] Validation error parsing Groq JSON: {e}")
            raise ValueError(f"AI_INVALID_RESPONSE: Failed to validate model output: {e}") from e
        except Exception as e:
            logger.error(f"[GroqProvider] Groq API error: {e}")
            raise ValueError(f"AI_PROVIDER_ERROR: {str(e)}") from e

    async def health_check(self) -> Dict[str, Any]:
        """Perform health check and return Groq status info."""
        if not self.is_configured():
            return {
                "provider": "groq",
                "status": "NOT_CONFIGURED",
                "configured_model": self.default_model,
                "api_key_set": False,
                "message": "GROQ_API_KEY environment variable is not set on the server.",
            }

        return {
            "provider": "groq",
            "status": "HEALTHY",
            "configured_model": self.default_model,
            "api_key_set": True,
            "timeout_seconds": self.timeout,
        }

    async def list_models(self) -> List[str]:
        """Get list of supported Groq models."""
        return [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "mixtral-8x7b-32768",
            "gemma2-9b-it",
        ]
