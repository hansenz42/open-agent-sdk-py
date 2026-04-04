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
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    print(
                        f"[{block['name']}] {json.dumps(block.get('input', {}))[:100]}"
                    )
                if block.get("type") == "text" and block.get("text", "").strip():
                    print(f"\n{block['text']}")

        if event.get("type") == "result":
            usage = event.get("usage", {})
            print(
                f"\n--- {event.get('subtype')} | "
                f"{usage.get('input_tokens', 0)}/{usage.get('output_tokens', 0)} tokens ---"
            )
            if event.get("is_error"):
                print(f"Error: {event.get('error')}")


if __name__ == "__main__":
    asyncio.run(main())
