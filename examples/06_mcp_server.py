"""
Example 6: MCP Server Integration

Connects to an MCP (Model Context Protocol) server and uses
its tools through the agent. This example uses the filesystem
MCP server as a demonstration.

Prerequisites:
  npm install -g @modelcontextprotocol/server-filesystem

Run: python examples/06_mcp_server.py
"""

import asyncio
import os
from open_agent_sdk import create_agent


async def main():
    print("--- Example 6: MCP Server Integration ---\n")

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=10,
        mcp_servers={
            "filesystem": {
                "type": "stdio",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"],
            },
        },
    )

    print("Connecting to MCP filesystem server...\n")

    result = await agent.prompt(
        "Use the filesystem MCP tools to list files in /tmp. Be brief."
    )

    if result.is_error:
        print(f"Error: {result.error}")
    else:
        print(f"Answer: {result.text}")
    print(f"Turns: {result.num_turns}")


if __name__ == "__main__":
    asyncio.run(main())
