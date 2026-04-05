"""
Core type definitions for the Agent SDK.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Literal, Union

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from open_agent_sdk.hooks import HookRegistry
    from open_agent_sdk.providers.types import ApiType, LLMProvider


# --------------------------------------------------------------------------
# Message Types
# --------------------------------------------------------------------------

MessageRole = Literal["user", "assistant"]


class ConversationMessage(BaseModel):
    role: MessageRole
    content: Union[str, list[dict[str, Any]]]


class UserMessage(BaseModel):
    type: Literal["user"] = "user"
    message: ConversationMessage
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class AssistantMessage(BaseModel):
    type: Literal["assistant"] = "assistant"
    message: dict[str, Any]
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    usage: "TokenUsage | None" = None
    cost: float | None = None


Message = Union[UserMessage, AssistantMessage]


# --------------------------------------------------------------------------
# Token Usage
# --------------------------------------------------------------------------


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0


# --------------------------------------------------------------------------
# SDK Message Types (streaming events)
# --------------------------------------------------------------------------


class SDKAssistantMessage(BaseModel):
    type: Literal["assistant"] = "assistant"
    uuid: str | None = None
    session_id: str | None = None
    message: dict[str, Any]
    parent_tool_use_id: str | None = None


class SDKToolResultMessage(BaseModel):
    type: Literal["tool_result"] = "tool_result"
    result: dict[str, Any]


class SDKResultMessage(BaseModel):
    type: Literal["result"] = "result"
    subtype: str = "success"
    uuid: str | None = None
    session_id: str | None = None
    is_error: bool = False
    num_turns: int = 0
    result: str | None = None
    stop_reason: str | None = None
    total_cost_usd: float = 0.0
    duration_ms: int = 0
    duration_api_ms: int = 0
    usage: TokenUsage | None = None
    model_usage: dict[str, dict[str, int]] | None = None
    cost: float = 0.0
    errors: list[str] | None = None


class SDKPartialMessage(BaseModel):
    type: Literal["partial_message"] = "partial_message"
    partial: dict[str, Any]


class SDKSystemMessage(BaseModel):
    type: Literal["system"] = "system"
    subtype: str
    uuid: str | None = None
    session_id: str | None = None
    tools: list[str] | None = None
    model: str | None = None
    cwd: str | None = None
    mcp_servers: list[dict[str, str]] | None = None
    permission_mode: str | None = None
    summary: str | None = None
    message: str | None = None
    task_id: str | None = None
    status: str | None = None
    retry_after_ms: int | None = None


SDKMessage = Union[
    SDKAssistantMessage,
    SDKToolResultMessage,
    SDKResultMessage,
    SDKPartialMessage,
    SDKSystemMessage,
]


# --------------------------------------------------------------------------
# Tool Types
# --------------------------------------------------------------------------


class ToolInputSchema(BaseModel):
    type: Literal["object"] = "object"
    properties: dict[str, Any] = Field(default_factory=dict)
    required: list[str] = Field(default_factory=list)


class ToolContext(BaseModel):
    cwd: str
    abort_signal: Any | None = None
    provider: Any | None = None  # LLMProvider (parent agent's provider)
    model: str | None = None  # Parent agent's model ID
    api_type: Any | None = None  # ApiType (parent agent's API type)

    class Config:
        arbitrary_types_allowed = True


class ToolResult(BaseModel):
    type: Literal["tool_result"] = "tool_result"
    tool_use_id: str = ""
    content: Union[str, list[dict[str, Any]]] = ""
    is_error: bool = False


class ToolDefinition(BaseModel):
    """Definition of a tool available to the agent."""

    name: str
    description: str
    input_schema: ToolInputSchema
    call: Callable[..., Awaitable[ToolResult]] = Field(exclude=True)
    is_read_only: Callable[[], bool] = Field(default=lambda: False, exclude=True)
    is_concurrency_safe: Callable[[], bool] = Field(default=lambda: False, exclude=True)
    is_enabled: Callable[[], bool] = Field(default=lambda: True, exclude=True)
    prompt: Callable[..., Awaitable[str]] | None = Field(default=None, exclude=True)

    class Config:
        arbitrary_types_allowed = True


# --------------------------------------------------------------------------
# Permission Types
# --------------------------------------------------------------------------

PermissionMode = Literal[
    "default", "acceptEdits", "bypassPermissions", "plan", "dontAsk", "auto"
]


class CanUseToolResult(BaseModel):
    behavior: Literal["allow", "deny"]
    updated_input: Any | None = None
    message: str | None = None


CanUseToolFn = Callable[[ToolDefinition, Any], Awaitable[CanUseToolResult]]

PermissionBehavior = Literal["allow", "deny"]


# --------------------------------------------------------------------------
# MCP Types
# --------------------------------------------------------------------------


class McpStdioConfig(BaseModel):
    type: Literal["stdio"] = "stdio"
    command: str
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)


class McpSseConfig(BaseModel):
    type: Literal["sse"] = "sse"
    url: str
    headers: dict[str, str] = Field(default_factory=dict)


class McpHttpConfig(BaseModel):
    type: Literal["http"] = "http"
    url: str
    headers: dict[str, str] = Field(default_factory=dict)


McpServerConfig = Union[McpStdioConfig, McpSseConfig, McpHttpConfig]


# --------------------------------------------------------------------------
# Agent Types
# --------------------------------------------------------------------------


class AgentDefinition(BaseModel):
    description: str
    prompt: str
    tools: list[str] | None = None
    disallowed_tools: list[str] | None = None
    model: str | None = None
    max_turns: int | None = None


class ThinkingConfig(BaseModel):
    type: Literal["adaptive", "enabled", "disabled"] = "disabled"
    budget_tokens: int | None = None


# --------------------------------------------------------------------------
# Query Result
# --------------------------------------------------------------------------


class QueryResult(BaseModel):
    text: str = ""
    usage: TokenUsage = Field(default_factory=TokenUsage)
    num_turns: int = 0
    duration_ms: int = 0
    messages: list[Message] = Field(default_factory=list)
    is_error: bool = False
    error: str | None = None


# --------------------------------------------------------------------------
# Agent Options
# --------------------------------------------------------------------------


class AgentOptions(BaseModel):
    """Configuration options for creating an Agent."""

    model: str | None = None
    api_type: Any | None = None  # ApiType: 'anthropic-messages' | 'openai-completions'
    api_key: str | None = None
    base_url: str | None = None
    cwd: str | None = None
    system_prompt: str | None = None
    append_system_prompt: str | None = None
    tools: list[ToolDefinition] | list[str] | None = None
    max_turns: int = 10
    max_budget_usd: float | None = None
    thinking: ThinkingConfig | None = None
    max_tokens: int = 16384
    can_use_tool: CanUseToolFn | None = Field(default=None, exclude=True)
    permission_mode: PermissionMode = "bypassPermissions"
    include_partial_messages: bool = False
    env: dict[str, str] | None = None
    allowed_tools: list[str] | None = None
    disallowed_tools: list[str] | None = None
    mcp_servers: dict[str, Any] | None = None
    agents: dict[str, AgentDefinition] | None = None
    resume: str | None = None
    session_id: str | None = None
    persist_session: bool = False
    hook_registry: Any | None = Field(default=None, exclude=True)  # HookRegistry

    class Config:
        arbitrary_types_allowed = True


# --------------------------------------------------------------------------
# Query Engine Config
# --------------------------------------------------------------------------


class QueryEngineConfig(BaseModel):
    """Internal configuration for the QueryEngine."""

    cwd: str
    model: str
    provider: Any | None = Field(default=None, exclude=True)  # LLMProvider
    api_key: str | None = None  # Deprecated: use provider instead
    base_url: str | None = None  # Deprecated: use provider instead
    tools: list[ToolDefinition] = Field(default_factory=list)
    system_prompt: str | None = None
    append_system_prompt: str | None = None
    max_turns: int = 10
    max_budget_usd: float | None = None
    max_tokens: int = 16384
    thinking: ThinkingConfig | None = None
    can_use_tool: CanUseToolFn | None = Field(default=None, exclude=True)
    include_partial_messages: bool = False
    abort_signal: Any | None = Field(default=None, exclude=True)
    agents: dict[str, AgentDefinition] | None = None
    hook_registry: Any | None = Field(default=None, exclude=True)  # HookRegistry
    session_id: str | None = None

    class Config:
        arbitrary_types_allowed = True
