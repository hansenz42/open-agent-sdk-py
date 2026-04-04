"""
Example 1: Simple Query with Streaming

Demonstrates the basic create_agent() + query() flow with
real-time event streaming.

Run: python examples/01_simple_query.py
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
    print("--- Example 1: Simple Query ---\n")

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=10,
    )

    async for event in agent.query(
        "Read pyproject.toml and tell me the project name and version in one sentence."
    ):
        if isinstance(event, SDKAssistantMessage):
            for block in event.message.content:
                if isinstance(block, ToolUseContentBlock):
                    print(f"[Tool] {block.name}({json.dumps(block.input)[:80]})")
                if isinstance(block, TextContentBlock):
                    print(f"\nAssistant: {block.text}")

        if isinstance(event, SDKResultMessage):
            usage = event.usage
            print(f"\n--- Result: {event.subtype} ---")
            print(
                f"Tokens: {usage.input_tokens if usage else 0} in / {usage.output_tokens if usage else 0} out"
            )
            if event.is_error:
                print(f"Error: {event.error}")


if __name__ == "__main__":
    asyncio.run(main())
