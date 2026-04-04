"""
Example 2: Multi-Tool Orchestration

The agent autonomously uses Glob, Bash, and Read tools to
accomplish a multi-step task.

Run: python examples/02_multi_tool.py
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
    print("--- Example 2: Multi-Tool Orchestration ---\n")

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=15,
    )

    async for event in agent.query(
        "Do these steps: "
        '1) Use Glob to find all .py files in src/ (pattern "src/**/*.py"). '
        "2) Use Bash to count lines in src/open_agent_sdk/agent.py with `wc -l`. "
        "3) Give a brief summary."
    ):
        if isinstance(event, SDKAssistantMessage):
            for block in event.message.content:
                if isinstance(block, ToolUseContentBlock):
                    print(f"[{block.name}] {json.dumps(block.input)[:100]}")
                if isinstance(block, TextContentBlock) and block.text.strip():
                    print(f"\n{block.text}")

        if isinstance(event, SDKResultMessage):
            usage = event.usage
            print(
                f"\n--- {event.subtype} | "
                f"{usage.input_tokens if usage else 0}/{usage.output_tokens if usage else 0} tokens ---"
            )
            if event.is_error:
                print(f"Error: {event.error}")


if __name__ == "__main__":
    asyncio.run(main())
