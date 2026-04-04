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


async def main():
    print("--- Example 1: Simple Query ---\n")

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=10,
    )

    async for event in agent.query(
        "Read pyproject.toml and tell me the project name and version in one sentence."
    ):
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    print(
                        f"[Tool] {block['name']}({json.dumps(block.get('input', {}))[:80]})"
                    )
                if block.get("type") == "text":
                    print(f"\nAssistant: {block['text']}")

        if event.get("type") == "result":
            usage = event.get("usage", {})
            print(f"\n--- Result: {event.get('subtype')} ---")
            print(
                f"Tokens: {usage.get('input_tokens', 0)} in / {usage.get('output_tokens', 0)} out"
            )
            if event.get("is_error"):
                print(f"Error: {event.get('error')}")


if __name__ == "__main__":
    asyncio.run(main())
