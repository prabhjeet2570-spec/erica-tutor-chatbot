"""
Utilities for creating hot-swappable LLM callables.

This module follows the design documented in LLM_CONFIGURATION.md and
exposes a single factory that understands how to instantiate completion
functions for Ollama (local) and OpenRouter (remote) backends.
"""
from __future__ import annotations

import asyncio
import os
from typing import Any, Callable, Dict, List, Optional

import yaml

try:  # Optional dependency so we can run without ollama installed
    from ollama import AsyncClient as OllamaAsyncClient
    import ollama

    OLLAMA_AVAILABLE = True
except ImportError:  # pragma: no cover - optional dependency
    OLLAMA_AVAILABLE = False

try:  # Optional dependency for OpenRouter/OpenAI compatible APIs
    from openai import AsyncOpenAI
except ImportError:  # pragma: no cover - optional dependency
    AsyncOpenAI = None  # type: ignore[assignment]


MessageList = List[Dict[str, str]]
CompletionFunc = Callable[..., asyncio.Future]


class LLMFactory:
    """Factory that wires the configured LLM provider into nano-graphrag."""

    @staticmethod
    def load_config(config_path: str = "config.yaml") -> Dict[str, Any]:
        """Load YAML configuration and expand ${VAR_NAME} entries."""
        with open(config_path, "r", encoding="utf-8") as handle:
            config = yaml.safe_load(handle)
        return LLMFactory._substitute_env_vars(config)

    @staticmethod
    def _substitute_env_vars(config: Any) -> Any:
        """Recursively substitute environment variables in dictionaries/lists."""
        if isinstance(config, dict):
            return {k: LLMFactory._substitute_env_vars(v) for k, v in config.items()}
        if isinstance(config, list):
            return [LLMFactory._substitute_env_vars(item) for item in config]
        if isinstance(config, str) and config.startswith("${") and config.endswith("}"):
            return os.getenv(config[2:-1], "")
        return config

    @staticmethod
    def create_llm_func(config: Dict[str, Any]) -> Callable:
        """Instantiate a completion function based on the provider configuration."""
        provider = config["llm"]["provider"]
        llm_params = config.get("llm_params", {})

        if provider == "ollama":
            if not OLLAMA_AVAILABLE:
                raise ImportError(
                    "Ollama python package is not installed. "
                    "Install it or switch llm.provider in config.yaml."
                )
            return LLMFactory._create_ollama_func(config["llm"]["ollama"], llm_params)

        if provider == "openrouter":
            if AsyncOpenAI is None:
                raise ImportError(
                    "openai package is required for the OpenRouter provider. "
                    "Install it with `pip install openai`."
                )
            return LLMFactory._create_openrouter_func(
                config["llm"]["openrouter"], llm_params
            )

        raise ValueError(
            f"Unknown LLM provider '{provider}'. Supported providers: ollama, openrouter"
        )

    @staticmethod
    def _create_ollama_func(
        ollama_config: Dict[str, Any],
        llm_params: Dict[str, Any],
    ) -> Callable:
        """Create an async completion function backed by Ollama."""
        base_url = ollama_config["base_url"]
        model = ollama_config["model"]
        client = OllamaAsyncClient(host=base_url)

        async def _ollama_complete(
            prompt: str,
            system_prompt: Optional[str] = None,
            history_messages: Optional[MessageList] = None,
            **kwargs: Any,
        ) -> str:
            history = history_messages or []
            params = {**llm_params, **kwargs}
            messages: MessageList = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.extend(history)
            messages.append({"role": "user", "content": prompt})

            response = await client.chat(
                model=model,
                messages=messages,
                options={
                    "temperature": params.get("temperature", 0.7),
                    "num_ctx": params.get("max_tokens", 4096),
                },
            )
            return response["message"]["content"]

        return _ollama_complete

    @staticmethod
    def _create_openrouter_func(
        openrouter_config: Dict[str, Any],
        llm_params: Dict[str, Any],
    ) -> Callable:
        """Create an async completion function backed by OpenRouter."""
        api_key = openrouter_config.get("api_key") or os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError(
                "OpenRouter API key is missing. "
                "Set OPENROUTER_API_KEY or provide it in config.yaml."
            )

        client = AsyncOpenAI(  # type: ignore[arg-type]
            base_url=openrouter_config["base_url"],
            api_key=api_key,
        )
        model = openrouter_config["model"]
        timeout = openrouter_config.get("timeout", 60)
        max_retries = openrouter_config.get("max_retries", 3)

        async def _openrouter_complete(
            prompt: str,
            system_prompt: Optional[str] = None,
            history_messages: Optional[MessageList] = None,
            **kwargs: Any,
        ) -> str:
            history = history_messages or []
            params = {**llm_params, **kwargs}
            messages: MessageList = []

            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.extend(history)
            messages.append({"role": "user", "content": prompt})

            attempt = 0
            last_error: Optional[Exception] = None
            while True:
                try:
                    response = await asyncio.wait_for(
                        client.chat.completions.create(
                            model=model,
                            messages=messages,
                            temperature=params.get("temperature", 0.7),
                            max_tokens=params.get("max_tokens", 4096),
                            top_p=params.get("top_p", 0.9),
                        ),
                        timeout=timeout,
                    )
                    return response.choices[0].message.content or ""
                except asyncio.TimeoutError as exc:
                    last_error = exc
                    attempt += 1
                except Exception as exc:  # pragma: no cover - network errors
                    last_error = exc
                    attempt += 1

                if attempt >= max_retries:
                    if last_error is not None:
                        raise last_error
                    raise RuntimeError("OpenRouter request failed without details")
                await asyncio.sleep(2**attempt)

        return _openrouter_complete
