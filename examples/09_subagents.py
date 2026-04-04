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
from open_agent_sdk.types import (
    SDKAssistantMessage,
    SDKResultMessage,
    TextContentBlock,
    ToolUseContentBlock,
)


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
        if isinstance(event, SDKAssistantMessage):
            for block in event.message.content:
                if isinstance(block, TextContentBlock) and block.text.strip():
                    print(block.text)
                if isinstance(block, ToolUseContentBlock):
                    print(f"[{block.name}] {json.dumps(block.input)[:80]}")

        if isinstance(event, SDKResultMessage):
            print(f"\n--- {event.subtype} ---")
            if event.is_error:
                print(f"Error: {event.error}")


if __name__ == "__main__":
    asyncio.run(main())
