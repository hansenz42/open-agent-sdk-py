"""
Anthropic Messages API Provider.

Wraps the anthropic SDK client. Since our internal format is
Anthropic-like, this is mostly a thin pass-through.
"""

from __future__ import annotations

from typing import Any

import anthropic

from open_agent_sdk.providers.types import (
    ApiType,
    CreateMessageParams,
    CreateMessageResponse,
    NormalizedResponseBlock,
    TokenUsageInfo,
)


class AnthropicProvider:
    """LLM provider for Anthropic Messages API."""

    def __init__(
        self, *, api_key: str | None = None, base_url: str | None = None
    ) -> None:
        self._client = anthropic.AsyncAnthropic(
            api_key=api_key,
            base_url=base_url,
        )

    @property
    def api_type(self) -> ApiType:
        return "anthropic-messages"

    @property
    def client(self) -> anthropic.AsyncAnthropic:
        """Expose the raw client for compaction and other uses."""
        return self._client

    async def create_message(
        self, params: CreateMessageParams
    ) -> CreateMessageResponse:
        request_params: dict[str, Any] = {
            "model": params.model,
            "max_tokens": params.max_tokens,
            "system": params.system,
            "messages": (
                [m.model_dump() for m in params.messages] if params.messages else []
            ),
        }

        if params.tools:
            request_params["tools"] = [t.model_dump() for t in params.tools]

        # Add extended thinking if configured
        if (
            params.thinking
            and params.thinking.get("type") == "enabled"
            and params.thinking.get("budget_tokens")
        ):
            request_params["thinking"] = {
                "type": "enabled",
                "budget_tokens": params.thinking["budget_tokens"],
            }

        response = await self._client.messages.create(**request_params)

        # Convert response content to normalized blocks
        content: list[NormalizedResponseBlock] = []
        for block in response.content:
            if block.type == "text":
                content.append(NormalizedResponseBlock(type="text", text=block.text))
            elif block.type == "tool_use":
                content.append(
                    NormalizedResponseBlock(
                        type="tool_use",
                        id=block.id,
                        name=block.name,
                        input=block.input,
                    )
                )

        return CreateMessageResponse(
            content=content,
            stop_reason=response.stop_reason or "end_turn",
            usage=TokenUsageInfo(
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
                cache_creation_input_tokens=getattr(
                    response.usage, "cache_creation_input_tokens", None
                ),
                cache_read_input_tokens=getattr(
                    response.usage, "cache_read_input_tokens", None
                ),
            ),
        )
