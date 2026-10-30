"""Ollama AI Provider implementation for local/hosted inference."""

import json
import logging
import re
from typing import Any, Dict, List, Optional, Type
import httpx
from pydantic import BaseModel, ValidationError
from app.ai.providers.base import AIProvider
from app.config import get_settings

logger = logging.getLogger(__name__)


class OllamaProvider(AIProvider):
    """Ollama AI Provider communicating with local/containerized Ollama server."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        default_model: Optional[str] = None,
        timeout_seconds: float = 60.0,
    ):
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.default_model = default_model or settings.ollama_model
        self.timeout = timeout_seconds

    async def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
    ) -> str:
        """Generate unstructured text response using Ollama /api/generate."""
        target_model = model or self.default_model
        payload = {
            "model": target_model,
            "prompt": prompt,
            "stream": False,
        }
        if system_prompt:
            payload["system"] = system_prompt

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(f"{self.base_url}/api/generate", json=payload)
                response.raise_for_status()
                data = response.json()
                return data.get("response", "").strip()
            except Exception as e:
                logger.error(f"Ollama generate_text error: {e}")
                raise RuntimeError(f"Ollama generation failed: {e}")

    async def generate_json(
        self,
        prompt: str,
        response_schema: Type[BaseModel],
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
    ) -> BaseModel:
        """Generate structured response validated against a Pydantic schema using json format."""
        target_model = model or self.default_model
        schema_json = json.dumps(response_schema.model_json_schema(), indent=2)

        enhanced_system = (
            (system_prompt or "")
            + f"\n\nYou MUST reply with valid JSON conforming strictly to this JSON Schema:\n{schema_json}\nDo not include code fences or extra conversational text."
        )

        payload = {
            "model": target_model,
            "prompt": prompt,
            "system": enhanced_system,
            "format": "json",
            "stream": False,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(f"{self.base_url}/api/generate", json=payload)
                response.raise_for_status()
                data = response.json()
                raw_text = data.get("response", "").strip()

                # Extract JSON string if wrapped in markdown block
                json_str = raw_text
                match = re.search(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", raw_text, re.DOTALL)
                if match:
                    json_str = match.group(1)

                parsed_dict = json.loads(json_str)
                return response_schema.model_validate(parsed_dict)
            except (ValidationError, json.JSONDecodeError) as val_err:
                logger.warning(f"Ollama JSON validation failed: {val_err}. Retrying once...")
                # Simple fallback retry with stricter prompt
                retry_prompt = prompt + "\n\nCRITICAL: Respond ONLY with a valid JSON object matching the requested schema."
                payload["prompt"] = retry_prompt
                response = await client.post(f"{self.base_url}/api/generate", json=payload)
                response.raise_for_status()
                raw_text = response.json().get("response", "").strip()
                match = re.search(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", raw_text, re.DOTALL)
                if match:
                    raw_text = match.group(1)
                parsed_dict = json.loads(raw_text)
                return response_schema.model_validate(parsed_dict)
            except Exception as e:
                logger.error(f"Ollama generate_json error: {e}")
                raise RuntimeError(f"Ollama JSON generation failed: {e}")

    async def health_check(self) -> Dict[str, Any]:
        """Check connection status and available models on Ollama server."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                if resp.status_code == 200:
                    models_data = resp.json().get("models", [])
                    model_names = [m.get("name") for m in models_data]
                    is_available = any(self.default_model in name for name in model_names) or len(model_names) > 0
                    return {
                        "provider": "ollama",
                        "status": "HEALTHY" if is_available else "DEGRADED",
                        "configured_model": self.default_model,
                        "model_available": is_available,
                        "available_models": model_names,
                        "url": self.base_url,
                    }
                else:
                    return {
                        "provider": "ollama",
                        "status": "DEGRADED",
                        "configured_model": self.default_model,
                        "model_available": False,
                        "available_models": [],
                        "error": f"HTTP {resp.status_code}",
                    }
        except Exception as e:
            return {
                "provider": "ollama",
                "status": "UNAVAILABLE",
                "configured_model": self.default_model,
                "model_available": False,
                "available_models": [],
                "error": str(e),
            }

    async def list_models(self) -> List[str]:
        """Get list of installed Ollama models."""
        health = await self.health_check()
        return health.get("available_models", [])
