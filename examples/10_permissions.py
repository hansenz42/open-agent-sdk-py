"""
Example 10: Permissions and Allowed Tools

Shows how to restrict which tools the agent can use.
Creates a read-only agent that can analyze but not modify code.

Run: python examples/10_permissions.py
"""

import asyncio
import os
from open_agent_sdk import create_agent


async def main():
    print("--- Example 10: Read-Only Agent ---\n")

    # Read-only agent: can only use Read, Glob, Grep
    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        allowed_tools=["Read", "Glob", "Grep"],
    )

    async for event in agent.query(
        "Review the code in src/open_agent_sdk/agent.py for best practices. Be concise."
    ):
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "text" and block.get("text", "").strip():
                    print(block["text"])
                if block.get("type") == "tool_use":
                    print(f"[{block['name']}]")

        if event.get("type") == "result":
            print(f"\n--- {event.get('subtype')} ---")
            if event.get("is_error"):
                print(f"Error: {event.get('error')}")


if __name__ == "__main__":
    asyncio.run(main())
