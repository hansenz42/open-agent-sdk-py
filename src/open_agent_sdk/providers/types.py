"""
LLM Provider Abstraction Types.

Defines a provider interface that normalizes API differences between
Anthropic Messages API and OpenAI Chat Completions API.

Internally the SDK uses Anthropic-like message format as the canonical
representation. Providers convert to/from their native API format.
"""

from __future__ import annotations

from typing import Any, Literal, Protocol, Union

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------
# API Type
# --------------------------------------------------------------------------

ApiType = Literal["anthropic-messages", "openai-completions"]


# --------------------------------------------------------------------------
# Normalized Request
# --------------------------------------------------------------------------


class CreateMessageParams(BaseModel):
    model: str
    max_tokens: int
    system: str
    messages: list[NormalizedMessageParam]
    tools: list[NormalizedTool] | None = None
    thinking: dict[str, Any] | None = None


class NormalizedMessageParam(BaseModel):
    """Normalized message format (Anthropic-like). Internal representation."""

    role: Literal["user", "assistant"]
    content: Union[str, list[NormalizedContentBlock]]


NormalizedContentBlock = Union[dict[str, Any],]  # Flexible dict form for content blocks
"""
Content block types:
- {"type": "text", "text": str}
- {"type": "tool_use", "id": str, "name": str, "input": Any}
- {"type": "tool_result", "tool_use_id": str, "content": str, "is_error": bool}
- {"type": "image", "source": Any}
- {"type": "thinking", "thinking": str}
"""


class NormalizedTool(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]


# --------------------------------------------------------------------------
# Normalized Response
# --------------------------------------------------------------------------


class NormalizedResponseBlock(BaseModel):
    type: Literal["text", "tool_use"]
    text: str | None = None
    id: str | None = None
    name: str | None = None
    input: Any = None


class CreateMessageResponse(BaseModel):
    content: list[NormalizedResponseBlock]
    stop_reason: Literal["end_turn", "max_tokens", "tool_use"] | str
    usage: TokenUsageInfo


class TokenUsageInfo(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int | None = None
    cache_read_input_tokens: int | None = None


# --------------------------------------------------------------------------
# Provider Interface
# --------------------------------------------------------------------------


class LLMProvider(Protocol):
    """Interface for LLM providers."""

    @property
    def api_type(self) -> ApiType: ...

    async def create_message(
        self, params: CreateMessageParams
    ) -> CreateMessageResponse: ...
