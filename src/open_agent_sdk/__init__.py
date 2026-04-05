"""
open-agent-sdk - Python

Open-source Agent SDK by CodeAny (https://codeany.ai).
Runs the full agent loop in-process without spawning subprocesses.

Features:
- 10+ built-in tools (file I/O, shell, web, agents, etc.)
- MCP server integration (stdio, SSE, HTTP)
- Context compression (auto-compact, micro-compact)
- Retry with exponential backoff
- Git status & project context injection
- Multi-turn session persistence
- Permission system (allow/deny/bypass modes)
- Subagent spawning
- Hook system (pre/post tool use, lifecycle events)
- Token estimation & cost tracking
"""

try:
    from dotenv import load_dotenv

    # Try to load .env from package root, parent dirs, or current dir
    import pathlib

    current_dir = pathlib.Path(__file__).parent.parent.parent
    load_dotenv(str(current_dir / ".env"))
except ImportError:
    pass


from open_agent_sdk.agent import Agent, create_agent, query
from open_agent_sdk.types import (
    AgentOptions,
    ToolDefinition,
    ToolInputSchema,
    ToolContext,
    ToolResult,
    SDKMessage,
    SDKAssistantMessage,
    SDKToolResultMessage,
    SDKResultMessage,
    SDKPartialMessage,
    SDKSystemMessage,
    TokenUsage,
    ConversationMessage,
    UserMessage,
    AssistantMessage,
    Message,
    PermissionMode,
    McpStdioConfig,
    McpSseConfig,
    McpHttpConfig,
    McpServerConfig,
    AgentDefinition,
    ThinkingConfig,
    QueryResult,
    PermissionBehavior,
)
from open_agent_sdk.providers.types import ApiType, LLMProvider
from open_agent_sdk.providers import create_provider
from open_agent_sdk.hooks import HookRegistry, HookInput, HookOutput
from open_agent_sdk.skills import (
    SkillDefinition,
    SkillResult,
    register_skill,
    get_skill,
    get_all_skills,
    init_bundled_skills,
)
from open_agent_sdk.tools.types import define_tool, to_api_tool
from open_agent_sdk.tools import get_all_base_tools, filter_tools
from open_agent_sdk.sdk_mcp_server import create_sdk_mcp_server, is_sdk_server_config

__all__ = [
    # Agent
    "Agent",
    "create_agent",
    "query",
    # Types
    "AgentOptions",
    "ToolDefinition",
    "ToolInputSchema",
    "ToolContext",
    "ToolResult",
    "SDKMessage",
    "SDKAssistantMessage",
    "SDKToolResultMessage",
    "SDKResultMessage",
    "SDKPartialMessage",
    "SDKSystemMessage",
    "TokenUsage",
    "ConversationMessage",
    "UserMessage",
    "AssistantMessage",
    "Message",
    "PermissionMode",
    "PermissionBehavior",
    "McpStdioConfig",
    "McpSseConfig",
    "McpHttpConfig",
    "McpServerConfig",
    "AgentDefinition",
    "ThinkingConfig",
    "QueryResult",
    # Provider
    "ApiType",
    "LLMProvider",
    "create_provider",
    # Hooks
    "HookRegistry",
    "HookInput",
    "HookOutput",
    # Skills
    "SkillDefinition",
    "SkillResult",
    "register_skill",
    "get_skill",
    "get_all_skills",
    "init_bundled_skills",
    # Tool helpers
    "define_tool",
    "to_api_tool",
    "get_all_base_tools",
    "filter_tools",
    # MCP
    "create_sdk_mcp_server",
    "is_sdk_server_config",
]
