"""
In-Process MCP Server.

Creates an in-process MCP server from tool definitions.
"""

from __future__ import annotations

from typing import TypeGuard

from open_agent_sdk.types import McpSdkServerConfig, ToolDefinition


def create_sdk_mcp_server(
    name: str,
    tools: list[ToolDefinition] | None = None,
    version: str = "1.0.0",
) -> McpSdkServerConfig:
    """Create an in-process MCP server from tool definitions.

    The server runs in the same process as the agent, avoiding
    subprocess overhead. Tools are directly callable.
    """
    tool_defs = tools or []

    # Prefix tool names with mcp__{server_name}__ for namespace isolation
    namespaced: list[ToolDefinition] = []
    for t in tool_defs:
        namespaced_tool = t.model_copy()
        namespaced_tool.name = f"mcp__{name}__{t.name}"
        namespaced.append(namespaced_tool)

    return McpSdkServerConfig(
        name=name,
        version=version,
        tools=namespaced,
    )


def is_sdk_server_config(config: object) -> TypeGuard[McpSdkServerConfig]:
    """Check if a server config is an in-process SDK server."""
    return isinstance(config, McpSdkServerConfig)
