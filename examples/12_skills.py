"""
Example 12: Skills System

Demonstrates how to use bundled skills and register custom skills.
Bundled skills: commit, debug, review, simplify, test.

Run: python examples/12_skills.py
"""

import asyncio
import json
import os
from open_agent_sdk import create_agent
from open_agent_sdk.skills import init_bundled_skills, register_skill, SkillDefinition


async def main():
    print("--- Example 12: Skills System ---\n")

    # Initialize bundled skills (commit, debug, review, simplify, test)
    init_bundled_skills()

    # Register a custom skill
    async def summarize_prompt(args: str, context):
        return [
            {
                "type": "text",
                "text": (
                    f"Summarize the following in 3 bullet points:\n\n{args}"
                    if args
                    else "Ask the user what they want summarized."
                ),
            }
        ]

    register_skill(
        SkillDefinition(
            name="summarize",
            description="Summarize content in 3 bullet points.",
            aliases=["tldr"],
            user_invocable=True,
            get_prompt=summarize_prompt,
        )
    )

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=10,
        allowed_tools=["Bash", "Read", "Glob", "Grep", "Skill"],
    )

    async for event in agent.query("Use the Skill tool to invoke the 'commit' skill."):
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
