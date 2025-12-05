from __future__ import annotations

import asyncio
import os
from typing import Any, Callable, Dict, List, Optional

import yaml
from openai import AsyncOpenAI


MessageList = List[Dict[str, str]]
CompletionFunc = Callable[..., asyncio.Future]


def load_config(config_path: str = "config.yaml") -> Dict[str, Any]:
    """Load YAML configuration and expand ${VAR_NAME} entries."""
    with open(config_path, "r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    return _substitute_env_vars(config)


def _substitute_env_vars(config: Any) -> Any:
    """Recursively substitute environment variables in dictionaries/lists."""
    if isinstance(config, dict):
        return {k: _substitute_env_vars(v) for k, v in config.items()}
    if isinstance(config, list):
        return [_substitute_env_vars(item) for item in config]
    if isinstance(config, str) and config.startswith("${") and config.endswith("}"):
        return os.getenv(config[2:-1], "")
    return config


def create_llm_func(config: Dict[str, Any]) -> Callable:
    """
    Create an async completion function using OpenRouter.
    
    Args:
        config: Configuration dictionary containing llm.openrouter settings
        
    Returns:
        Async completion function compatible with nano-graphrag
    """
    openrouter_config = config["llm"]["openrouter"]
    llm_params = config.get("llm_params", {})
    
    api_key = openrouter_config.get("api_key") or os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError(
            "OpenRouter API key is missing. "
            "Set OPENROUTER_API_KEY or provide it in config.yaml."
        )

    client = AsyncOpenAI(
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
        """Complete a prompt using OpenRouter."""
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
            except Exception as exc:
                last_error = exc
                attempt += 1

            if attempt >= max_retries:
                if last_error is not None:
                    raise last_error
                raise RuntimeError("OpenRouter request failed without details")
            await asyncio.sleep(2**attempt)

    return _openrouter_complete
