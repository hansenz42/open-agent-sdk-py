"""
Example 4: Simple Prompt API

Uses the blocking prompt() method for quick one-shot queries.
No need to iterate over streaming events.

Run: python examples/04_prompt_api.py
"""

import asyncio
import os
from open_agent_sdk import create_agent


async def main():
    print("--- Example 4: Simple Prompt API ---\n")

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=5,
    )

    result = await agent.prompt(
        "Use Bash to run `python --version` and `pip --version`, then tell me the versions."
    )

    if result.is_error:
        print(f"Error: {result.error}")
    else:
        print(f"Answer: {result.text}")
    print(f"Turns: {result.num_turns}")
    print(f"Tokens: {result.usage.input_tokens} in / {result.usage.output_tokens} out")
    print(f"Duration: {result.duration_ms}ms")


if __name__ == "__main__":
    asyncio.run(main())
