"""
Example 14: OpenAI-Compatible Provider

Demonstrates using OpenAI-compatible APIs (OpenAI, DeepSeek, Qwen, etc.)
The api_type is auto-detected from the model name, or set explicitly.

Usage:
    # OpenAI (set CODEANY_API_KEY)
    python examples/14_openai_compat.py

    # DeepSeek
    CODEANY_API_KEY=sk-... CODEANY_BASE_URL=https://api.deepseek.com/v1 \
        python examples/14_openai_compat.py --model deepseek-chat

Run: python examples/14_openai_compat.py
"""

import asyncio
import json
import os
import sys
from open_agent_sdk import create_agent


async def main():
    # Parse optional --model flag, default to gpt-4o-mini
    model = "gpt-4o-mini"
    for i, arg in enumerate(sys.argv[1:], 1):
        if arg == "--model" and i < len(sys.argv):
            model = sys.argv[i + 1]

    print(f"--- Example 14: OpenAI-Compatible Provider (model={model}) ---\n")

    # api_type is auto-detected from the model name:
    #   gpt-*, o1, o3, o4, deepseek-*, qwen-*, mistral-*, gemma-* → openai-completions
    #   claude-* → anthropic-messages
    agent = create_agent(
        model=model,
        max_turns=5,
        # api_type="openai-completions",  # or set explicitly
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
                if block.get("type") == "text" and block.get("text", "").strip():
                    print(f"\nAssistant: {block['text']}")

        if event.get("type") == "result":
            usage = event.get("usage", {})
            print(f"\n--- Result: {event.get('subtype')} ---")
            print(
                f"Tokens: {usage.get('input_tokens', 0)} in / {usage.get('output_tokens', 0)} out"
            )


if __name__ == "__main__":
    asyncio.run(main())
