"""
MCP Resource Tools

ListMcpResources - List available resources from connected MCP servers.
ReadMcpResource - Read a specific resource by URI from an MCP server.
"""

from __future__ import annotations

from typing import Any

from open_agent_sdk.tools.types import define_tool

_mcp_connections: list[Any] = []


def set_mcp_connections(connections: list[Any]) -> None:
    global _mcp_connections
    _mcp_connections = list(connections)


async def _list_mcp_resources_call(input_data: dict, context) -> str:
    server_filter: str | None = input_data.get("server") or None

    if not _mcp_connections:
        return "No MCP servers connected."

    output_lines: list[str] = []

    for conn in _mcp_connections:
        name = getattr(conn, "name", str(conn))
        if server_filter and name != server_filter:
            continue

        client = getattr(conn, "_client", None)
        if client is None:
            output_lines.append(f"[{name}] No client available.")
            continue

        try:
            list_fn = getattr(client, "list_resources", None)
            if list_fn is None:
                raise AttributeError("no list_resources")
            result = await list_fn()
            resources = getattr(result, "resources", result) or []
            if not resources:
                output_lines.append(f"[{name}] No resources available.")
            else:
                output_lines.append(f"[{name}] {len(resources)} resource(s):")
                for r in resources:
                    uri = getattr(r, "uri", str(r))
                    desc = getattr(r, "description", "") or ""
                    output_lines.append(f"  {uri}" + (f" — {desc}" if desc else ""))
        except Exception:
            # Fallback: show tool count
            tools = getattr(conn, "tools", []) or []
            output_lines.append(
                f"[{name}] Resource listing not supported "
                f"(server has {len(tools)} tool(s))."
            )

    if not output_lines:
        return f"No MCP servers found matching filter: {server_filter}"

    return "\n".join(output_lines)


async def _read_mcp_resource_call(input_data: dict, context) -> str:
    server_name: str = input_data.get("server", "")
    uri: str = input_data.get("uri", "")

    if not server_name:
        return "server is required."
    if not uri:
        return "uri is required."

    # Find the connection by name
    conn = None
    for c in _mcp_connections:
        if getattr(c, "name", None) == server_name:
            conn = c
            break

    if conn is None:
        return f"MCP server not found: {server_name}"

    client = getattr(conn, "_client", None)
    if client is None:
        return f"No client available for server: {server_name}"

    try:
        read_fn = getattr(client, "read_resource", None)
        if read_fn is None:
            return f"Server {server_name} does not support read_resource."
        result = await read_fn(uri=uri)
        contents = getattr(result, "contents", None) or []
        if not contents:
            return f"No content returned for resource: {uri}"
        parts = []
        for item in contents:
            text = getattr(item, "text", None)
            if text is not None:
                parts.append(str(text))
        return (
            "\n".join(parts) if parts else f"Resource {uri} returned no text content."
        )
    except Exception as e:
        return f"Failed to read resource {uri} from {server_name}: {e}"


ListMcpResourcesTool = define_tool(
    name="ListMcpResources",
    description=(
        "List available resources from connected MCP servers. "
        "Optionally filter by server name."
    ),
    input_schema={
        "properties": {
            "server": {
                "type": "string",
                "description": "Filter to a specific MCP server by name (optional)",
            },
        },
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=_list_mcp_resources_call,
)

ReadMcpResourceTool = define_tool(
    name="ReadMcpResource",
    description=("Read a specific resource from a connected MCP server by URI."),
    input_schema={
        "properties": {
            "server": {
                "type": "string",
                "description": "MCP server name",
            },
            "uri": {
                "type": "string",
                "description": "Resource URI to read",
            },
        },
        "required": ["server", "uri"],
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=_read_mcp_resource_call,
)
