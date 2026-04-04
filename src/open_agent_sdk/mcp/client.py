"""
MCP Client - Connect to Model Context Protocol servers.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from open_agent_sdk.types import (
    McpServerConfig,
    McpStdioConfig,
    ToolContext,
    ToolDefinition,
    ToolInputSchema,
    ToolResult,
)


@dataclass
class MCPConnection:
    name: str
    status: str  # 'connected' | 'disconnected' | 'error'
    tools: list[ToolDefinition] = field(default_factory=list)
    _close: Any = None

    async def close(self) -> None:
        import contextlib

        if self._close:
            with contextlib.suppress(Exception):
                await self._close()


async def connect_mcp_server(
    name: str,
    config: McpServerConfig,
) -> MCPConnection:
    """Connect to an MCP server and fetch its tools."""
    try:
        from mcp import ClientSession  # type: ignore[import-untyped]
        from mcp.client.stdio import stdio_client, StdioServerParameters  # type: ignore[import-untyped]

        transport_type = getattr(config, "type", "stdio")

        if transport_type == "stdio":
            assert isinstance(config, McpStdioConfig)
            server_params = StdioServerParameters(
                command=config.command,
                args=config.args,
                env=config.env if config.env else None,
            )

            read_stream, write_stream = await stdio_client(server_params).__aenter__()
            session = ClientSession(read_stream, write_stream)
            await session.__aenter__()
            await session.initialize()

            # Fetch tools
            tool_list = await session.list_tools()
            tools: list[ToolDefinition] = []
            for mcp_tool in tool_list.tools or []:
                tools.append(_create_mcp_tool_definition(name, mcp_tool, session))

            return MCPConnection(
                name=name,
                status="connected",
                tools=tools,
                _close=session.__aexit__,
            )

        else:
            raise ValueError(f"Unsupported MCP transport type: {transport_type}")

    except ImportError:
        print(f"[MCP] mcp package not installed, cannot connect to '{name}'")
        return MCPConnection(name=name, status="error")
    except Exception as e:
        print(f"[MCP] Failed to connect to '{name}': {e}")
        return MCPConnection(name=name, status="error")


def _create_mcp_tool_definition(
    server_name: str,
    mcp_tool: Any,
    session: Any,
) -> ToolDefinition:
    """Create a ToolDefinition wrapping an MCP server tool."""
    tool_name = f"mcp__{server_name}__{mcp_tool.name}"

    schema = getattr(mcp_tool, "inputSchema", None) or {}

    async def call_fn(input_data: Any, context: ToolContext) -> ToolResult:
        try:
            result = await session.call_tool(
                name=mcp_tool.name,
                arguments=input_data,
            )

            output = ""
            if hasattr(result, "content"):
                for block in result.content:
                    if hasattr(block, "text"):
                        output += block.text
                    else:
                        output += json.dumps(block)
            else:
                output = json.dumps(result)

            return ToolResult(
                content=output,
                is_error=getattr(result, "isError", False),
            )
        except Exception as e:
            return ToolResult(content=f"MCP tool error: {e}", is_error=True)

    return ToolDefinition(
        name=tool_name,
        description=getattr(mcp_tool, "description", f"MCP tool: {mcp_tool.name}"),
        input_schema=ToolInputSchema(
            properties=schema.get("properties", {}),
            required=schema.get("required", []),
        ),
        call=call_fn,
    )


async def close_all_connections(connections: list[MCPConnection]) -> None:
    """Close all MCP connections."""
    import asyncio

    await asyncio.gather(*(c.close() for c in connections), return_exceptions=True)
