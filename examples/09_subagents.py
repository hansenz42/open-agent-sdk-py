"""
Example 9: Subagents

Define specialized subagents that the main agent can delegate
tasks to. Matches the SDK agents option.

Run: python examples/09_subagents.py
"""

import asyncio
import json
import os
from open_agent_sdk import create_agent


async def main():
    print("--- Example 9: Subagents ---\n")

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        allowed_tools=["Read", "Glob", "Grep", "Agent"],
        agents={
            "code-reviewer": {
                "description": "Expert code reviewer for quality and security reviews.",
                "prompt": (
                    "Analyze code quality and suggest improvements. Focus on "
                    "security, performance, and maintainability. Be concise."
                ),
                "tools": ["Read", "Glob", "Grep"],
            },
        },
    )

    async for event in agent.query(
        "Use the code-reviewer agent to review src/open_agent_sdk/agent.py"
    ):
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "text" and block.get("text", "").strip():
                    print(block["text"])
                if block.get("type") == "tool_use":
                    print(
                        f"[{block['name']}] {json.dumps(block.get('input', {}))[:80]}"
                    )

        if event.get("type") == "result":
            print(f"\n--- {event.get('subtype')} ---")
            if event.get("is_error"):
                print(f"Error: {event.get('error')}")


if __name__ == "__main__":
    asyncio.run(main())
