"""
Example 3: Multi-Turn Conversation

Demonstrates session persistence across multiple turns.
The agent remembers context from previous interactions.

Run: python examples/03_multi_turn.py
"""

import asyncio
import os
from open_agent_sdk import create_agent


async def main():
    print("--- Example 3: Multi-Turn Conversation ---\n")

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=5,
    )

    # Turn 1: Create a file
    print("> Turn 1: Create a file")
    r1 = await agent.prompt(
        'Use Bash to run: echo "Hello Open Agent SDK" > /tmp/oas-test.txt. Confirm briefly.'
    )
    if r1.is_error:
        print(f"  Error: {r1.error}\n")
    else:
        print(f"  {r1.text}\n")

    # Turn 2: Read back (should remember context)
    print("> Turn 2: Read the file back")
    r2 = await agent.prompt("Read the file you just created and tell me its contents.")
    if r2.is_error:
        print(f"  Error: {r2.error}\n")
    else:
        print(f"  {r2.text}\n")

    # Turn 3: Clean up
    print("> Turn 3: Cleanup")
    r3 = await agent.prompt("Delete that file with Bash. Confirm.")
    if r3.is_error:
        print(f"  Error: {r3.error}\n")
    else:
        print(f"  {r3.text}\n")

    print(f"Session history: {len(agent.get_messages())} messages")


if __name__ == "__main__":
    asyncio.run(main())
