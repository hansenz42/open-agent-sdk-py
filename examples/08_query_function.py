"""
Example 8: query() Function API

Demonstrates the top-level query() function for one-shot blocking queries.
This is the simplest API — create agent, run query, get result in one call.

Run: python examples/08_query_function.py
"""

import asyncio
import os
from open_agent_sdk import query


async def main():
    print("--- Example 8: query() Function API ---\n")

    result = await query(
        "What files are in this directory? Be brief.",
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        allowed_tools=["Bash", "Glob"],
        permission_mode="bypassPermissions",
    )

    if result.is_error:
        print(f"Error: {result.error}")
    else:
        print(result.text)
    print(
        f"\nDone: {result.num_turns} turns, "
        f"{result.usage.input_tokens}/{result.usage.output_tokens} tokens"
    )


if __name__ == "__main__":
    asyncio.run(main())
