"""
LLM Provider Factory.

Creates the appropriate provider based on API type configuration.
"""

from __future__ import annotations

from open_agent_sdk.providers.types import (
    ApiType,
    CreateMessageParams,
    CreateMessageResponse,
    LLMProvider,
    NormalizedContentBlock,
    NormalizedMessageParam,
    NormalizedResponseBlock,
    NormalizedTool,
    TokenUsageInfo,
)
from open_agent_sdk.providers.anthropic import AnthropicProvider
from open_agent_sdk.providers.openai import OpenAIProvider

__all__ = [
    "ApiType",
    "CreateMessageParams",
    "CreateMessageResponse",
    "LLMProvider",
    "NormalizedContentBlock",
    "NormalizedMessageParam",
    "NormalizedResponseBlock",
    "NormalizedTool",
    "TokenUsageInfo",
    "AnthropicProvider",
    "OpenAIProvider",
    "create_provider",
]


def create_provider(
    api_type: ApiType,
    *,
    api_key: str | None = None,
    base_url: str | None = None,
) -> AnthropicProvider | OpenAIProvider:
    """Create an LLM provider based on the API type.

    Args:
        api_type: 'anthropic-messages' or 'openai-completions'
        api_key: API credentials
        base_url: Optional base URL override
    """
    if api_type == "anthropic-messages":
        return AnthropicProvider(api_key=api_key, base_url=base_url)
    elif api_type == "openai-completions":
        return OpenAIProvider(api_key=api_key, base_url=base_url)
    else:
        raise ValueError(
            f"Unsupported API type: {api_type}. "
            "Use 'anthropic-messages' or 'openai-completions'."
        )
